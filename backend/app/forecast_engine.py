"""Pure Python engine boundary shared by the API and the isolated research process."""

from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite
from typing import Protocol


@dataclass(frozen=True)
class Model:
    identifier: str
    version: str
    horizon: int = 28


MA28 = Model("moving_average_28", "1")
CHALLENGER = Model("lightgbm_direct_final", "m5-trial13-development-v1")


class EngineFailure(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Projection:
    model: Model
    origin: date
    units: tuple[float, ...]

    def __post_init__(self):
        if (len(self.units) != self.model.horizon
                or any(type(value) is not float or not isfinite(value) or value < 0 for value in self.units)):
            raise EngineFailure("invalid_predictions")

    def targets(self):
        for step, value in enumerate(self.units, 1):
            yield self.origin + timedelta(days=step), step, value


class ForecastEngine[Input](Protocol):
    model: Model

    def predict(self, data: Input) -> Projection: ...


@dataclass(frozen=True)
class SalesWindow:
    origin: date
    quantities: tuple[int, ...]

    def __post_init__(self):
        if len(self.quantities) != 28 or any(type(n) is not int or n < 0 for n in self.quantities):
            raise EngineFailure("invalid_sales_window")

    @property
    def total(self) -> int:
        return sum(self.quantities)


class MovingAverage:
    model = MA28

    def predict(self, data: SalesWindow) -> Projection:
        mean = data.total / len(data.quantities)
        return Projection(self.model, data.origin, (mean,) * self.model.horizon)
