"""One-day supervised learning and origin-isolated recursive forecasts."""

from datetime import timedelta

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa

from ml.m5.backtest import DEFAULT_HORIZON, FoldDefinition
from ml.m5.dataset import DatasetError
from ml.m5.direct import (
    CATEGORICAL_COLUMNS, CATEGORICAL_INDICES, DATE_COLUMNS, MIN_ORIGIN_DAYS, PRICE_COLUMNS,
    SALES_COLUMNS as DIRECT_SALES_COLUMNS, CategoryEncoder, DirectConfig, OriginContext,
    TrainingExamples, build_origin_context as historical_context, calendar_values,
)
from ml.m5.evaluation import validate_predictions
from ml.m5.features import FeatureConfig, contracts, historical_sales_columns


SALES_COLUMNS = (*DIRECT_SALES_COLUMNS, *(f"rolling_{stat}_{window}"
                 for window in FeatureConfig().windows for stat in ("min", "max")))
FEATURE_NAMES = (*CATEGORICAL_COLUMNS, *(f"history_{name}" for name in SALES_COLUMNS),
                 *(f"origin_{name}" for name in PRICE_COLUMNS), *DATE_COLUMNS)
CATEGORY_END = len(CATEGORICAL_COLUMNS)
SALES_END = CATEGORY_END + len(SALES_COLUMNS)
PRICE_END = SALES_END + len(PRICE_COLUMNS)


def build_origin_context(history: pa.Table, fold: FoldDefinition) -> OriginContext:
    return historical_context(history, fold, sales_columns=SALES_COLUMNS)


def build_training_examples(context: OriginContext, config: DirectConfig = DirectConfig()) -> TrainingExamples:
    """Fit one next-day label per sampled origin, strictly within the fold."""
    origins = np.arange(MIN_ORIGIN_DAYS - 1, context.fold.origin_day - 1, config.origin_stride, dtype=np.int32)
    eligible = [origins[np.isfinite(series.quantities[origins + 1])] for series in context.series]
    encoder = CategoryEncoder.fit([series.identity for series, chosen in zip(context.series, eligible, strict=True) if len(chosen)])
    count = sum(map(len, eligible))
    matrix = np.empty((count, len(FEATURE_NAMES)), dtype=np.float32)
    labels = np.empty(count, dtype=np.int64)
    days = np.empty(count, dtype=np.int32)
    indices = np.empty(count, dtype=np.int32)
    calendar = calendar_values(context.dates)
    position = 0
    for index, (series, chosen) in enumerate(zip(context.series, eligible, strict=True)):
        end = position + len(chosen)
        rows = matrix[position:end]
        rows[:, :CATEGORY_END] = encoder.encode(series.identity)
        rows[:, CATEGORY_END:PRICE_END] = series.anchors[chosen]
        rows[:, PRICE_END:] = calendar[chosen + 1]
        labels[position:end] = series.quantities[chosen + 1].astype(np.int64)
        days[position:end] = chosen + 1
        indices[position:end] = index
        position = end
    return TrainingExamples(matrix, labels, days, indices, encoder, len(origins) * len(context.series) - count)


def fit_model(examples: TrainingExamples, config: DirectConfig, *, feature_names: tuple[str, ...] = FEATURE_NAMES) -> lgb.Booster:
    dataset = lgb.Dataset(examples.matrix, label=examples.labels, feature_name=list(feature_names),
                          categorical_feature=list(CATEGORICAL_INDICES))
    return lgb.train(config.parameters(), dataset, num_boost_round=config.boosting_rounds)


def predict_step(booster: lgb.Booster, matrix: np.ndarray, config: DirectConfig, *,
                 feature_names: tuple[str, ...] = FEATURE_NAMES) -> tuple[np.ndarray, int]:
    if matrix.ndim != 2 or matrix.shape[1] != len(feature_names) or booster.feature_name() != list(feature_names):
        raise DatasetError("Prediction features differ from the fitted recursive-model contract.")
    raw = np.asarray(booster.predict(matrix, num_threads=config.num_threads), dtype=np.float64)
    if raw.shape != (len(matrix),) or not np.isfinite(raw).all():
        raise DatasetError("LightGBM produced non-finite or mismatched predictions.")
    return validate_predictions(np.maximum(raw, 0.0), len(matrix)), int(np.count_nonzero(raw < 0))


def latest_sales_features(quantities: np.ndarray, dates: pd.DatetimeIndex) -> np.ndarray:
    """Use the Phase 6 formulas on both observed and fractional feedback history."""
    units = pd.Series(pd.array(quantities, dtype="Float64"), index=dates)
    sales = historical_sales_columns(units, FeatureConfig(), through_current=True)
    return sales[list(SALES_COLUMNS)].iloc[-1].to_numpy(dtype=np.float32, na_value=np.nan)


def forecast_recursive(context: OriginContext, encoder: CategoryEncoder, booster: lgb.Booster,
                       config: DirectConfig = DirectConfig(), *,
                       feature_names: tuple[str, ...] = FEATURE_NAMES) -> tuple[np.ndarray, int]:
    """Forecast all series in parallel at each step, with private per-series buffers."""
    fold = context.fold
    size = fold.origin_day
    dates = pd.date_range(fold.first_date, fold.origin + timedelta(days=DEFAULT_HORIZON))
    calendar = calendar_values(dates[size:])
    count = len(context.series)
    buffers = np.empty((count, size + DEFAULT_HORIZON), dtype=np.float64)
    matrix = np.empty((count, len(FEATURE_NAMES)), dtype=np.float32)
    for index, series in enumerate(context.series):
        buffers[index, :size] = series.quantities
        matrix[index, :CATEGORY_END] = encoder.encode(series.identity)
        # Prices are a frozen snapshot from the original observed cutoff.
        matrix[index, CATEGORY_END:PRICE_END] = series.anchors[-1]
    projection = slice(None) if feature_names == FEATURE_NAMES else [FEATURE_NAMES.index(name) for name in feature_names]
    clipped = 0
    for step in range(DEFAULT_HORIZON):
        if step:
            end = size + step
            for index in range(count):
                matrix[index, CATEGORY_END:SALES_END] = latest_sales_features(buffers[index, :end], dates[:end])
        matrix[:, PRICE_END:] = calendar[step]
        if np.isinf(matrix).any():
            raise DatasetError("Recursive features exceed their finite numeric representation.")
        values, negative = predict_step(booster, matrix[:, projection], config, feature_names=feature_names)
        buffers[:, size + step] = values
        clipped += negative
    return validate_predictions(buffers[:, size:].ravel(), fold.validation_count), clipped


def feature_contract() -> list[dict]:
    existing = {column.field.name: column.manifest_entry() for column in contracts(FeatureConfig())}
    entries = [
        {"name": name, "type": "float32 native categorical code", "availability": "static identity fitted in training only",
         "missing": "unseen category encoded -1 (native missing)"} for name in CATEGORICAL_COLUMNS
    ]
    entries.extend({
        "name": f"history_{name}", "type": "float32",
        "availability": "observed through original forecast origin; earlier predictions thereafter; t is the next target date",
        "definition": ("Calendar days between the last history date and the most recent positive value, including feedback."
                       if name == "days_since_last_positive" else existing[name]["definition"]),
        "missing": existing[name]["missing_rule"],
    } for name in SALES_COLUMNS)
    entries.extend({
        "name": f"origin_{name}", "type": "float32",
        "availability": "price feature from observed origin row, frozen during rollout",
        "definition": existing[name]["definition"], "missing": existing[name]["missing_rule"],
    } for name in PRICE_COLUMNS)
    entries.extend({"name": name, "type": "float32 integer", "availability": "deterministic calendar of next target date"}
                   for name in DATE_COLUMNS)
    return entries
