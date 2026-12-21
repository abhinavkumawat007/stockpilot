"""Fixed-protocol, bounded direct LightGBM search space and selection."""

import hashlib
import json
import math
import random
from dataclasses import asdict, dataclass
from numbers import Real

import pandas as pd

from ml.m5.dataset import DatasetError
from ml.m5.direct import DirectConfig


SEARCH_SEED = 42
DEFAULT_BUDGET = 18
SPACE = {
    "learning_rate": (.025, .04, .05, .075),
    "num_leaves": (15, 23, 31, 47),
    "max_depth": (4, 6, 8),
    "min_data_in_leaf": (100, 250, 500),
    "boosting_rounds": (80, 120, 160),
    "feature_fraction": (.8, .9, 1.0),
    "lambda_l1": (0.0, .1, 1.0),
    "lambda_l2": (.5, 1.0, 3.0, 10.0),
}


@dataclass(frozen=True)
class Candidate(DirectConfig):
    learning_rate: float = .05
    num_leaves: int = 31
    max_depth: int = 6
    min_data_in_leaf: int = 100
    feature_fraction: float = 1.0
    lambda_l1: float = 0.0
    lambda_l2: float = 1.0

    def __post_init__(self):
        super().__post_init__()
        if self.origin_stride != 8 or self.seed != 42:
            raise DatasetError("Search training stride and model seed must match the frozen protocol.")
        for name, allowed in SPACE.items():
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value)
                    or not min(allowed) <= value <= max(allowed)):
                raise DatasetError(f"Invalid search parameter: {name}.")
            if type(allowed[0]) is int and type(value) is not int:
                raise DatasetError(f"Search parameter must be an integer: {name}.")
        if self.num_leaves > 2**self.max_depth:
            raise DatasetError("num_leaves must not exceed 2**max_depth.")

    def parameters(self) -> dict:
        params = super().parameters()
        params.update({name: getattr(self, name) for name in SPACE if name != "boosting_rounds"})
        return params

    @property
    def trial_id(self) -> str:
        content = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"), allow_nan=False)
        return "trial-" + hashlib.sha256(content.encode()).hexdigest()[:16]


def generate_candidates(count: int = DEFAULT_BUDGET, seed: int = SEARCH_SEED, threads: int = 2) -> list[Candidate]:
    if type(count) is not int or not 1 <= count <= 256:
        raise DatasetError("Trial count must be an integer from 1 to 256.")
    if type(seed) is not int or not 0 <= seed < 2**31:
        raise DatasetError("Search seed must be a nonnegative signed 32-bit integer.")
    rng = random.Random(seed)
    control = Candidate(num_threads=threads)
    candidates = [control]
    seen = {control.trial_id}
    while len(candidates) < count:
        values = {name: rng.choice(choices) for name, choices in SPACE.items()}
        if values["num_leaves"] > 2**values["max_depth"]:
            continue
        candidate = Candidate(num_threads=threads, **values)
        if candidate.trial_id not in seen:
            candidates.append(candidate)
            seen.add(candidate.trial_id)
    return candidates


def select_candidate(rows: pd.DataFrame) -> pd.Series:
    """Predeclared sole objective, with exact ties broken by stable trial ID."""
    successful = rows[rows.status.eq("complete")]
    if successful.empty or "mae" not in successful or not successful.mae.map(math.isfinite).all():
        raise DatasetError("No valid complete search result is available.")
    return successful.sort_values(["mae", "trial_id"], kind="stable").iloc[0]
