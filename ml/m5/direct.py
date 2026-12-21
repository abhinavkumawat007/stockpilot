"""Origin-anchored direct 28-day supervised examples for global forecasting."""

from dataclasses import dataclass
from datetime import timedelta

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5.backtest import DEFAULT_HORIZON, FoldDefinition, check_keys, require_schema
from ml.m5.baselines import observed_history
from ml.m5.dataset import DatasetError
from ml.m5.features import FeatureConfig, feature_schema, historical_sales_columns


CATEGORICAL_COLUMNS = ("series_id", "item_id", "store_id", "category_id", "department_id")
PRICE_COLUMNS = ("price_lag_1", "price_lag_1_missing", "price_relative_change_1d")
HISTORY_COLUMNS = ("series_id", "date", "units_sold", *CATEGORICAL_COLUMNS[1:], *PRICE_COLUMNS)
HISTORY_SCHEMA = pa.schema([feature_schema().field(name) for name in HISTORY_COLUMNS])
SALES_COLUMNS = (
    "lag_1", "lag_7", "lag_14", "lag_28", "rolling_mean_7", "rolling_mean_14", "rolling_mean_28",
    "rolling_std_7", "rolling_std_28", "rolling_zero_ratio_7", "rolling_zero_ratio_28",
    "historical_observed_days", "historical_zero_ratio", "days_since_last_positive", "historical_nonzero_mean",
)
ANCHOR_COLUMNS = tuple(f"origin_{name}" for name in (*SALES_COLUMNS, *PRICE_COLUMNS))
DATE_COLUMNS = ("target_day_of_week", "target_day_of_month", "target_month", "target_week_of_year", "target_is_weekend")
FEATURE_NAMES = (*CATEGORICAL_COLUMNS, *ANCHOR_COLUMNS, "horizon_step", *DATE_COLUMNS)
CATEGORICAL_INDICES = tuple(range(len(CATEGORICAL_COLUMNS)))
MIN_ORIGIN_DAYS = 28


@dataclass(frozen=True)
class DirectConfig:
    origin_stride: int = 8
    boosting_rounds: int = 120
    seed: int = 42
    num_threads: int = 2

    def __post_init__(self):
        if any(type(v) is not int or v < 1 for v in (self.origin_stride, self.boosting_rounds, self.num_threads)):
            raise DatasetError("Origin stride, boosting rounds and thread count must be positive integers.")
        if type(self.seed) is not int or not 0 <= self.seed < 2**31:
            raise DatasetError("Training seed must be a nonnegative signed 32-bit integer.")

    def parameters(self) -> dict:
        return {"objective": "regression", "boosting_type": "gbdt", "learning_rate": 0.05,
                "num_leaves": 31, "max_depth": 6, "min_data_in_leaf": 100, "lambda_l2": 1.0,
                "max_bin": 63, "seed": self.seed, "deterministic": True, "force_col_wise": True,
                "num_threads": self.num_threads, "verbosity": -1}


@dataclass(frozen=True)
class SeriesContext:
    identity: tuple[str, ...]
    quantities: np.ndarray
    anchors: np.ndarray


@dataclass(frozen=True)
class OriginContext:
    fold: FoldDefinition
    series: tuple[SeriesContext, ...]
    dates: pd.DatetimeIndex


def read_origin_context(path, fold: FoldDefinition) -> pa.Table:
    """Decode only historical values through the fold origin; never target-date features."""
    return pq.read_table(path, columns=list(HISTORY_COLUMNS), filters=[("date", "<=", fold.origin)])


def origin_anchors(group: pa.Table, dates: pd.DatetimeIndex, *, sales_columns: tuple[str, ...] = SALES_COLUMNS) -> tuple[np.ndarray, np.ndarray]:
    """Build historical windows ending on each origin, using Phase 6 causal formulas."""
    quantities = observed_history(group["units_sold"].to_numpy())
    units = pd.Series(pd.array(quantities, dtype="Int64"), index=dates)
    sales = historical_sales_columns(units, FeatureConfig(), through_current=True)
    price = np.asarray([float(value) if value is not None else np.nan for value in group["price_lag_1"].to_pylist()])
    missing = group["price_lag_1_missing"].to_numpy(zero_copy_only=False)
    relative = group["price_relative_change_1d"].to_numpy(zero_copy_only=False)
    if (not np.array_equal(np.isnan(price), missing) or np.isinf(price).any()
            or np.any(price[~np.isnan(price)] < 0) or np.isinf(relative).any()):
        raise DatasetError("Invalid historical price or inconsistent missing-price indicator.")
    anchors = np.column_stack((sales[list(sales_columns)].to_numpy(dtype=np.float32, na_value=np.nan),
                               price, missing, relative)).astype(np.float32)
    if np.isinf(anchors).any():
        raise DatasetError("Origin features exceed their finite numeric representation.")
    return quantities, anchors


def build_origin_context(history: pa.Table, fold: FoldDefinition, *, sales_columns: tuple[str, ...] = SALES_COLUMNS) -> OriginContext:
    require_schema(history, HISTORY_SCHEMA, "Direct-model origin history")
    check_keys(history, fold)
    if fold.horizon != DEFAULT_HORIZON:
        raise DatasetError("Direct-model horizon must be exactly 28 calendar days.")
    dates = pd.date_range(fold.first_date, fold.origin)
    contexts = []
    for i, rows in enumerate(fold.series_rows):
        group = history.slice(i * fold.origin_day, fold.origin_day)
        identity = tuple(group[name][0].as_py() for name in CATEGORICAL_COLUMNS)
        if any(value is None or group[name].to_pylist() != [value] * fold.origin_day
               for name, value in zip(CATEGORICAL_COLUMNS, identity, strict=True)):
            raise DatasetError("Static category identity differs within the origin history.")
        quantities, anchors = origin_anchors(group, dates, sales_columns=sales_columns)
        contexts.append(SeriesContext(identity, quantities, anchors))
    return OriginContext(fold, tuple(contexts), dates)


@dataclass(frozen=True)
class CategoryEncoder:
    """Stable native LightGBM integer categories, fitted from eligible training series only."""
    categories: tuple[tuple[str, ...], ...]

    @classmethod
    def fit(cls, identities: list[tuple[str, ...]]) -> "CategoryEncoder":
        if not identities:
            raise DatasetError("No eligible training identities.")
        return cls(tuple(tuple(sorted(set(values))) for values in zip(*identities, strict=True)))

    def encode(self, identity: tuple[str, ...]) -> list[int]:
        # LightGBM interprets negative categorical codes as missing; an unseen
        # identity cannot add a category after fitting.
        return [values.index(value) if value in values else -1
                for values, value in zip(self.categories, identity, strict=True)]

    def manifest_entry(self) -> dict:
        return {name: list(values) for name, values in zip(CATEGORICAL_COLUMNS, self.categories, strict=True)}


@dataclass(frozen=True)
class TrainingExamples:
    matrix: np.ndarray
    labels: np.ndarray
    origin_days: np.ndarray  # One 1-based day per supervised origin (28-row block for direct).
    series_indices: np.ndarray
    encoder: CategoryEncoder
    skipped_label_windows: int

    @property
    def block_count(self) -> int:
        return len(self.origin_days)


def calendar_values(dates: pd.DatetimeIndex) -> np.ndarray:
    return np.column_stack((dates.dayofweek + 1, dates.day, dates.month, dates.isocalendar().week.to_numpy(),
                            dates.dayofweek >= 5)).astype(np.float32)


def fill_matrix(matrix: np.ndarray, series: SeriesContext, origins: np.ndarray, target_calendar: np.ndarray,
                encoder: CategoryEncoder) -> None:
    """Expand anchor rows across horizons; only deterministic target dates vary."""
    category_end = len(CATEGORICAL_COLUMNS)
    anchor_end = category_end + len(ANCHOR_COLUMNS)
    matrix[:, :category_end] = encoder.encode(series.identity)
    matrix[:, category_end:anchor_end] = np.repeat(series.anchors[origins], DEFAULT_HORIZON, axis=0)
    matrix[:, anchor_end] = np.tile(np.arange(1, DEFAULT_HORIZON + 1), len(origins))
    matrix[:, anchor_end + 1:] = target_calendar.reshape(-1, len(DATE_COLUMNS))


def build_training_examples(context: OriginContext, config: DirectConfig = DirectConfig()) -> TrainingExamples:
    """Sample deterministic complete-horizon blocks, with every target at or before cutoff."""
    n = context.fold.origin_day
    origins = np.arange(MIN_ORIGIN_DAYS - 1, n - DEFAULT_HORIZON, config.origin_stride, dtype=np.int32)
    offsets = np.arange(1, DEFAULT_HORIZON + 1, dtype=np.int32)
    target_indices = origins[:, None] + offsets
    eligible = [origins[np.isfinite(series.quantities[target_indices]).all(axis=1)] for series in context.series]
    encoder = CategoryEncoder.fit([series.identity for series, chosen in zip(context.series, eligible, strict=True) if len(chosen)])
    blocks = sum(map(len, eligible))
    matrix = np.empty((blocks * DEFAULT_HORIZON, len(FEATURE_NAMES)), dtype=np.float32)
    labels = np.empty(len(matrix), dtype=np.int64)
    days = np.empty(blocks, dtype=np.int32)
    indices = np.empty(blocks, dtype=np.int32)
    date_values = calendar_values(context.dates)
    position = 0
    for i, (series, chosen) in enumerate(zip(context.series, eligible, strict=True)):
        end = position + len(chosen)
        start_row, end_row = position * DEFAULT_HORIZON, end * DEFAULT_HORIZON
        targets = chosen[:, None] + offsets
        fill_matrix(matrix[start_row:end_row], series, chosen, date_values[targets], encoder)
        labels[start_row:end_row] = series.quantities[targets].ravel().astype(np.int64)
        days[position:end] = chosen + 1
        indices[position:end] = i
        position = end
    return TrainingExamples(matrix, labels, days, indices, encoder, len(origins) * len(context.series) - blocks)


def build_prediction_matrix(context: OriginContext, encoder: CategoryEncoder) -> np.ndarray:
    """A fixed-origin 28-row block for each series, with no target-day history joins."""
    fold = context.fold
    matrix = np.empty((fold.validation_count, len(FEATURE_NAMES)), dtype=np.float32)
    target_dates = pd.DatetimeIndex([fold.origin + timedelta(days=h) for h in range(1, DEFAULT_HORIZON + 1)])
    calendar = calendar_values(target_dates)
    for i, series in enumerate(context.series):
        fill_matrix(matrix[i * DEFAULT_HORIZON:(i + 1) * DEFAULT_HORIZON], series,
                    np.array([fold.origin_day - 1]), calendar, encoder)
    return matrix


def feature_contract() -> list[dict]:
    from ml.m5.features import contracts
    existing = {column.field.name: column.manifest_entry() for column in contracts(FeatureConfig())}
    entries = [{"name": name, "type": "float32 native categorical code", "availability": "static identity fitted in training only",
                "missing": "unseen category encoded -1 (native missing)"} for name in CATEGORICAL_COLUMNS]
    for name in SALES_COLUMNS:
        definition = existing[name]["definition"]
        if name.startswith("lag_"):
            definition = f"Quantity on origin minus {int(name.split('_')[-1]) - 1} calendar days."
        elif name.startswith("rolling_"):
            definition = f"{name.replace('_', ' ')} over the complete calendar window ending on the origin."
        elif name == "days_since_last_positive":
            definition = "Calendar days between origin and most recent recorded positive sale through origin."
        else:
            definition = definition.replace("strictly before t", "through the origin").replace(" before t", " through the origin")
        entries.append({"name": f"origin_{name}", "type": "float32", "availability": "observed through origin",
                        "definition": definition, "missing": existing[name]["missing_rule"]})
    for name in PRICE_COLUMNS:
        entries.append({"name": f"origin_{name}", "type": "float32", "availability": "historical price as of origin row (dates strictly before origin)",
                        "definition": existing[name]["definition"], "missing": existing[name]["missing_rule"]})
    entries.append({"name": "horizon_step", "type": "float32 integer", "availability": "known at origin", "definition": "1 through 28 calendar days"})
    entries.extend({"name": name, "type": "float32 integer", "availability": "deterministic calendar of origin plus horizon"} for name in DATE_COLUMNS)
    return entries
