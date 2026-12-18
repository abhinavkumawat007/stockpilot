"""Shared prediction-key and pooled observed-sales scoring contract."""

from collections.abc import Mapping, Sequence
from datetime import timedelta

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc

from ml.m5.backtest import EVALUATION_SCHEMA, FORECAST_KEYS, FoldDefinition, require_schema
from ml.m5.baselines import observed_history
from ml.m5.dataset import DatasetError


PREDICTION_SCHEMA = pa.schema([
    pa.field("cohort", pa.string(), nullable=False), pa.field("model", pa.string(), nullable=False),
    pa.field("model_version", pa.string(), nullable=False), pa.field("fold_id", pa.string(), nullable=False),
    *[EVALUATION_SCHEMA.field(name) for name in FORECAST_KEYS],
    pa.field("prediction", pa.float64(), nullable=False),
])
SCORED_SCHEMA = PREDICTION_SCHEMA.append(EVALUATION_SCHEMA.field("units_sold"))
MODEL_COLUMNS = ("cohort", "model", "model_version")


def validate_predictions(values: Sequence, expected_count: int) -> np.ndarray:
    try:
        array = np.asarray(values)
        if array.dtype.kind not in "iuf":
            raise DatasetError("Predictions must be numeric quantities.")
        array = array.astype(np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise DatasetError("Predictions must be finite nonnegative numeric quantities.") from exc
    if array.shape != (expected_count,) or not np.isfinite(array).all() or np.any(array < 0):
        raise DatasetError("Predictions must contain the exact expected number of finite nonnegative quantities.")
    return array


def score_fold_predictions(predictions: pa.Table, labels: pa.Table, fold: FoldDefinition,
                           cohort: str, models: Mapping[str, str]) -> pa.Table:
    """Attach separate scoring labels only after all models cover the exact forecast keys."""
    require_schema(predictions, PREDICTION_SCHEMA, "Unscored prediction")
    require_schema(labels, EVALUATION_SCHEMA, "Evaluation label")
    expected_keys = {
        "series_id": [r.series_id for r in fold.series_rows for _ in range(fold.horizon)],
        "forecast_origin": [fold.origin] * fold.validation_count,
        "date": [fold.origin + timedelta(days=step)
                 for _ in fold.series_rows for step in range(1, fold.horizon + 1)],
        "horizon_step": list(range(1, fold.horizon + 1)) * len(fold.series_rows),
    }
    if any(labels[name].to_pylist() != values for name, values in expected_keys.items()):
        raise DatasetError("Scoring labels do not match the fixed-origin series/date/horizon keys.")
    if (predictions.num_rows != len(models) * fold.validation_count
            or set(predictions["model"].to_pylist()) != set(models)
            or set(predictions["cohort"].to_pylist()) != {cohort}
            or set(predictions["fold_id"].to_pylist()) != {fold.fold_id}):
        raise DatasetError("Incomplete or mismatched forecast model, cohort or fold coverage.")
    validate_predictions(predictions["prediction"].to_numpy(), predictions.num_rows)
    observed_history(labels["units_sold"].to_numpy())
    parts = []
    for name, version in models.items():
        part = predictions.filter(pc.equal(predictions["model"], name))
        if (part["model_version"].to_pylist() != [version] * fold.validation_count
                or not part.select(FORECAST_KEYS).equals(labels.select(FORECAST_KEYS))):
            raise DatasetError("Prediction keys or model version differ from the scoring labels.")
        parts.append(part.append_column(SCORED_SCHEMA.field("units_sold"), labels["units_sold"]))
    return pa.concat_tables(parts)


def error_metrics(predictions: Sequence, actuals: Sequence) -> dict:
    """Pool absolute, squared and signed errors over observed labels; no rounding."""
    actual = observed_history(actuals)
    predicted = validate_predictions(predictions, len(actual))
    observed = ~np.isnan(actual)
    scored = int(observed.sum())
    total = sum(map(int, actual[observed]))
    error = predicted[observed] - actual[observed]
    absolute = float(np.abs(error).sum())
    squared = float(np.square(error).sum())
    signed = float(error.sum())
    if not np.isfinite([absolute, squared, signed]).all():
        raise DatasetError("Forecast errors exceed the supported finite numeric range.")
    return {
        "observations": len(actual), "scored_rows": scored, "missing_actuals": len(actual) - scored,
        "actual_units_total": total, "absolute_error_sum": absolute, "squared_error_sum": squared,
        "signed_error_sum": signed, "mae": absolute / scored if scored else None,
        "rmse": float(np.sqrt(squared / scored)) if scored else None,
        "wape": absolute / total if total else None, "bias": signed / scored if scored else None,
    }


def metric_tables(scored: pa.Table) -> dict[str, pd.DataFrame]:
    """Compute each aggregation directly from the underlying forecast/label pairs."""
    require_schema(scored, SCORED_SCHEMA, "Scored prediction")
    frame = scored.to_pandas()
    if frame.duplicated([*MODEL_COLUMNS, "fold_id", *FORECAST_KEYS]).any():
        raise DatasetError("Duplicate scored model forecast keys.")
    tables = {}
    for name, keys in (
        ("aggregate_metrics", MODEL_COLUMNS),
        ("fold_metrics", (*MODEL_COLUMNS, "fold_id")),
        ("horizon_metrics", (*MODEL_COLUMNS, "horizon_step")),
        ("series_metrics", (*MODEL_COLUMNS, "series_id")),
    ):
        rows = []
        for key, group in frame.groupby(list(keys), sort=True, dropna=False):
            rows.append(dict(zip(keys, key, strict=True)) | error_metrics(group["prediction"], group["units_sold"]))
        tables[name] = pd.DataFrame(rows)
    return tables
