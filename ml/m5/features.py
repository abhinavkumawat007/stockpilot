"""Build causal daily M5 features from the verified development partition only."""

import argparse
import json
import tempfile
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.eda import DEFAULT_PREPARED, DEVELOPMENT_PATH, load_development
from ml.m5.inspect import MAX_EXACT_INTEGER
from ml.m5.normalize import WEEKDAYS
from ml.m5.preprocess import OUTPUT_SCHEMA, publish_result


FEATURE_VERSION = 1
DEFAULT_OUTPUT = Path("data/processed/m5-features")
ARTIFACT_NAME = "features.parquet"
BASE_COLUMNS = (
    "series_id", "source_id", "item_id", "store_id", "category_id", "department_id",
    "state_id", "day_id", "date", "units_sold",
)
# Nullable targets allow the pure builder to represent unknown observations. The
# verified development loader still requires every source target to be present.
BASE_SCHEMA = pa.schema([
    OUTPUT_SCHEMA.field(name).with_nullable(True) if name == "units_sold" else OUTPUT_SCHEMA.field(name)
    for name in BASE_COLUMNS
])


@dataclass(frozen=True)
class FeatureConfig:
    lags: tuple[int, ...] = (1, 7, 14, 28)
    windows: tuple[int, ...] = (7, 14, 28)

    def __post_init__(self):
        for name in ("lags", "windows"):
            values = getattr(self, name)
            if not values or any(type(value) is not int or not 1 <= value <= 1913 for value in values):
                raise DatasetError(f"{name} must contain positive integer calendar days up to 1913.")
            if len(set(values)) != len(values):
                raise DatasetError(f"Duplicate {name} are not allowed.")
            object.__setattr__(self, name, tuple(sorted(values)))


@dataclass(frozen=True)
class ColumnContract:
    field: pa.Field
    availability: str
    units: str
    sources: tuple[str, ...]
    lookback_days: int | str | None
    definition: str
    missing: str

    def manifest_entry(self) -> dict:
        return {
            "name": self.field.name, "type": str(self.field.type), "nullable": self.field.nullable,
            "availability": self.availability, "units": self.units, "source_columns": list(self.sources),
            "lookback_days": self.lookback_days, "definition": self.definition, "missing_rule": self.missing,
        }


def contracts(config: FeatureConfig) -> tuple[ColumnContract, ...]:
    columns = []
    for field in BASE_SCHEMA:
        name = field.name
        availability = "static_metadata"
        if name in ("series_id", "date"):
            availability = "observation_key"
        elif name in ("source_id", "day_id"):
            availability = "provenance_only"
        elif name == "units_sold":
            availability = "target_only"
        columns.append(ColumnContract(field, availability, "units sold" if name == "units_sold" else "identifier or date",
                                      (name,), None, "Original prepared source value.",
                                      "Unknown target remains null." if field.nullable else "Required."))

    def add(name, kind, availability, units, sources, lookback, definition, missing="Required.", nullable=True):
        columns.append(ColumnContract(pa.field(name, kind, nullable=nullable), availability, units,
                                      tuple(sources), lookback, definition, missing))

    calendar = "known_in_advance"
    sales = "previously_observed_sales"
    price = "previously_observed_price"
    for name, definition in (
        ("day_of_week", "ISO weekday, Monday=1 through Sunday=7."),
        ("day_of_month", "Calendar day of month, 1 through 31."),
        ("month", "Calendar month, 1 through 12."),
        ("week_of_year", "ISO week number, 1 through 53."),
    ):
        add(name, pa.int8(), calendar, "calendar number", ("date",), 0, definition, nullable=False)
    add("is_weekend", pa.bool_(), calendar, "boolean", ("date",), 0, "Saturday or Sunday.", nullable=False)
    for slot in (1, 2):
        add(f"event_{slot}", pa.bool_(), calendar, "boolean", (f"event_status_{slot}",), 0,
            "True for a present event; false for a known absent event.", "Unknown event status is null.")
    add("snap_active", pa.bool_(), calendar, "boolean", ("state_id", "snap_CA", "snap_TX", "snap_WI"), 0,
        "SNAP calendar flag for the series' state.", "Unknown state or flag is null.")

    for lag in config.lags:
        add(f"lag_{lag}", pa.int64(), sales, "units sold", ("units_sold",), lag,
            f"Recorded sales on t-{lag} calendar days.", "Null if that date or quantity is unavailable.")
    for window in config.windows:
        for statistic, kind, units, definition in (
            ("mean", pa.float64(), "units sold", "Arithmetic mean."),
            ("std", pa.float64(), "units sold", "Sample standard deviation (ddof=1)."),
            ("min", pa.int64(), "units sold", "Minimum."),
            ("max", pa.int64(), "units sold", "Maximum."),
            ("zero_ratio", pa.float64(), "fraction", "Count of zero-sales days divided by window days."),
            ("nonzero_days", pa.int32(), "days", "Count of strictly positive-sales days."),
        ):
            missing = "Null unless every calendar day in the window has a recorded quantity."
            if statistic == "std":
                missing += " Null for a one-day window."
            add(f"rolling_{statistic}_{window}", kind, sales, units, ("units_sold",), window,
                f"{definition} Uses dates t-{window} through t-1 inclusive.", missing)
    add("historical_observed_days", pa.int32(), sales, "days", ("units_sold",), "all_prior",
        "Count of recorded sales observations strictly before t.", nullable=False)
    add("historical_zero_ratio", pa.float64(), sales, "fraction", ("units_sold",), "all_prior",
        "Prior recorded zero-sales days divided by prior recorded days.", "Null with no prior recorded days.")
    add("days_since_last_positive", pa.int32(), sales, "calendar days", ("date", "units_sold"), "all_prior",
        "Calendar days since most recent prior recorded positive sale.", "Null until a prior positive sale exists.")
    add("historical_nonzero_mean", pa.float64(), sales, "units sold", ("units_sold",), "all_prior",
        "Mean of strictly positive recorded quantities before t.", "Null until a prior positive sale exists.")

    price_type = OUTPUT_SCHEMA.field("sell_price").type
    add("price_lag_1", price_type, price, "source selling-price units", ("sell_price",), 1,
        "Selling price recorded for calendar date t-1.", "Null for missing date or missing price.")
    add("price_lag_1_missing", pa.bool_(), price, "boolean", ("sell_price",), 1,
        "True when the t-1 observed price is unavailable, including the first date.", nullable=False)
    add("price_change_1d", price_type, price, "source selling-price units", ("sell_price",), 2,
        "Observed price on t-1 minus observed price on t-2.", "Null unless both dated prices are recorded.")
    add("price_relative_change_1d", pa.float64(), price, "fraction", ("sell_price",), 2,
        "(Price[t-1] minus price[t-2]) / price[t-2].", "Null unless both prices are recorded and t-2 price is positive.")
    return tuple(columns)


def feature_schema(config: FeatureConfig = FeatureConfig()) -> pa.Schema:
    return pa.schema([column.field for column in contracts(config)])


def aligned_series(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate one series and sort by timezone-free calendar date."""
    required = set(OUTPUT_SCHEMA.names) - {"wm_yr_wk", "event_name_1", "event_type_1", "event_name_2", "event_type_2"}
    if frame.empty or not required.issubset(frame.columns):
        raise DatasetError("Feature generation requires one nonempty prepared series with calendar and price fields.")
    if any(frame[name].isna().any() or frame[name].nunique() != 1 for name in BASE_COLUMNS[:7]):
        raise DatasetError("Feature generation requires one consistent product/store identity.")
    first = frame.iloc[0]
    if first["series_id"] != f"{first['item_id']}_{first['store_id']}" or first["source_id"] != f"{first['series_id']}_validation":
        raise DatasetError("Feature series identity must refer to the validation source.")
    try:
        dates = pd.DatetimeIndex(pd.to_datetime(frame["date"], errors="raise"))
        if dates.tz is not None or dates.hasnans or not dates.equals(dates.normalize()):
            raise DatasetError("Feature dates must be timezone-free calendar days.")
        if dates.has_duplicates:
            raise DatasetError("Duplicate series/date observations.")
        result = frame.assign(date=dates).sort_values("date").set_index("date", drop=False)
        dates = result.index
        day_ids = result["day_id"]
        if not day_ids.str.fullmatch(r"d_[1-9][0-9]*").fillna(False).all():
            raise DatasetError("Invalid calendar day identifier.")
        day_numbers = day_ids.str[2:].astype(int)
        if not np.array_equal(day_numbers - day_numbers.iloc[0], (dates - dates[0]).days):
            raise DatasetError("Calendar day identifiers and dates disagree.")
        if not all(np.array_equal(result[column], expected) for column, expected in (
            ("weekday", [WEEKDAYS[number] for number in dates.dayofweek]),
            ("wday", (dates.dayofweek + 2) % 7 + 1), ("month", dates.month), ("year", dates.year),
        )):
            raise DatasetError("Prepared calendar fields disagree with observation dates.")
        quantities = pd.array(result["units_sold"], dtype="Int64")
        if ((quantities < 0) | (quantities > MAX_EXACT_INTEGER)).any():
            raise DatasetError("Invalid nonnegative whole sales quantity.")
        result["units_sold"] = quantities
        return result
    except (TypeError, ValueError, OverflowError) as exc:
        if isinstance(exc, DatasetError):
            raise
        raise DatasetError("Invalid dated feature source observation.") from exc


def historical_sales_columns(units: pd.Series, config: FeatureConfig, *, through_current: bool = False) -> pd.DataFrame:
    """Calculate causal sales statistics on a dense dated, nullable daily series.

    The original one-step features use dates before the row. Direct forecasting
    instead anchors the same windows at the last observed origin day.
    """
    past = units if through_current else units.shift(1)
    zero = past.eq(0)
    positive = past.gt(0)
    output = {}
    # Recursive forecasts preserve fractional expected units in historical windows.
    extrema_dtype = "Int64" if pd.api.types.is_integer_dtype(units.dtype) else "Float64"
    for lag in config.lags:
        output[f"lag_{lag}"] = units.shift(lag - int(through_current))
    for window in config.windows:
        rolling = past.rolling(window, min_periods=window)
        output[f"rolling_mean_{window}"] = rolling.mean()
        output[f"rolling_std_{window}"] = rolling.std(ddof=1)
        output[f"rolling_min_{window}"] = rolling.min().astype(extrema_dtype)
        output[f"rolling_max_{window}"] = rolling.max().astype(extrema_dtype)
        output[f"rolling_zero_ratio_{window}"] = zero.rolling(window, min_periods=window).mean()
        output[f"rolling_nonzero_days_{window}"] = positive.rolling(window, min_periods=window).sum().astype("Int32")
    observed_days = past.notna().cumsum()
    output["historical_observed_days"] = observed_days
    output["historical_zero_ratio"] = zero.fillna(False).cumsum() / observed_days.where(observed_days.gt(0))
    calendar_dates = pd.Series(units.index, index=units.index)
    last_positive = calendar_dates.where(units.gt(0).fillna(False))
    if not through_current:
        last_positive = last_positive.shift(1)
    output["days_since_last_positive"] = (calendar_dates - last_positive.ffill()).dt.days.astype("Int32")
    output["historical_nonzero_mean"] = past.where(positive.fillna(False)).expanding(min_periods=1).mean()
    return pd.DataFrame(output, index=units.index)


def build_series_features(frame: pd.DataFrame, config: FeatureConfig = FeatureConfig()) -> pa.Table:
    """Compute each row from the observation date and strictly prior series history."""
    source = aligned_series(frame)
    dates = source.index
    output = source[list(BASE_COLUMNS)].copy()
    output["day_of_week"] = dates.dayofweek + 1
    output["day_of_month"] = dates.day
    output["month"] = dates.month
    output["week_of_year"] = dates.isocalendar().week
    output["is_weekend"] = dates.dayofweek >= 5
    for slot in (1, 2):
        status = source[f"event_status_{slot}"]
        if not status.isin(["present", "absent", "unknown"]).all():
            raise DatasetError("Invalid prepared calendar event status.")
        output[f"event_{slot}"] = status.map({"present": True, "absent": False, "unknown": None}).astype("boolean")
    state = source["state_id"].iloc[0]
    output["snap_active"] = source[f"snap_{state}"].astype("boolean") if state in ("CA", "TX", "WI") else pd.NA

    # Densify the calendar only within this series. Gaps remain unknown; output
    # is reindexed back to the original observed dates, with no fabricated rows.
    calendar = pd.date_range(dates[0], dates[-1], freq="D")
    units = source["units_sold"].reindex(calendar)
    historical = historical_sales_columns(units, config)
    for name in historical:
        output[name] = historical[name]

    prices = source["sell_price"]
    for value in prices.dropna():
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise DatasetError("Selling prices must be finite nonnegative source decimals.")
    if (prices.notna() & ~source["price_record_present"].eq(True)).any():
        raise DatasetError("Recorded selling price has no corresponding source price key.")
    price_lag_1 = prices.reindex(calendar).shift(1).reindex(dates)
    price_lag_2 = prices.reindex(calendar).shift(2).reindex(dates)
    changes, relative = [], []
    for current, previous in zip(price_lag_1, price_lag_2, strict=True):
        if pd.isna(current) or pd.isna(previous):
            changes.append(None)
            relative.append(None)
        else:
            difference = current - previous
            changes.append(difference)
            relative.append(float(difference / previous) if previous > 0 else None)
    output["price_lag_1"] = price_lag_1
    output["price_lag_1_missing"] = price_lag_1.isna()
    output["price_change_1d"] = changes
    output["price_relative_change_1d"] = relative
    return pa.Table.from_pandas(output, schema=feature_schema(config), preserve_index=False).replace_schema_metadata(None)


def verify_written(path: Path, frame: pd.DataFrame, schema: pa.Schema, expected_missing: Counter) -> None:
    """Check the Parquet output one series at a time against original identities and targets."""
    missing = Counter()
    with pq.ParquetFile(path) as parquet:
        if not parquet.schema_arrow.equals(schema) or parquet.metadata.num_rows != len(frame):
            raise DatasetError("Stored feature schema or row count differs from expected.")
        groups = frame.groupby("series_id", sort=True)
        if parquet.num_row_groups != groups.ngroups:
            raise DatasetError("Stored feature row groups do not match source series.")
        for index, (_, group) in enumerate(groups):
            actual = parquet.read_row_group(index)
            expected = pa.Table.from_pandas(group, schema=BASE_SCHEMA, preserve_index=False).replace_schema_metadata(None)
            if not actual.select(BASE_COLUMNS).equals(expected):
                raise DatasetError("Stored feature identifiers, dates or target quantities differ from source.")
            missing.update({name: actual[name].null_count for name in schema.names})
        if missing != expected_missing:
            raise DatasetError("Stored feature missing-value counts differ from generated counts.")


def run_features(prepared: Path = DEFAULT_PREPARED, output: Path = DEFAULT_OUTPUT,
                 config: FeatureConfig = FeatureConfig()) -> dict:
    prepared, output = prepared.resolve(), output.resolve()
    raw = Path(__file__).resolve().parents[2] / "data/raw"
    if any(output.is_relative_to(root) or root.is_relative_to(output) for root in (prepared, raw.resolve())):
        raise DatasetError("Feature outputs must be separate from prepared and raw sources.")
    if output.exists():
        expected_names = {"manifest.json", ARTIFACT_NAME}
        if (not output.is_dir() or {path.name for path in output.iterdir()} != expected_names
                or any((output / name).is_symlink() or not (output / name).is_file() for name in expected_names)):
            raise DatasetError("Existing feature output contains unexpected files. Choose a new directory.")
    frame, context = load_development(prepared)
    schema = feature_schema(config)
    missing = Counter()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".m5-features-", dir=output.parent) as temporary:
        staged = Path(temporary) / "features"
        staged.mkdir()
        artifact = staged / ARTIFACT_NAME
        with pq.ParquetWriter(artifact, schema, compression="zstd") as writer:
            for _, group in frame.groupby("series_id", sort=True):
                table = build_series_features(group, config)
                writer.write_table(table, row_group_size=table.num_rows)
                missing.update({name: table[name].null_count for name in schema.names})
        verify_written(artifact, frame, schema, missing)
        if (file_metadata(prepared / DEVELOPMENT_PATH)["sha256"] != context["development_sha256"]
                or file_metadata(prepared / "manifest.json")["sha256"] != context["preprocessing_manifest_sha256"]):
            raise DatasetError("Development inputs changed during feature generation.")
        manifest = {
            "schema_version": FEATURE_VERSION, "processing_version": "m5-causal-features-v1",
            "scope": "development subset only", "input": context,
            "versions": {"python": python_version(), "numpy": np.__version__, "pandas": pd.__version__, "pyarrow": pa.__version__},
            "configuration": {"lags": list(config.lags), "windows": list(config.windows),
                              "rolling_min_observations": "full calendar window", "rolling_std_ddof": 1,
                              "price_as_of": "strictly before observation date", "warmup_rows": "retained",
                              "series_order": "ascending series_id, ascending date", "compression": "zstd"},
            "schema": [column.manifest_entry() for column in contracts(config)],
            "artifacts": {"features": {"path": ARTIFACT_NAME, **file_metadata(artifact),
                                        "row_count": len(frame), "series_count": context["series_count"],
                                        "unique_series_date_count": len(frame), "date_coverage": context["date_coverage"],
                                        "generated_feature_count": len(schema) - len(BASE_SCHEMA),
                                        "column_count": len(schema), "units_sold_total": sum(map(int, frame["units_sold"])),
                                        "zero_sales_rows": int(frame["units_sold"].eq(0).sum()),
                                        "missing_values_by_column": dict(missing)}},
        }
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        publish_result(staged, output, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-dir", type=Path, default=DEFAULT_PREPARED)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--lags", nargs="+", type=int, default=[1, 7, 14, 28])
    parser.add_argument("--windows", nargs="+", type=int, default=[7, 14, 28])
    args = parser.parse_args()
    try:
        manifest = run_features(args.prepared_dir, args.output_dir, FeatureConfig(tuple(args.lags), tuple(args.windows)))
    except (DatasetError, OSError, pa.ArrowException) as exc:
        parser.exit(2, f"M5 feature generation rejected: {exc}\n")
    artifact = manifest["artifacts"]["features"]
    print(f"Generated {artifact['generated_feature_count']} features for {artifact['row_count']:,} observations across {artifact['series_count']} series.")
    print(f"Manifest: {args.output_dir / 'manifest.json'}")


if __name__ == "__main__":
    main()
