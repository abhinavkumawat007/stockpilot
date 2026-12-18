"""Read-only access to the official M5 Accuracy CSV layout."""

import csv
import hashlib
import warnings
from collections import Counter, defaultdict, deque
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

import pandas as pd


COMPETITION_URL = "https://www.kaggle.com/competitions/m5-forecasting-accuracy"
VALIDATION = "sales_train_validation.csv"
EVALUATION = "sales_train_evaluation.csv"
CALENDAR = "calendar.csv"
PRICES = "sell_prices.csv"
SUBMISSION = "sample_submission.csv"
FILES = (VALIDATION, EVALUATION, CALENDAR, PRICES, SUBMISSION)
SALES_IDS = ("id", "item_id", "dept_id", "cat_id", "store_id", "state_id")
CALENDAR_COLUMNS = (
    "date", "wm_yr_wk", "weekday", "wday", "month", "year", "d",
    "event_name_1", "event_type_1", "event_name_2", "event_type_2",
    "snap_CA", "snap_TX", "snap_WI",
)
CALENDAR_TEXT = ("date", "weekday", "d", "event_name_1", "event_type_1", "event_name_2", "event_type_2")
PRICE_COLUMNS = ("store_id", "item_id", "wm_yr_wk", "sell_price")
FORECAST_COLUMNS = tuple(f"F{i}" for i in range(1, 29))
EXPECTED_LAST_DAY = {VALIDATION: 1913, EVALUATION: 1941}
SeriesKey = tuple[str, str]  # store_id, item_id


class DatasetError(ValueError):
    """Invalid or unavailable local dataset input."""


def discover_files(directory: Path) -> dict[str, Path]:
    """Discover canonical filenames in the explicitly selected directory."""
    if not directory.is_dir():
        return {}
    return {name: directory / name for name in FILES if (directory / name).is_file()}


def development_files(directory: Path) -> dict[str, Path]:
    """Allowlist development inputs without opening evaluation or submission bytes."""
    directory = directory.resolve()
    paths = {name: directory / name for name in (VALIDATION, CALENDAR, PRICES)}
    sealed = directory / EVALUATION
    for name, path in paths.items():
        if (not path.is_file() or path.resolve() != path
                or (sealed.is_file() and path.samefile(sealed))):
            raise DatasetError(f"Missing or aliased development input: {name}.")
    return paths


def require_core_files(files: dict[str, Path]) -> None:
    missing = [name for name in (CALENDAR, PRICES) if name not in files]
    if not any(name in files for name in (VALIDATION, EVALUATION)):
        missing.append(f"{VALIDATION} or {EVALUATION}")
    if missing:
        raise DatasetError("Missing required M5 files: " + ", ".join(missing) + ". Extract the official CSVs into --data-dir.")


def read_header(path: Path) -> tuple[str, ...]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            columns = tuple(next(csv.reader(stream, strict=True), ()))
    except (OSError, UnicodeError, csv.Error) as exc:
        raise DatasetError(f"Cannot read CSV header in {path.name}: {exc}") from exc
    if not columns or any(not column.strip() for column in columns):
        raise DatasetError(f"Empty or invalid header in {path.name}.")
    if len(set(columns)) != len(columns):
        raise DatasetError(f"Duplicate column names in {path.name}.")
    return columns


def require_columns(path: Path, columns: tuple[str, ...], required: Iterable[str]) -> None:
    missing = sorted(set(required) - set(columns))
    if missing:
        raise DatasetError(f"Missing columns in {path.name}: {', '.join(missing)}.")


def csv_records(path: Path, columns: tuple[str, ...]) -> Iterator[tuple[int, list[str]]]:
    """Stream original CSV tokens for exact validation, without dtype inference."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            if tuple(next(reader, ())) != columns:
                raise DatasetError(f"Header changed in {path.name}.")
            for line, row in enumerate(reader, 2):
                if len(row) != len(columns):
                    raise DatasetError(f"Incorrect field count in {path.name}, record {line}.")
                yield line, row
    except (OSError, UnicodeError, csv.Error) as exc:
        raise DatasetError(f"Cannot read {path.name}: {type(exc).__name__}.") from exc


def sales_days(path: Path, columns: tuple[str, ...] | None = None) -> tuple[str, ...]:
    columns = read_header(path) if columns is None else columns
    require_columns(path, columns, SALES_IDS)
    days = tuple(column for column in columns if column not in SALES_IDS)
    if not days or days != tuple(f"d_{i}" for i in range(1, len(days) + 1)):
        raise DatasetError(f"Sales days in {path.name} must be consecutive d_1, d_2, ... in chronological order.")
    return days


def csv_chunks(path: Path, text_columns: Iterable[str], chunk_rows: int) -> Iterator[pd.DataFrame]:
    if chunk_rows < 1:
        raise DatasetError("Chunk size must be a positive integer.")
    # Preserve identifiers and distinguish blank fields from other literal text.
    # Inference retains actual numeric dtypes and permits reporting malformed values.
    with warnings.catch_warnings():
        warnings.simplefilter("error", pd.errors.ParserWarning)
        try:
            with pd.read_csv(
                path, encoding="utf-8-sig", dtype=dict.fromkeys(text_columns, "string"),
                chunksize=chunk_rows, keep_default_na=False, na_values=[""],
                index_col=False, on_bad_lines="error", skip_blank_lines=False,
            ) as reader:
                yield from reader
        except (OSError, UnicodeError, ValueError, pd.errors.ParserError, pd.errors.ParserWarning) as exc:
            raise DatasetError(f"Cannot parse {path.name}: {type(exc).__name__}.") from exc


def file_metadata(path: Path) -> dict:
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("rb") as stream:
            while block := stream.read(1024 * 1024):
                digest.update(block)
                size += len(block)
    except OSError as exc:
        raise DatasetError(f"Cannot read {path.name}: {exc}") from exc
    return {"filename": path.name, "size_bytes": size, "sha256": digest.hexdigest()}


def valid_identifier(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


def select_series(
    pairs: Iterable[SeriesKey], *, store_ids: Iterable[str] = (), item_ids: Iterable[str] = (),
    max_stores: int = 1, max_items_per_store: int = 20,
) -> tuple[SeriesKey, ...]:
    """Choose series from observed identifiers with stable lexicographic ordering."""
    if max_stores < 1 or max_items_per_store < 1:
        raise DatasetError("Subset limits must be positive integers.")
    available: dict[str, set[str]] = defaultdict(set)
    for store, item in pairs:
        available[store].add(item)
    requested_stores = set(store_ids)
    requested_items = set(item_ids)
    unknown_stores = requested_stores - available.keys()
    if unknown_stores:
        raise DatasetError(f"Requested stores are absent: {', '.join(sorted(unknown_stores))}.")
    stores = sorted(requested_stores) if requested_stores else sorted(available)[:max_stores]
    if not stores:
        raise DatasetError("No valid product/store identifiers are available for subset selection.")

    if requested_items:
        absent = requested_items - set().union(*(available[store] for store in stores))
        if absent:
            raise DatasetError(f"Requested items are absent from selected stores: {', '.join(sorted(absent))}.")

    selected = []
    for store in stores:
        items = sorted(available[store] & requested_items) if requested_items else sorted(available[store])[:max_items_per_store]
        if not items:
            raise DatasetError(f"No requested items are available in store {store}.")
        selected.extend((store, item) for item in items)
    return tuple(selected)


def select_stratified_series(metadata: Mapping[SeriesKey, tuple[str, str]], *, size: int,
                             seed: int = 0) -> tuple[SeriesKey, ...]:
    """Balance store/category/department strata using identifiers only."""
    if type(size) is not int or not 1 <= size <= len(metadata) or type(seed) is not int:
        raise DatasetError("Stratified cohort size must fit available series and seed must be an integer.")
    strata = defaultdict(list)
    for (store, item), (category, department) in metadata.items():
        if not all(valid_identifier(value) for value in (store, item, category, department)):
            raise DatasetError("Invalid stratification metadata.")
        strata[(store, category, department)].append((store, item))
    # Hash only identifiers with a fixed seed; store participates to diversify
    # items even when the same product assortment occurs at multiple stores.
    queues = {key: deque(sorted(pairs, key=lambda pair: (
        hashlib.sha256(f"{seed}\0{pair[0]}\0{pair[1]}".encode()).hexdigest(), pair)))
        for key, pairs in strata.items()}
    allocation, categories, stores = Counter(), Counter(), Counter()
    selected = []
    for _ in range(size):
        stratum = min((key for key, queue in queues.items() if queue),
                      key=lambda key: (allocation[key], categories[key[1]], stores[key[0]], key))
        selected.append(queues[stratum].popleft())
        allocation[stratum] += 1
        categories[stratum[1]] += 1
        stores[stratum[0]] += 1
    return tuple(sorted(selected))


def iter_sales_subset(path: Path, series: Iterable[SeriesKey], chunk_rows: int = 256) -> Iterator[pd.DataFrame]:
    """Yield matching wide rows without reshaping, dropping dates or retaining other rows."""
    days = sales_days(path)
    selected = set(series)
    if not selected:
        raise DatasetError("Select at least one product/store pair.")
    for chunk in csv_chunks(path, SALES_IDS, chunk_rows):
        keys = pd.MultiIndex.from_frame(chunk[["store_id", "item_id"]])
        match = chunk.loc[keys.isin(selected), [*SALES_IDS, *days]]
        if not match.empty:
            yield match.copy()
