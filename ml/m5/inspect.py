"""Inspect M5 Accuracy CSVs in bounded chunks and write a local JSON report."""

import argparse
import json
import re
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd

from ml.m5.dataset import (
    CALENDAR, CALENDAR_COLUMNS, CALENDAR_TEXT, COMPETITION_URL, EVALUATION,
    EXPECTED_LAST_DAY, FILES, FORECAST_COLUMNS, PRICE_COLUMNS, PRICES, SALES_IDS,
    SUBMISSION, VALIDATION, DatasetError, SeriesKey, csv_chunks, discover_files,
    development_files, file_metadata, read_header, require_columns, require_core_files, sales_days,
    select_series, select_stratified_series, valid_identifier,
)


MAX_EXACT_INTEGER = 2**53 - 1
CALENDAR_RANGES = {
    "wm_yr_wk": (1, MAX_EXACT_INTEGER), "wday": (1, 7), "month": (1, 12),
    "year": (1, 9999), "snap_CA": (0, 1), "snap_TX": (0, 1), "snap_WI": (0, 1),
}


@dataclass
class FileSummary:
    columns: tuple[str, ...]
    rows: int = 0
    missing: Counter = field(default_factory=Counter)
    dtypes: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    max_chunk_bytes: int = 0
    max_chunk_rows: int = 0

    def observe(self, chunk: pd.DataFrame) -> None:
        self.rows += len(chunk)
        self.max_chunk_rows = max(self.max_chunk_rows, len(chunk))
        self.max_chunk_bytes = max(self.max_chunk_bytes, int(chunk.memory_usage(deep=True).sum()))
        for column, dtype in chunk.dtypes.items():
            self.dtypes[column].add(str(dtype))
        self.missing.update({column: int(count) for column, count in chunk.isna().sum().items() if count})

    def report(self, path: Path) -> dict:
        if self.rows == 0:
            raise DatasetError(f"No data rows in {path.name}.")
        return {
            "row_count": self.rows,
            "column_count": len(self.columns),
            "parsed_dtypes": {column: sorted(types) for column, types in self.dtypes.items()},
            "missing_values": {"total": sum(self.missing.values()), "by_column": dict(self.missing)},
            "largest_chunk_rows": self.max_chunk_rows,
            "largest_parsed_chunk_bytes": self.max_chunk_bytes,
        }


def number_quality(frame: pd.DataFrame, *, whole: bool = False, minimum: float = 0,
                   maximum: float | None = None) -> tuple[np.ndarray, dict[str, int]]:
    """Count quality issues without replacing missing or invalid observations with zero."""
    missing = frame.isna().to_numpy()
    converted = frame.copy(deep=False)
    for column, dtype in frame.dtypes.items():
        if pd.api.types.is_bool_dtype(dtype):
            converted[column] = np.nan
        elif not pd.api.types.is_numeric_dtype(dtype):
            converted[column] = pd.to_numeric(frame[column], errors="coerce")
    values = converted.to_numpy(dtype=np.float64, na_value=np.nan)
    finite = np.isfinite(values)
    malformed = ~missing & ~finite
    negative = finite & (values < 0)
    out_of_range = finite & (values < minimum)
    if maximum is not None:
        out_of_range |= finite & (values > maximum)
    fractional = finite & (values != np.trunc(values)) if whole else np.zeros(values.shape, dtype=bool)
    invalid = malformed | out_of_range | fractional
    quality = {
        "missing_values": int(missing.sum()), "non_numeric_or_non_finite": int(malformed.sum()),
        "negative_values": int(negative.sum()), "out_of_range_values": int(out_of_range.sum()),
        "invalid_values": int(invalid.sum()),
        "observed_zero_values": int((finite & (values == 0)).sum()),
    }
    if whole:
        quality["fractional_values"] = int(fractional.sum())
    return values, quality


def valid_week(value: float) -> bool:
    return bool(np.isfinite(value) and 1 <= value <= MAX_EXACT_INTEGER and value == int(value))


def iso_date(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value).isoformat()
    except ValueError:
        return None
    return parsed if parsed == value else None


def date_range(dates) -> dict:
    values = list(dates)
    return {"start": min(values, default=None), "end": max(values, default=None)}


@dataclass
class CalendarInspection:
    summary: dict
    days: dict[str, tuple[str, int]]
    week_dates: dict[int, tuple[str, str]]
    weeks: set[int]


def inspect_calendar(path: Path, chunk_rows: int) -> CalendarInspection:
    columns = read_header(path)
    require_columns(path, columns, CALENDAR_COLUMNS)
    stats = FileSummary(columns)
    numeric = defaultdict(Counter)
    days = {}
    seen_days, duplicate_days, seen_dates, weeks = set(), set(), set(), set()
    week_dates = {}
    duplicates = Counter()
    invalid_days = invalid_dates = 0
    for chunk in csv_chunks(path, CALENDAR_TEXT, chunk_rows):
        stats.observe(chunk)
        for column, (minimum, maximum) in CALENDAR_RANGES.items():
            values, quality = number_quality(chunk[[column]], whole=True, minimum=minimum, maximum=maximum)
            numeric[column].update(quality)
            if column == "wm_yr_wk":
                week_values = values[:, 0]
        for day, raw_date, week_value in zip(chunk["d"], chunk["date"], week_values, strict=True):
            parsed_date = iso_date(raw_date)
            week = int(week_value) if valid_week(week_value) else None
            if week is not None:
                weeks.add(week)
            if parsed_date is not None:
                duplicates["date"] += parsed_date in seen_dates
                seen_dates.add(parsed_date)
                if week is not None:
                    start, end = week_dates.get(week, (parsed_date, parsed_date))
                    week_dates[week] = (min(start, parsed_date), max(end, parsed_date))
            elif not pd.isna(raw_date):
                invalid_dates += 1
            if not isinstance(day, str) or not re.fullmatch(r"d_[1-9][0-9]*", day):
                invalid_days += not pd.isna(day)
                continue
            if day in seen_days:
                duplicates["d"] += 1
                duplicate_days.add(day)
            seen_days.add(day)
            if parsed_date is not None and week is not None:
                days[day] = (parsed_date, week)
    # Duplicate day keys cannot establish a unique day-to-week or date mapping.
    for day in duplicate_days:
        days.pop(day, None)
    summary = stats.report(path) | {
        "date_coverage": date_range(seen_dates), "unique_dates": len(seen_dates),
        "unique_day_keys": len(seen_days), "unique_weeks": len(weeks),
        "duplicate_date_rows": duplicates["date"], "duplicate_day_key_rows": duplicates["d"],
        "invalid_date_values": invalid_dates, "invalid_day_key_values": invalid_days,
        "numeric_quality_by_column": {column: dict(counts) for column, counts in numeric.items()},
    }
    return CalendarInspection(summary, days, week_dates, weeks)


@dataclass
class SalesInspection:
    summary: dict
    days: tuple[str, ...]
    pairs: Counter
    ids: set[str]
    metadata: dict[SeriesKey, tuple[str, str]]


def inspect_sales(path: Path, chunk_rows: int) -> SalesInspection:
    columns = read_header(path)
    days = sales_days(path, columns)
    stats = FileSummary(columns)
    quality = Counter()
    identifiers = {column: set() for column in SALES_IDS}
    pairs = Counter()
    metadata = {}
    invalid_identifiers = duplicate_ids = mismatched_ids = 0
    suffix = "validation" if path.name == VALIDATION else "evaluation"
    for chunk in csv_chunks(path, SALES_IDS, chunk_rows):
        stats.observe(chunk)
        _, counts = number_quality(chunk.loc[:, list(days)], whole=True, maximum=MAX_EXACT_INTEGER)
        quality.update(counts)
        for row in chunk.loc[:, list(SALES_IDS)].itertuples(index=False, name=None):
            valid = [valid_identifier(value) for value in row]
            invalid_identifiers += not all(valid)
            identifier, item, department, category, store, _ = row
            if valid[0]:
                duplicate_ids += identifier in identifiers["id"]
            for column, value, usable in zip(SALES_IDS, row, valid, strict=True):
                if usable:
                    identifiers[column].add(value)
            if valid[1] and valid[4]:
                pairs[(store, item)] += 1
                if valid[2] and valid[3]:
                    metadata[(store, item)] = (category, department)
                if valid[0]:
                    mismatched_ids += identifier != f"{item}_{store}_{suffix}"
    summary = stats.report(path) | {
        "day_columns": {"first": days[0], "last": days[-1], "count": len(days),
                        "matches_published_range": len(days) == EXPECTED_LAST_DAY[path.name]},
        "unique_identifiers": {column: len(values) for column, values in identifiers.items()},
        "unique_product_store_pairs": len(pairs),
        "duplicate_id_rows": duplicate_ids, "duplicate_product_store_rows": sum(pairs.values()) - len(pairs),
        "invalid_or_missing_identifier_rows": invalid_identifiers,
        "id_suffix_or_pair_mismatch_rows": mismatched_ids,
        "observed_sales_quality": dict(quality),
    }
    return SalesInspection(summary, days, pairs, identifiers["id"], metadata)


@dataclass
class PriceInspection:
    summary: dict
    pair_weeks: dict[SeriesKey, int]
    week_positions: dict[int, int]


def inspect_prices(path: Path, calendar: CalendarInspection, chunk_rows: int) -> PriceInspection:
    columns = read_header(path)
    require_columns(path, columns, PRICE_COLUMNS)
    stats = FileSummary(columns)
    price_quality, week_quality = Counter(), Counter()
    items, stores, observed_weeks = set(), set(), set()
    # One bit per distinct week for each pair detects duplicate keys across chunks
    # and supports coverage counts without a Python tuple for every price row.
    positions = {week: index for index, week in enumerate(sorted(calendar.weeks))}
    pair_weeks: dict[SeriesKey, int] = {}
    duplicates = invalid_keys = unknown_week_rows = 0
    for chunk in csv_chunks(path, ("store_id", "item_id"), chunk_rows):
        stats.observe(chunk)
        _, counts = number_quality(chunk[["sell_price"]])
        price_quality.update(counts)
        weeks, counts = number_quality(chunk[["wm_yr_wk"]], whole=True, minimum=1, maximum=MAX_EXACT_INTEGER)
        week_quality.update(counts)
        for store, item, week_value in zip(chunk["store_id"], chunk["item_id"], weeks[:, 0], strict=True):
            store_valid, item_valid = valid_identifier(store), valid_identifier(item)
            if store_valid:
                stores.add(store)
            if item_valid:
                items.add(item)
            week = int(week_value) if valid_week(week_value) else None
            if week is not None:
                observed_weeks.add(week)
                unknown_week_rows += week not in calendar.weeks
            if not store_valid or not item_valid or week is None:
                invalid_keys += 1
                continue
            position = positions.setdefault(week, len(positions))
            bit = 1 << position
            pair = (store, item)
            mask = pair_weeks.get(pair, 0)
            duplicates += bool(mask & bit)
            pair_weeks[pair] = mask | bit
    date_bounds = [bound for week in observed_weeks if week in calendar.week_dates for bound in calendar.week_dates[week]]
    summary = stats.report(path) | {
        "unique_products": len(items), "unique_stores": len(stores), "unique_weeks": len(observed_weeks),
        "unique_product_store_pairs": len(pair_weeks), "duplicate_product_store_week_rows": duplicates,
        "invalid_or_missing_key_rows": invalid_keys,
        "week_ids_without_calendar": sorted(observed_weeks - calendar.weeks),
        "rows_with_week_without_calendar": unknown_week_rows, "calendar_date_coverage": date_range(date_bounds),
        "price_quality": dict(price_quality), "week_quality": dict(week_quality),
    }
    return PriceInspection(summary, pair_weeks, positions)


def sales_relationships(sales: SalesInspection, calendar: CalendarInspection, prices: PriceInspection) -> dict:
    mapped = [calendar.days[day] for day in sales.days if day in calendar.days]
    weeks = {week for _, week in mapped}
    mask = sum(1 << prices.week_positions[week] for week in weeks)
    present = sum((prices.pair_weeks.get(pair, 0) & mask).bit_count() for pair in sales.pairs)
    expected = len(sales.pairs) * len(weeks)
    return {
        "calendar_date_coverage": date_range(day for day, _ in mapped),
        "calendar_mapped_day_count": len(mapped),
        "day_keys_without_unique_calendar_mapping": [day for day in sales.days if day not in calendar.days],
        "historical_mapped_weeks": len(weeks),
        "sales_pairs_without_any_price_key": len(sales.pairs.keys() - prices.pair_weeks.keys()),
        "price_pairs_without_sales_series": len(prices.pair_weeks.keys() - sales.pairs.keys()),
        "historical_series_week_keys": expected, "series_week_keys_with_price_record": present,
        "series_week_keys_without_price_record": expected - present,
    }


def inspect_submission(path: Path, sales: dict[str, SalesInspection], chunk_rows: int) -> dict:
    columns = read_header(path)
    require_columns(path, columns, ("id", *FORECAST_COLUMNS))
    stats = FileSummary(columns)
    quality = Counter()
    seen = set()
    duplicate_ids = invalid_ids = 0
    for chunk in csv_chunks(path, ("id",), chunk_rows):
        stats.observe(chunk)
        _, counts = number_quality(chunk.loc[:, list(FORECAST_COLUMNS)])
        quality.update(counts)
        for identifier in chunk["id"]:
            if valid_identifier(identifier):
                duplicate_ids += identifier in seen
                seen.add(identifier)
            else:
                invalid_ids += 1
    sales_ids = set().union(*(file.ids for file in sales.values()))
    return stats.report(path) | {
        "unique_ids": len(seen), "duplicate_id_rows": duplicate_ids,
        "invalid_or_missing_id_rows": invalid_ids, "forecast_column_count": len(FORECAST_COLUMNS),
        "submission_value_quality": dict(quality), "ids_not_in_inspected_sales_files": len(seen - sales_ids),
        "inspected_sales_ids_missing_from_submission": len(sales_ids - seen),
    }


def inspect_dataset(
    directory: Path, *, acquired_on: date | None = None, sales_file: str | None = None,
    sales_chunk_rows: int = 256, narrow_chunk_rows: int = 50_000,
    store_ids: tuple[str, ...] = (), item_ids: tuple[str, ...] = (),
    max_stores: int = 1, max_items_per_store: int = 20,
    source: str = "Local files declared to be from the official Kaggle M5 Accuracy competition",
    development_only: bool = False, stratified_size: int | None = None, selection_seed: int = 0,
) -> dict:
    if stratified_size is not None and not development_only:
        raise DatasetError("Stratified inspection requires development-only mode.")
    files = development_files(directory) if development_only else discover_files(directory)
    require_core_files(files)
    if sales_chunk_rows < 1 or narrow_chunk_rows < 1:
        raise DatasetError("Chunk sizes must be positive integers.")
    selected_file = sales_file or (VALIDATION if VALIDATION in files else EVALUATION)
    if selected_file not in (VALIDATION, EVALUATION) or selected_file not in files:
        raise DatasetError(f"Requested sales file is unavailable: {selected_file}.")
    initial_stats = {name: (path.stat().st_size, path.stat().st_mtime_ns) for name, path in files.items()}
    calendar = inspect_calendar(files[CALENDAR], narrow_chunk_rows)
    prices = inspect_prices(files[PRICES], calendar, narrow_chunk_rows)
    sales = {name: inspect_sales(files[name], sales_chunk_rows) for name in (VALIDATION, EVALUATION) if name in files}
    summaries = {CALENDAR: calendar.summary, PRICES: prices.summary}
    for name, result in sales.items():
        summaries[name] = result.summary | {"relationships": sales_relationships(result, calendar, prices)}
    if SUBMISSION in files:
        summaries[SUBMISSION] = inspect_submission(files[SUBMISSION], sales, narrow_chunk_rows)

    selected = sales[selected_file]
    if stratified_size is not None:
        if store_ids or item_ids:
            raise DatasetError("Stratified selection uses all available development metadata.")
        series = select_stratified_series(selected.metadata, size=stratified_size, seed=selection_seed)
    else:
        series = select_series(selected.pairs, store_ids=store_ids, item_ids=item_ids,
                               max_stores=max_stores, max_items_per_store=max_items_per_store)
    for name, path in files.items():
        summaries[name] = file_metadata(path) | summaries[name]
        if (path.stat().st_size, path.stat().st_mtime_ns) != initial_stats[name]:
            raise DatasetError(f"Source file changed during inspection: {name}. Finish acquisition before rerunning.")
    report = {
        "source": {"description": source, "competition_url": COMPETITION_URL,
                   "acquired_on": acquired_on.isoformat() if acquired_on else None,
                   "raw_directory": str(directory.resolve())},
        "inspected_at_utc": None if development_only else datetime.now(UTC).isoformat(),
        "versions": {"python": python_version(), "pandas": pd.__version__, "numpy": np.__version__},
        "settings": {"sales_chunk_rows": sales_chunk_rows, "narrow_chunk_rows": narrow_chunk_rows},
        "files": summaries, "optional_files_absent": [name for name in FILES if name not in files],
        "subset": {
            "sales_file": selected_file, "requested_store_ids": sorted(set(store_ids)),
            "requested_item_ids": sorted(set(item_ids)), "max_stores": max_stores,
            "max_items_per_store": max_items_per_store,
            "series": [{"store_id": store, "item_id": item} for store, item in series],
            "series_count": len(series), "matching_source_rows": sum(selected.pairs[pair] for pair in series),
            "day_columns": selected.summary["day_columns"],
            "calendar_date_coverage": summaries[selected_file]["relationships"]["calendar_date_coverage"],
        },
    }
    if development_only:
        report["schema_version"] = 1
        report["scope"] = "development_only"
        report["excluded_files"] = [EVALUATION, SUBMISSION]
        report["optional_files_absent"] = []
        report["subset"]["strategy"] = "stratified" if stratified_size is not None else "lexicographic"
        report["subset"]["stratified_size"] = stratified_size
        report["subset"]["selection_seed"] = selection_seed
    if VALIDATION in sales and EVALUATION in sales:
        validation, evaluation = sales[VALIDATION], sales[EVALUATION]
        report["sales_file_overlap"] = {
            "shared_day_columns": len(set(validation.days) & set(evaluation.days)),
            "shared_product_store_pairs": len(validation.pairs.keys() & evaluation.pairs.keys()),
            "validation_pairs_missing_in_evaluation": len(validation.pairs.keys() - evaluation.pairs.keys()),
            "evaluation_pairs_missing_in_validation": len(evaluation.pairs.keys() - validation.pairs.keys()),
        }
    return report


def write_report(report: dict, output: Path, raw_directory: Path) -> None:
    repository_raw = Path(__file__).resolve().parents[2] / "data" / "raw"
    if any(output.resolve().is_relative_to(root.resolve()) for root in (raw_directory, repository_raw)):
        raise DatasetError("The report must be outside the raw dataset directory.")
    if output.suffix.lower() != ".json":
        raise DatasetError("The inspection report must have a .json filename.")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write("\n")
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw/m5-forecasting-accuracy"))
    parser.add_argument("--output", type=Path, default=Path("data/reports/m5-inspection.json"))
    parser.add_argument("--acquired-on", type=date.fromisoformat, help="Actual acquisition date (YYYY-MM-DD); omit if unknown.")
    parser.add_argument("--sales-file", choices=(VALIDATION, EVALUATION), help="Subset source; defaults to validation when available.")
    parser.add_argument("--sales-chunk-rows", type=int, default=256)
    parser.add_argument("--narrow-chunk-rows", type=int, default=50_000)
    parser.add_argument("--store", action="append", default=[], help="Explicit store ID. Repeat for multiple stores.")
    parser.add_argument("--item", action="append", default=[], help="Explicit product ID. Repeat for multiple items.")
    parser.add_argument("--max-stores", type=int, default=1)
    parser.add_argument("--max-items-per-store", type=int, default=20)
    parser.add_argument("--development-only", action="store_true")
    parser.add_argument("--stratified-size", type=int)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    try:
        report = inspect_dataset(
            args.data_dir, acquired_on=args.acquired_on, sales_file=args.sales_file,
            sales_chunk_rows=args.sales_chunk_rows, narrow_chunk_rows=args.narrow_chunk_rows,
            store_ids=tuple(args.store), item_ids=tuple(args.item), max_stores=args.max_stores,
            max_items_per_store=args.max_items_per_store,
            development_only=args.development_only, stratified_size=args.stratified_size, selection_seed=args.seed,
        )
        write_report(report, args.output, args.data_dir)
    except (DatasetError, OSError) as exc:
        parser.exit(2, f"M5 inspection unavailable: {exc}\n")
    print(f"Inspected {len(report['files'])} files. Selected {report['subset']['series_count']} product/store series.")
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
