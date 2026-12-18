"""Transparent fixed-origin forecasts of observed daily unit sales."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from numbers import Real

import numpy as np
import pandas as pd

from ml.m5.backtest import DEFAULT_HORIZON
from ml.m5.dataset import DatasetError
from ml.m5.inspect import MAX_EXACT_INTEGER


def observed_history(values: Sequence) -> np.ndarray:
    """Keep missing days explicit and validate every recorded whole-unit quantity."""
    try:
        history = np.asarray(values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise DatasetError("Invalid daily sales history.") from exc
    if history.ndim != 1:
        raise DatasetError("Sales history must be a one-dimensional sequence of daily observations.")
    # Arrow and NumPy provide numeric arrays in normal use. Object sequences
    # additionally support explicit None or pandas NA without coercing strings.
    if isinstance(values, np.ndarray) and history.dtype.kind in "iuf":
        result = history.astype(np.float64)
    else:
        result = np.empty(len(history), dtype=np.float64)
        for index, value in enumerate(values):
            if value is None or value is pd.NA:
                result[index] = np.nan
            elif isinstance(value, Real) and not isinstance(value, (bool, np.bool_)):
                result[index] = float(value)
            else:
                raise DatasetError("Sales history contains a nonnumeric or noninteger observation.")
    known = result[~np.isnan(result)]
    if (not np.isfinite(known).all() or np.any(known < 0) or np.any(known > MAX_EXACT_INTEGER)
            or np.any(known != np.floor(known))):
        raise DatasetError("Sales history must contain finite nonnegative whole-unit observations or missing values.")
    return result


def complete_window(history: np.ndarray, window: int) -> np.ndarray:
    if len(history) < window or np.isnan(history[-window:]).any():
        raise DatasetError(f"Baseline requires {window} consecutive recorded daily sales observations through the origin.")
    return history[-window:]


def naive(values: Sequence) -> np.ndarray:
    """Repeat the last recorded quantity, including a true zero."""
    history = observed_history(values)
    known = history[~np.isnan(history)]
    if not len(known):
        raise DatasetError("Naive baseline requires at least one recorded sales observation.")
    return np.full(DEFAULT_HORIZON, known[-1], dtype=np.float64)


def seasonal_naive_7(values: Sequence) -> np.ndarray:
    """Repeat the last complete seven calendar days in their original order."""
    window = complete_window(observed_history(values), 7)
    return np.tile(window, DEFAULT_HORIZON // 7)


def moving_average_7(values: Sequence) -> np.ndarray:
    """Hold the mean of the seven dates ending at the origin fixed."""
    return np.full(DEFAULT_HORIZON, complete_window(observed_history(values), 7).mean(), dtype=np.float64)


def moving_average_28(values: Sequence) -> np.ndarray:
    """Hold the mean of the 28 dates ending at the origin fixed."""
    return np.full(DEFAULT_HORIZON, complete_window(observed_history(values), 28).mean(), dtype=np.float64)


@dataclass(frozen=True)
class Baseline:
    name: str
    label: str
    version: str
    definition: str
    missing_policy: str
    forecast: Callable[[Sequence], np.ndarray]


BASELINES = (
    Baseline("naive", "Naïve", "1", "Repeat the latest recorded quantity for steps 1–28.",
             "Requires one recorded observation; skip trailing missing dates only to locate the last known quantity.", naive),
    Baseline("seasonal_naive_7", "Seasonal naïve (7)", "1", "Repeat the last seven calendar-day quantities four times, preserving weekday alignment.",
             "Requires all seven consecutive dates to have recorded sales.", seasonal_naive_7),
    Baseline("moving_average_7", "Moving average (7)", "1", "Repeat the arithmetic mean of the seven dates ending at the origin.",
             "Requires seven consecutive recorded dates; no missing-value filling.", moving_average_7),
    Baseline("moving_average_28", "Moving average (28)", "1", "Repeat the arithmetic mean of the 28 dates ending at the origin.",
             "Requires 28 consecutive recorded dates; no missing-value filling.", moving_average_28),
)
