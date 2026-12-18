"""Prepare verified M5 daily research data in separate Parquet partitions."""

import argparse
import hashlib
import json
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5.dataset import (
    CALENDAR, EVALUATION, PRICES, VALIDATION, DatasetError, SeriesKey,
    development_files, discover_files, file_metadata, select_series, select_stratified_series,
)
from ml.m5.normalize import (
    PRICE_BATCH_ROWS, PRICE_SCALE, SalesFile, Series, index_prices, normalize_calendar,
    series_catalog, series_prices,
)


SCHEMA_VERSION = 1
OUTPUT_SCHEMA = pa.schema([
    *[pa.field(name, pa.string(), nullable=False) for name in (
        "series_id", "source_id", "item_id", "store_id", "category_id", "department_id", "state_id", "day_id",
    )],
    pa.field("date", pa.date32(), nullable=False),
    pa.field("units_sold", pa.int64(), nullable=False),
    pa.field("wm_yr_wk", pa.int32(), nullable=False),
    pa.field("weekday", pa.string(), nullable=False),
    pa.field("wday", pa.int8(), nullable=False),
    pa.field("month", pa.int8(), nullable=False),
    pa.field("year", pa.int16(), nullable=False),
    *[pa.field(f"event_{kind}_{slot}", pa.string(), nullable=kind != "status")
      for slot in (1, 2) for kind in ("name", "type", "status")],
    *[pa.field(name, pa.bool_(), nullable=False) for name in ("snap_CA", "snap_TX", "snap_WI")],
    pa.field("sell_price", pa.decimal128(18, PRICE_SCALE), nullable=True),
    pa.field("price_record_present", pa.bool_(), nullable=False),
])


def verified_inputs(directory: Path, inspection_path: Path, *, development_only: bool = False):
    files = development_files(directory) if development_only else discover_files(directory)
    required = {VALIDATION, CALENDAR, PRICES} if development_only else {VALIDATION, EVALUATION, CALENDAR, PRICES}
    if missing := required - files.keys():
        raise DatasetError(f"Missing required preprocessing files: {', '.join(sorted(missing))}.")
    try:
        report_bytes = inspection_path.read_bytes()
        report = json.loads(report_bytes)
        if development_only and (report.get("scope") != "development_only" or report.get("schema_version") != 1):
            raise DatasetError("Development-only preprocessing requires a development-only inspection report.")
        inspected = report["files"]
        if set(files) != set(inspected):
            raise DatasetError("Available M5 files differ from the inspection report.")
        sources = {}
        for name, path in files.items():
            actual = file_metadata(path)
            expected = inspected[name]
            if any(actual[key] != expected[key] for key in ("sha256", "size_bytes")):
                raise DatasetError(f"Source fingerprint differs from inspection: {name}.")
            sources[name] = actual | {"inspected_rows": expected["row_count"], "used": name in required}
        # The full-file Phase 6.1 quality scan is tied to these exact bytes.
        # Selected quantities are also validated directly without float inference.
        for name in (VALIDATION,) if development_only else (VALIDATION, EVALUATION):
            summary = inspected[name]
            if any(summary[key] for key in ("duplicate_id_rows", "duplicate_product_store_rows",
                                            "invalid_or_missing_identifier_rows", "id_suffix_or_pair_mismatch_rows")):
                raise DatasetError(f"Inspection reported invalid or duplicate sales identifiers in {name}.")
            quality = summary["observed_sales_quality"]
            if quality["invalid_values"] or quality["missing_values"]:
                raise DatasetError(f"Inspection reported invalid or missing sales quantities in {name}.")
        price_summary = inspected[PRICES]
        if (price_summary["duplicate_product_store_week_rows"] or price_summary["invalid_or_missing_key_rows"]
                or price_summary["week_ids_without_calendar"] or price_summary["price_quality"]["invalid_values"]):
            raise DatasetError("Inspection reported duplicate or invalid price records or calendar references.")
        provenance = {"source": {key: report["source"][key] for key in ("description", "competition_url", "acquired_on")},
                      "inspection_report_sha256": hashlib.sha256(report_bytes).hexdigest(), "source_files": sources}
    except (KeyError, TypeError, json.JSONDecodeError, OSError) as exc:
        raise DatasetError("Cannot read the verified Phase 6.1 inspection report.") from exc
    return files, inspected, provenance


def quantity_fingerprint(quantities) -> str:
    return hashlib.sha256(np.asarray(quantities, dtype="<i8").tobytes()).hexdigest()


def joined_series(meta: Series, quantities, calendar_rows: list[dict], prices: dict) -> pa.Table:
    count = len(calendar_rows)
    if len(quantities) != count:
        raise DatasetError(f"Sales/calendar cardinality mismatch for {meta.series_id}.")
    values = {name: [value] * count for name, value in meta.fields().items()}
    for name in calendar_rows[0]:
        values[name] = [row[name] for row in calendar_rows]
    values["units_sold"] = quantities
    values["sell_price"] = [prices.get(row["wm_yr_wk"]) for row in calendar_rows]
    values["price_record_present"] = [row["wm_yr_wk"] in prices for row in calendar_rows]
    return pa.Table.from_pydict(values, schema=OUTPUT_SCHEMA)


def verify_partition(path: Path, expected: dict[SeriesKey, tuple[Series, str]],
                     calendar_rows: list[dict], prices: sqlite3.Connection) -> dict:
    """Read back bounded row groups and verify each series against source quantities and keys."""
    count = len(calendar_rows)
    seen = set()
    missing, event_counts = Counter(), {"event_status_1": Counter(), "event_status_2": Counter()}
    rows = total_units = zero_sales = missing_price_keys = missing_price_values = 0
    parquet = pq.ParquetFile(path)
    try:
        if not parquet.schema_arrow.equals(OUTPUT_SCHEMA):
            raise DatasetError(f"Stored schema mismatch in {path.name}.")
        row_groups = parquet.num_row_groups
        for group_number in range(row_groups):
            group = parquet.read_row_group(group_number)
            if group.num_rows % count:
                raise DatasetError("Incomplete chronological series in a stored row group.")
            for offset in range(0, group.num_rows, count):
                table = group.slice(offset, count)
                key = (table["store_id"][0].as_py(), table["item_id"][0].as_py())
                if key in seen or key not in expected:
                    raise DatasetError("Duplicate or unexpected stored product/store series.")
                meta, digest = expected[key]
                units = table["units_sold"].to_numpy()
                if table["units_sold"].null_count or quantity_fingerprint(units) != digest:
                    raise DatasetError(f"Stored sales quantities differ from source for {meta.series_id}.")
                rebuilt = joined_series(meta, units, calendar_rows, series_prices(prices, key))
                if not table.equals(rebuilt):
                    raise DatasetError(f"Stored calendar, price or identifier join differs for {meta.series_id}.")
                seen.add(key)
                rows += count
                total_units += sum(map(int, units))
                zero_sales += int(np.count_nonzero(units == 0))
                missing_price_keys += table["price_record_present"].to_pylist().count(False)
                missing_price_values += table["sell_price"].null_count
                missing.update({field: table[field].null_count for field in OUTPUT_SCHEMA.names})
                for field in event_counts:
                    event_counts[field].update(table[field].to_pylist())
        if seen != expected.keys() or rows != len(expected) * count or parquet.metadata.num_rows != rows:
            raise DatasetError("Stored sales record count or series coverage differs from source.")
    finally:
        parquet.close()
    return {"row_count": rows, "unique_series_date_count": rows, "series_count": len(seen),
            "units_sold_total": total_units, "zero_sales_rows": zero_sales,
            "missing_values_by_column": dict(missing), "missing_price_key_rows": missing_price_keys,
            "price_record_missing_value_rows": missing_price_values - missing_price_keys,
            "event_status_counts": {field: dict(counts) for field, counts in event_counts.items()},
            "date_coverage": {"start": calendar_rows[0]["date"].isoformat(), "end": calendar_rows[-1]["date"].isoformat()},
            "day_range": {"first": calendar_rows[0]["day_id"], "last": calendar_rows[-1]["day_id"],
                          "days_per_series": count},
            "row_groups": row_groups}


def write_partition(layout: SalesFile, catalog: dict[SeriesKey, Series], selected: set[SeriesKey],
                    start_day: int, calendar: dict, prices: sqlite3.Connection, path: Path,
                    batch_series: int, validation_fingerprints: dict[SeriesKey, tuple[Series, str]] | None = None):
    days = layout.days[start_day:]
    calendar_rows = [calendar[day] for day in days]
    expected = {}
    seen = set()
    batch = []
    path.parent.mkdir(parents=True, exist_ok=True)
    with pq.ParquetWriter(path, OUTPUT_SCHEMA, compression="zstd") as writer:
        for meta, row in layout.records():
            if meta.key in seen or meta.key not in catalog or meta.identity != catalog[meta.key].identity:
                raise DatasetError(f"Unexpected, duplicate or inconsistent series in {layout.path.name}: {meta.source_id}.")
            seen.add(meta.key)
            if meta.key not in selected:
                continue
            values = layout.quantities(row)
            if validation_fingerprints is not None and quantity_fingerprint(values[:start_day]) != validation_fingerprints[meta.key][1]:
                raise DatasetError(f"Evaluation overlap differs from validation for {meta.series_id}.")
            quantities = values[start_day:]
            expected[meta.key] = (meta, quantity_fingerprint(quantities))
            batch.append(joined_series(meta, quantities, calendar_rows, series_prices(prices, meta.key)))
            if len(batch) == batch_series:
                table = pa.concat_tables(batch)
                writer.write_table(table, row_group_size=table.num_rows)
                batch.clear()
        if batch:
            table = pa.concat_tables(batch)
            writer.write_table(table, row_group_size=table.num_rows)
        if seen != catalog.keys() or expected.keys() != selected:
            raise DatasetError(f"Sales source series coverage differs in {layout.path.name}.")
    stats = verify_partition(path, expected, calendar_rows, prices)
    metadata = file_metadata(path)
    return expected, metadata | stats | {
        "source_file": layout.path.name,
        "source_rows_scanned": len(seen), "selected_source_rows": len(selected),
        "selected_source_day_cells": len(selected) * len(layout.days),
        "excluded_overlap_cells": len(selected) * start_day,
        "expected_output_rows": len(selected) * len(days),
    }


def publish_result(staged: Path, output: Path, manifest: dict) -> None:
    if output.exists():
        # Repeating identical inputs is safe; conflicting existing outputs remain intact.
        previous = output / "manifest.json"
        if not output.is_dir() or not previous.is_file() or previous.read_bytes() != (staged / "manifest.json").read_bytes():
            raise DatasetError(f"Output already exists with different contents: {output}. Choose a new output directory.")
        for artifact in manifest["artifacts"].values():
            if file_metadata(output / artifact["path"])["sha256"] != artifact["sha256"]:
                raise DatasetError(f"Existing artifact checksum mismatch: {artifact['path']}.")
    else:
        staged.rename(output)


def preprocess(
    directory: Path, inspection_path: Path, output: Path, *, store_ids: tuple[str, ...] = (),
    item_ids: tuple[str, ...] = (), max_stores: int = 1, max_items_per_store: int = 20,
    batch_series: int = 8, development_only: bool = False,
    stratified_size: int | None = None, selection_seed: int = 0,
) -> dict:
    if batch_series < 1:
        raise DatasetError("Series batch size must be positive.")
    repository_raw = Path(__file__).resolve().parents[2] / "data" / "raw"
    output = output.resolve()
    if any(output.is_relative_to(root.resolve()) for root in (directory, repository_raw)):
        raise DatasetError("Processed outputs must be outside raw storage.")
    if stratified_size is not None and (not development_only or store_ids or item_ids):
        raise DatasetError("Stratified preprocessing requires all available development metadata.")
    files, inspected, provenance = verified_inputs(directory, inspection_path, development_only=development_only)
    validation = SalesFile.open(files[VALIDATION], "validation")
    evaluation = None if development_only else SalesFile.open(files[EVALUATION], "evaluation")
    cutoff = len(validation.days)
    if development_only and cutoff > 1913:
        raise DatasetError("Development sales must end no later than d_1913.")
    if evaluation is not None and (evaluation.days[:cutoff] != validation.days or len(evaluation.days) <= cutoff):
        raise DatasetError("Evaluation sales must extend validation with strictly later observations.")
    for source in (validation,) if evaluation is None else (validation, evaluation):
        if len(source.days) != inspected[source.path.name]["day_columns"]["count"]:
            raise DatasetError("Sales day range differs from verified inspection.")
    catalog = series_catalog(validation)
    if (len(catalog) != inspected[VALIDATION]["row_count"]
            or (evaluation is not None and len(catalog) != inspected[EVALUATION]["row_count"])):
        raise DatasetError("Sales series counts differ from the verified inspection.")
    if stratified_size is not None:
        selected = select_stratified_series({key: (meta.category_id, meta.department_id) for key, meta in catalog.items()},
                                           size=stratified_size, seed=selection_seed)
    else:
        selected = select_series(catalog, store_ids=store_ids, item_ids=item_ids,
                                 max_stores=max_stores, max_items_per_store=max_items_per_store)
    if development_only:
        subset = json.loads(inspection_path.read_text())["subset"]
        if (subset["series"] != [{"store_id": store, "item_id": item} for store, item in selected]
                or subset["strategy"] != ("stratified" if stratified_size is not None else "lexicographic")
                or subset["stratified_size"] != stratified_size or subset["selection_seed"] != selection_seed
                or subset["max_stores"] != max_stores or subset["max_items_per_store"] != max_items_per_store
                or subset["requested_store_ids"] != sorted(set(store_ids)) or subset["requested_item_ids"] != sorted(set(item_ids))):
            raise DatasetError("Development preprocessing selection differs from its inspection report.")
    calendar = normalize_calendar(files[CALENDAR])
    observed_days = validation.days if evaluation is None else evaluation.days
    if len(calendar) != inspected[CALENDAR]["row_count"] or any(day not in calendar for day in observed_days):
        raise DatasetError("Calendar is missing required chronological sales dates.")
    weeks = {calendar[day]["wm_yr_wk"] for day in observed_days}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".m5-preprocess-", dir=output.parent) as temporary:
        scratch = Path(temporary)
        staged = scratch / "prepared"
        with closing(sqlite3.connect(scratch / "prices.sqlite")) as prices:
            price_info = index_prices(prices, files[PRICES], set(selected), weeks, inspected[PRICES]["row_count"])
            fingerprints, development = write_partition(
                validation, catalog, set(selected), 0, calendar, prices,
                staged / "development" / "sales.parquet", batch_series,
            )
            if evaluation is not None:
                _, holdout = write_partition(
                    evaluation, catalog, set(selected), cutoff, calendar, prices,
                    staged / "holdout" / "sales.parquet", batch_series, fingerprints,
                )
        if any(file_metadata(path)["sha256"] != provenance["source_files"][name]["sha256"] for name, path in files.items()):
            raise DatasetError("Raw inputs changed during preprocessing.")
        manifest = {
            "schema_version": SCHEMA_VERSION, **provenance,
            "versions": {"python": python_version(), "pandas": pd.__version__, "numpy": np.__version__, "pyarrow": pa.__version__},
            "parameters": {"batch_series": batch_series, "price_batch_rows": PRICE_BATCH_ROWS,
                           "price_scale": PRICE_SCALE, "storage": "parquet", "compression": "zstd",
                           "series_order": "source row order; ascending day within each series",
                           "development_cutoff": validation.days[-1],
                           "holdout_start": evaluation.days[cutoff] if evaluation is not None else None},
            "subset": {"requested_store_ids": sorted(set(store_ids)), "requested_item_ids": sorted(set(item_ids)),
                       "max_stores": max_stores, "max_items_per_store": max_items_per_store,
                       "series": [{"store_id": store, "item_id": item} for store, item in selected]},
            "price_index": price_info,
            "schema": [{"name": field.name, "type": str(field.type), "nullable": field.nullable} for field in OUTPUT_SCHEMA],
            "artifacts": {
                "development": {"path": "development/sales.parquet", "role": "initial development history", **development},
            },
        }
        if evaluation is not None:
            manifest["artifacts"]["holdout"] = {"path": "holdout/sales.parquet", "role": "separate later observations; excluded from model fitting", **holdout}
        if development_only:
            manifest["parameters"]["development_only"] = True
            manifest["subset"].update(strategy="stratified" if stratified_size is not None else "lexicographic",
                                      stratified_size=stratified_size, selection_seed=selection_seed)
            chosen = [catalog[key] for key in selected]
            manifest["subset"]["characteristics"] = {
                "series_count": len(chosen), "unique_products": len({meta.item_id for meta in chosen}),
                "stores": dict(sorted(Counter(meta.store_id for meta in chosen).items())),
                "categories": dict(sorted(Counter(meta.category_id for meta in chosen).items())),
                "departments": dict(sorted(Counter(meta.department_id for meta in chosen).items())),
                "states": dict(sorted(Counter(meta.state_id for meta in chosen).items())),
            }
        if file_metadata(inspection_path)["sha256"] != provenance["inspection_report_sha256"]:
            raise DatasetError("Inspection report changed during preprocessing.")
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        publish_result(staged, output, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw/m5-forecasting-accuracy"))
    parser.add_argument("--inspection-report", type=Path, default=Path("data/reports/m5-inspection.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed/m5-prepared"))
    parser.add_argument("--store", action="append", default=[])
    parser.add_argument("--item", action="append", default=[])
    parser.add_argument("--max-stores", type=int, default=1)
    parser.add_argument("--max-items-per-store", type=int, default=20)
    parser.add_argument("--batch-series", type=int, default=8)
    parser.add_argument("--development-only", action="store_true")
    parser.add_argument("--stratified-size", type=int)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    try:
        result = preprocess(args.data_dir, args.inspection_report, args.output_dir,
                            store_ids=tuple(args.store), item_ids=tuple(args.item),
                            max_stores=args.max_stores, max_items_per_store=args.max_items_per_store,
                            batch_series=args.batch_series, development_only=args.development_only,
                            stratified_size=args.stratified_size, selection_seed=args.seed)
    except (DatasetError, OSError, sqlite3.Error, pa.ArrowException) as exc:
        parser.exit(2, f"M5 preprocessing rejected: {exc}\n")
    for name, artifact in result["artifacts"].items():
        print(f"{name}: {artifact['row_count']:,} validated records, {artifact['size_bytes']:,} bytes")
    print(f"Manifest: {args.output_dir / 'manifest.json'}")


if __name__ == "__main__":
    main()
