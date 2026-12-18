"""Build development-only expanding-window backtests with origin-safe inputs."""

import argparse
import hashlib
import json
import tempfile
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path
from platform import python_version

import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.eda import DEFAULT_PREPARED, DEVELOPMENT_PATH, load_development
from ml.m5.features import (
    ARTIFACT_NAME as FEATURE_ARTIFACT, BASE_COLUMNS, BASE_SCHEMA, DEFAULT_OUTPUT as DEFAULT_FEATURES,
    FEATURE_VERSION, FeatureConfig, contracts, feature_schema,
)
from ml.m5.preprocess import publish_result


BACKTEST_VERSION = 1
DEFAULT_ORIGINS = (1829, 1857, 1885)
DEFAULT_HORIZON = 28
DEFAULT_OUTPUT = Path("data/processed/m5-backtest")
FOLDS_ARTIFACT = "folds.json"
STATIC_COLUMNS = ("item_id", "store_id", "category_id", "department_id", "state_id")
DATE_FEATURES = ("day_of_week", "day_of_month", "month", "week_of_year", "is_weekend")
KEY_COLUMNS = ("series_id", "date")
TARGET_COLUMNS = (*KEY_COLUMNS, "units_sold")
TARGET_SCHEMA = pa.schema([BASE_SCHEMA.field(name) for name in TARGET_COLUMNS])
FORECAST_KEYS = ("series_id", "forecast_origin", "date", "horizon_step")
ORIGIN_FIELD = pa.field("forecast_origin", pa.date32(), nullable=False)
HORIZON_FIELD = pa.field("horizon_step", pa.int8(), nullable=False)
CALENDAR_SCHEMA = pa.schema([BASE_SCHEMA.field(name) for name in KEY_COLUMNS] + [
    feature_schema().field(name) for name in DATE_FEATURES
])
PREDICTION_SCHEMA = pa.schema([
    BASE_SCHEMA.field("series_id"), *[BASE_SCHEMA.field(name) for name in STATIC_COLUMNS],
    ORIGIN_FIELD, BASE_SCHEMA.field("date"), HORIZON_FIELD,
    *[CALENDAR_SCHEMA.field(name) for name in DATE_FEATURES],
])
EVALUATION_SCHEMA = pa.schema([
    BASE_SCHEMA.field("series_id"), ORIGIN_FIELD, BASE_SCHEMA.field("date"), HORIZON_FIELD,
    BASE_SCHEMA.field("units_sold"),
])


@dataclass(frozen=True)
class SeriesRows:
    series_id: str
    train_start: int
    train_stop: int
    validation_start: int
    validation_stop: int


@dataclass(frozen=True)
class FoldDefinition:
    fold_id: str
    first_date: date
    origin_day: int
    horizon: int
    series_rows: tuple[SeriesRows, ...]

    @property
    def origin(self) -> date:
        return self.first_date + timedelta(days=self.origin_day - 1)

    @property
    def validation_start(self) -> date:
        return self.origin + timedelta(days=1)

    @property
    def validation_end(self) -> date:
        return self.origin + timedelta(days=self.horizon)

    @property
    def train_count(self) -> int:
        return self.origin_day * len(self.series_rows)

    @property
    def validation_count(self) -> int:
        return self.horizon * len(self.series_rows)

    def manifest_entry(self) -> dict:
        return {
            "fold_id": self.fold_id, "forecast_origin": self.origin.isoformat(), "forecast_horizon_days": self.horizon,
            "training": {"first_day": "d_1", "last_day": f"d_{self.origin_day}",
                         "start": self.first_date.isoformat(), "end": self.origin.isoformat(),
                         "row_count": self.train_count},
            "validation_targets": {"first_day": f"d_{self.origin_day + 1}", "last_day": f"d_{self.origin_day + self.horizon}",
                                   "start": self.validation_start.isoformat(), "end": self.validation_end.isoformat(),
                                   "row_count": self.validation_count},
            "series_count": len(self.series_rows),
            "row_ranges": [{"series_id": rows.series_id, "training": [rows.train_start, rows.train_stop],
                            "validation_targets": [rows.validation_start, rows.validation_stop]} for rows in self.series_rows],
        }


def generate_folds(table: pa.Table, origins: tuple[int, ...] = DEFAULT_ORIGINS,
                   horizon: int = DEFAULT_HORIZON) -> tuple[FoldDefinition, ...]:
    """Require identical complete development dates for every sorted series."""
    if type(horizon) is not int or not 1 <= horizon <= 28:
        raise DatasetError("Forecast horizon must be an integer from 1 to 28 calendar days.")
    if (not origins or any(type(origin) is not int or origin < 1 or origin + horizon > 1913 for origin in origins)
            or any(right < left + horizon for left, right in zip(origins, origins[1:]))):
        raise DatasetError("Origins must be increasing, nonoverlapping and bounded by d_1913.")
    if not table.num_rows or not {"series_id", "source_id", "date", "day_id"}.issubset(table.column_names):
        raise DatasetError("Fold generation requires dated development series.")
    ids, sources = table["series_id"].to_pylist(), table["source_id"].to_pylist()
    dates, days = table["date"].to_pylist(), table["day_id"].to_pylist()
    first_date = dates[0]
    if type(first_date) is not date:
        raise DatasetError("Expected timezone-free Date32 observations.")
    offset, size, previous = 0, None, None
    offsets = []
    for series_id, group in groupby(ids):
        count = sum(1 for _ in group)
        if not isinstance(series_id, str) or (previous is not None and series_id <= previous):
            raise DatasetError("Series must be unique contiguous blocks in ascending identifier order.")
        if size is None:
            size = count
        end = offset + count
        if (count != size or count > 1913 or dates[offset:end] != [first_date + timedelta(days=i) for i in range(count)]
                or days[offset:end] != [f"d_{i+1}" for i in range(count)]
                or sources[offset:end] != [f"{series_id}_validation"] * count):
            raise DatasetError("Every series must share unique complete validation-history calendar dates through the same cutoff.")
        offsets.append((series_id, offset))
        offset = end
        previous = series_id
    if origins[-1] + horizon > size:
        raise DatasetError("Requested validation window exceeds the available development history.")
    return tuple(FoldDefinition(f"fold_{i}", first_date, origin, horizon, tuple(
        SeriesRows(series_id, start, start + origin, start + origin, start + origin + horizon)
        for series_id, start in offsets
    )) for i, origin in enumerate(origins, start=1))


def select_rows(table: pa.Table, fold: FoldDefinition, *, validation: bool = False) -> pa.Table:
    # Materialize only selected rows at the model boundary, so historical tables
    # do not even share backing buffers with later observations. Persist ranges only.
    ranges = [(rows.validation_start, rows.validation_stop) if validation else (rows.train_start, rows.train_stop)
              for rows in fold.series_rows]
    if any(not 0 <= start < stop <= table.num_rows for start, stop in ranges):
        raise DatasetError("Fold row range falls outside the verified feature table.")
    indices = pa.array([index for start, stop in ranges for index in range(start, stop)], type=pa.int64())
    return table.take(indices)


def check_keys(table: pa.Table, fold: FoldDefinition, *, validation: bool = False) -> None:
    days = fold.horizon if validation else fold.origin_day
    first = fold.validation_start if validation else fold.first_date
    expected_dates = [first + timedelta(days=i) for i in range(days)]
    expected_ids = [rows.series_id for rows in fold.series_rows for _ in range(days)]
    if (table.num_rows != len(expected_ids) or table["series_id"].to_pylist() != expected_ids
            or table["date"].to_pylist() != expected_dates * len(fold.series_rows)):
        raise DatasetError("Rows do not match the fold's chronological series/date information boundary.")


def history_schema(config: FeatureConfig) -> pa.Schema:
    # Historical target and provenance have separate roles and cannot be model columns.
    return pa.schema([column.field for column in contracts(config)
                      if column.availability not in ("target_only", "provenance_only")])


def calendar_inputs(fold: FoldDefinition) -> pa.Table:
    """Construct known dates without consulting any future precomputed feature or label."""
    dates = [fold.origin + timedelta(days=i) for i in range(1, fold.horizon + 1)]
    per_series = {
        "date": dates, "day_of_week": [day.isoweekday() for day in dates],
        "day_of_month": [day.day for day in dates], "month": [day.month for day in dates],
        "week_of_year": [day.isocalendar().week for day in dates], "is_weekend": [day.weekday() >= 5 for day in dates],
    }
    return pa.Table.from_pydict({
        "series_id": [rows.series_id for rows in fold.series_rows for _ in dates],
        **{name: values * len(fold.series_rows) for name, values in per_series.items()},
    }, schema=CALENDAR_SCHEMA)


def require_schema(table: pa.Table, expected: pa.Schema, operation: str) -> None:
    if not table.schema.equals(expected):
        disallowed = sorted(set(table.column_names) - set(expected.names))
        raise DatasetError(f"{operation} schema mismatch. Unavailable or unexpected columns: {disallowed}.")


@dataclass(frozen=True)
class FoldPreprocessor:
    """Training-only identity and missing-value contract; no fitted numeric transform."""
    fold: FoldDefinition
    identities: tuple[tuple[str, tuple[str, ...]], ...]
    training_missing_counts: dict[str, int]

    @classmethod
    def fit(cls, training_inputs: pa.Table, fold: FoldDefinition, config: FeatureConfig) -> "FoldPreprocessor":
        require_schema(training_inputs, history_schema(config), "Training input")
        check_keys(training_inputs, fold)
        identities = []
        for i, rows in enumerate(fold.series_rows):
            group = training_inputs.slice(i * fold.origin_day, fold.origin_day)
            identity = tuple(group[name][0].as_py() for name in STATIC_COLUMNS)
            if any(value is None or group[name].to_pylist() != [value] * fold.origin_day
                   for name, value in zip(STATIC_COLUMNS, identity, strict=True)):
                raise DatasetError("Static metadata is missing or inconsistent in training history.")
            identities.append((rows.series_id, identity))
        return cls(fold, tuple(identities), {name: training_inputs[name].null_count for name in training_inputs.column_names})

    def transform_prediction(self, future_calendar: pa.Table) -> pa.Table:
        # Reject any realized future target, lag, price or schedule without verified origin availability.
        require_schema(future_calendar, CALENDAR_SCHEMA, "Prediction calendar")
        if not future_calendar.equals(calendar_inputs(self.fold)):
            raise DatasetError("Prediction calendar must match origin-derived dates and calendar fields.")
        ids = dict(self.identities)
        series = future_calendar["series_id"].to_pylist()
        result = pa.Table.from_pydict({
            "series_id": series,
            **{name: [ids[key][i] for key in series] for i, name in enumerate(STATIC_COLUMNS)},
            "forecast_origin": [self.fold.origin] * len(series), "date": future_calendar["date"],
            "horizon_step": list(range(1, self.fold.horizon + 1)) * len(self.fold.series_rows),
            **{name: future_calendar[name] for name in DATE_FEATURES},
        }, schema=PREDICTION_SCHEMA)
        self.assert_prediction_inputs(result)
        return result

    def assert_prediction_inputs(self, table: pa.Table) -> None:
        require_schema(table, PREDICTION_SCHEMA, "Prediction input")
        check_keys(table, self.fold, validation=True)
        if (table["forecast_origin"].to_pylist() != [self.fold.origin] * self.fold.validation_count
                or table["horizon_step"].to_pylist() != list(range(1, self.fold.horizon + 1)) * len(self.fold.series_rows)
                or not table.select(CALENDAR_SCHEMA.names).equals(calendar_inputs(self.fold))):
            raise DatasetError("Prediction inputs disagree with the fold origin, steps or date-derived fields.")
        ids = dict(self.identities)
        keys = table["series_id"].to_pylist()
        if any(table[name].to_pylist() != [ids[key][i] for key in keys] for i, name in enumerate(STATIC_COLUMNS)):
            raise DatasetError("Prediction static metadata must come from training history available at the origin.")

    def manifest_entry(self) -> dict:
        return {
            "fit_through": self.fold.origin.isoformat(), "fit_row_count": self.fold.train_count,
            "identity_series_count": len(self.identities), "categorical_policy": "retain original strings; static identity checked on training only",
            "numeric_policy": "identity; no learned scaling, encoding or imputation",
            "missing_policy": "preserve Arrow nulls and original missing-price indicator",
            "training_missing_counts": self.training_missing_counts,
        }


@dataclass(frozen=True)
class ForecastInputs:
    """Only this object is supplied to future forecasting code at the fixed origin."""
    fold: FoldDefinition
    history_inputs: pa.Table
    history_targets: pa.Table
    prediction_inputs: pa.Table
    preprocessing: FoldPreprocessor
    feature_schema_version: int = FEATURE_VERSION


def prepare_forecast_inputs(table: pa.Table, fold: FoldDefinition,
                            config: FeatureConfig = FeatureConfig()) -> ForecastInputs:
    require_schema(table, feature_schema(config), "Feature artifact")
    history = select_rows(table.select(history_schema(config).names), fold)
    targets = select_rows(table.select(TARGET_COLUMNS), fold)
    check_keys(targets, fold)
    preprocessor = FoldPreprocessor.fit(history, fold, config)
    prediction = preprocessor.transform_prediction(calendar_inputs(fold))
    return ForecastInputs(fold, history, targets, prediction, preprocessor)


def prepare_validation_targets(table: pa.Table, fold: FoldDefinition) -> pa.Table:
    """Read only scoring labels and their keys; never return them as prediction inputs."""
    targets = select_rows(table.select(TARGET_COLUMNS), fold, validation=True)
    return format_validation_targets(targets, fold)


def format_validation_targets(targets: pa.Table, fold: FoldDefinition) -> pa.Table:
    """Bind already isolated validation labels to the fixed-origin scoring keys."""
    require_schema(targets, TARGET_SCHEMA, "Validation target")
    check_keys(targets, fold, validation=True)
    return pa.Table.from_pydict({
        "series_id": targets["series_id"], "forecast_origin": [fold.origin] * targets.num_rows,
        "date": targets["date"], "horizon_step": list(range(1, fold.horizon + 1)) * len(fold.series_rows),
        "units_sold": targets["units_sold"],
    }, schema=EVALUATION_SCHEMA)


def availability_contract(config: FeatureConfig) -> list[dict]:
    result = []
    for column in contracts(config):
        name = column.field.name
        if name in DATE_FEATURES:
            use = "derive_from_forecast_date"
        elif name in STATIC_COLUMNS:
            use = "training_identity_at_origin"
        elif name in KEY_COLUMNS:
            use = "forecast_key"
        elif column.availability == "known_in_advance":
            use = "unavailable_future_without_origin_dated_schedule"
        elif column.availability in ("previously_observed_sales", "previously_observed_price"):
            use = "history_only_at_fixed_origin"
        elif column.availability == "target_only":
            use = "history_label_or_separate_scoring_label"
        else:
            use = "provenance_only"
        result.append(column.manifest_entry() | {"fixed_origin_use": use})
    return result


EVALUATION_METRICS = {
    "MAE": {"formula": "mean(abs(forecast - actual))", "units": "units sold"},
    "RMSE": {"formula": "sqrt(mean((forecast - actual)^2))", "units": "units sold"},
    "WAPE": {"formula": "sum(abs(forecast - actual)) / sum(actual)", "units": "fraction",
             "undefined": "null when summed actual units are zero; retain the absolute error and sample count"},
    "bias": {"formula": "mean(forecast - actual)", "units": "units sold", "sign": "positive means overforecast"},
    "MASE_optional": {"formula": "validation MAE / training seasonal-naive mean absolute difference",
                      "seasonal_period_days": 7, "scale": "within-series and fold mean(abs(y[t] - y[t-7])) over valid training pairs dated at or before origin",
                      "undefined": "null if no valid training pairs or scale is zero; report valid series count"},
}


def load_verified_features(prepared: Path, feature_dir: Path) -> tuple[pa.Table, FeatureConfig, dict]:
    """Validate the explicit feature artifact against the original development data."""
    feature_dir = feature_dir.resolve()
    try:
        manifest_path = feature_dir / "manifest.json"
        artifact_path = feature_dir / FEATURE_ARTIFACT
        if manifest_path.resolve() != manifest_path or artifact_path.resolve() != artifact_path:
            raise DatasetError("Feature artifact and manifest must use their declared paths.")
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
        metadata = manifest["artifacts"]["features"]
        if (manifest["schema_version"] != FEATURE_VERSION or manifest["processing_version"] != "m5-causal-features-v1"
                or manifest["scope"] != "development subset only" or metadata["path"] != FEATURE_ARTIFACT):
            raise DatasetError("Declared causal development feature artifact is required.")
        config = FeatureConfig(tuple(manifest["configuration"]["lags"]), tuple(manifest["configuration"]["windows"]))
        if manifest["schema"] != [column.manifest_entry() for column in contracts(config)]:
            raise DatasetError("Feature manifest contract differs from the supported feature schema.")
        if artifact_path.stat().st_size != metadata["size_bytes"]:
            raise DatasetError("Feature artifact length differs from its manifest.")
        fingerprint = file_metadata(artifact_path)
        if fingerprint["sha256"] != metadata["sha256"]:
            raise DatasetError("Feature artifact checksum differs from its manifest.")
        frame, context = load_development(prepared)
        if context != manifest["input"]:
            raise DatasetError("Feature manifest is not bound to the verified development input.")
        with pq.ParquetFile(artifact_path) as parquet:
            if not parquet.schema_arrow.equals(feature_schema(config)):
                raise DatasetError("Feature artifact schema differs from its manifest.")
            table = parquet.read()
        expected = pa.Table.from_pandas(frame, schema=BASE_SCHEMA, preserve_index=False).replace_schema_metadata(None)
        if (not table.select(BASE_COLUMNS).equals(expected) or table.num_rows != metadata["row_count"]
                or metadata["series_count"] != context["series_count"]
                or metadata["unique_series_date_count"] != table.num_rows
                or metadata["date_coverage"] != context["date_coverage"]
                or metadata["column_count"] != table.num_columns
                or metadata["generated_feature_count"] != table.num_columns - len(BASE_COLUMNS)
                or metadata["units_sold_total"] != sum(map(int, frame["units_sold"]))
                or metadata["zero_sales_rows"] != int(frame["units_sold"].eq(0).sum())
                or metadata["missing_values_by_column"] != {name: table[name].null_count for name in table.column_names}):
            raise DatasetError("Feature artifact does not preserve verified development rows, coverage or schema.")
    except (OSError, KeyError, TypeError, ValueError, pa.ArrowException) as exc:
        if isinstance(exc, DatasetError):
            raise
        raise DatasetError(f"Cannot verify causal development features: {type(exc).__name__}.") from exc
    return table, config, {"development": context, "feature_path": FEATURE_ARTIFACT,
                           "feature_sha256": fingerprint["sha256"], "feature_size_bytes": fingerprint["size_bytes"],
                           "feature_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest()}


def schema_entries(schema: pa.Schema) -> list[dict]:
    return [{"name": field.name, "type": str(field.type), "nullable": field.nullable} for field in schema]


def run_backtest(prepared: Path = DEFAULT_PREPARED, feature_dir: Path = DEFAULT_FEATURES,
                 output: Path = DEFAULT_OUTPUT, origins: tuple[int, ...] = DEFAULT_ORIGINS,
                 horizon: int = DEFAULT_HORIZON) -> dict:
    prepared, feature_dir, output = prepared.resolve(), feature_dir.resolve(), output.resolve()
    raw = Path(__file__).resolve().parents[2] / "data/raw"
    if any(output.is_relative_to(root) or root.is_relative_to(output) for root in (prepared, feature_dir, raw.resolve())):
        raise DatasetError("Backtest output must be separate from source directories.")
    if output.exists():
        names = {"manifest.json", FOLDS_ARTIFACT}
        if (not output.is_dir() or {path.name for path in output.iterdir()} != names
                or any((output / name).is_symlink() or not (output / name).is_file() for name in names)):
            raise DatasetError("Existing backtest output contains unexpected files. Choose a new directory.")
    table, config, context = load_verified_features(prepared, feature_dir)
    folds = generate_folds(table, origins, horizon)
    definitions = []
    for fold in folds:
        inputs = prepare_forecast_inputs(table, fold, config)
        evaluation_targets = prepare_validation_targets(table, fold)
        if not inputs.prediction_inputs.select(FORECAST_KEYS).equals(evaluation_targets.select(FORECAST_KEYS)):
            raise DatasetError("Prediction and separate evaluation target keys disagree.")
        definitions.append(fold.manifest_entry() | {"preprocessing": inputs.preprocessing.manifest_entry()})
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".m5-backtest-", dir=output.parent) as temporary:
        staged = Path(temporary) / "backtest"
        staged.mkdir()
        artifact = staged / FOLDS_ARTIFACT
        artifact.write_text(json.dumps({"schema_version": BACKTEST_VERSION, "row_range_convention": "zero-based, start inclusive, stop exclusive; feature artifact order",
                                        "folds": definitions}, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        expected_sources = ((prepared / DEVELOPMENT_PATH, context["development"]["development_sha256"]),
                            (prepared / "manifest.json", context["development"]["preprocessing_manifest_sha256"]),
                            (feature_dir / FEATURE_ARTIFACT, context["feature_sha256"]),
                            (feature_dir / "manifest.json", context["feature_manifest_sha256"]))
        if any(file_metadata(path)["sha256"] != checksum for path, checksum in expected_sources):
            raise DatasetError("Verified development or feature sources changed during backtest generation.")
        manifest = {
            "schema_version": BACKTEST_VERSION, "processing_version": "m5-fixed-origin-backtest-v1", "scope": "development only",
            "input": context, "versions": {"python": python_version(), "pyarrow": pa.__version__},
            "configuration": {"method": "expanding_window", "origin_days": list(origins), "forecast_horizon_days": horizon,
                              "feature_lags": list(config.lags), "feature_windows": list(config.windows), "feature_schema_version": FEATURE_VERSION},
            "feature_schema_and_availability": availability_contract(config),
            "model_input_contract": {
                "history_inputs": schema_entries(history_schema(config)), "history_targets": schema_entries(TARGET_SCHEMA),
                "prediction_inputs": schema_entries(PREDICTION_SCHEMA), "evaluation_targets_separate": schema_entries(EVALUATION_SCHEMA),
                "optional_known_ahead_covariates": [],
                "known_ahead_provenance_requirements": {"series_and_target_date": "explicit dated key", "source": "immutable source/version",
                    "available_as_of": "verified publication or issue date at or before forecast origin", "values": "separate origin-dated schedule; never realized validation data"},
                "historical_features": "history through origin only; future direct or recursive feature construction is deferred",
                "future_calendar": "date-derived fields only; event and SNAP schedules require proven origin availability",
            },
            "evaluation": {"keys": list(FORECAST_KEYS), "target": "units_sold", "metrics": EVALUATION_METRICS,
                           "reporting": "score fixed-origin predictions after joining separate labels; report per series, horizon and pooled counts; unknown labels excluded with coverage reported"},
            "fold_summary": [{"fold_id": fold.fold_id, "forecast_origin": fold.origin.isoformat(), "validation_start": fold.validation_start.isoformat(),
                              "validation_end": fold.validation_end.isoformat(), "training_rows": fold.train_count,
                              "validation_rows": fold.validation_count, "series_count": len(fold.series_rows)} for fold in folds],
            "artifacts": {"folds": {"path": FOLDS_ARTIFACT, **file_metadata(artifact), "fold_count": len(folds)}},
        }
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        publish_result(staged, output, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-dir", type=Path, default=DEFAULT_PREPARED)
    parser.add_argument("--feature-dir", type=Path, default=DEFAULT_FEATURES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        manifest = run_backtest(args.prepared_dir, args.feature_dir, args.output_dir)
    except (DatasetError, OSError, pa.ArrowException) as exc:
        parser.exit(2, f"M5 backtest generation rejected: {exc}\n")
    for fold in manifest["fold_summary"]:
        print(f"{fold['fold_id']}: origin {fold['forecast_origin']}, {fold['training_rows']:,} training rows, {fold['validation_rows']:,} validation targets")
    print(f"Manifest: {args.output_dir / 'manifest.json'}")


if __name__ == "__main__":
    main()
