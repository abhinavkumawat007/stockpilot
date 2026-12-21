"""No training. Native checks require explicit opt-in and the private development package."""

from datetime import date
import os
from pathlib import Path

import pytest

from backend.app.forecast_engine import CHALLENGER, EngineFailure, Projection
from ml.m5 import challenger, final_inference as offline


@pytest.mark.parametrize("environment,enabled", [("production", "1"), ("development", "1"), ("test", "0"), ("", "")])
def test_gate_before_any_load(monkeypatch, environment, enabled):
    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.setenv("STOCKPILOT_M5_RESEARCH", enabled)
    monkeypatch.setattr(challenger, "_read", lambda *_: pytest.fail("attempted file access"))
    with pytest.raises(EngineFailure, match="research_disabled"):
        challenger.ResearchChallenger()


@pytest.mark.parametrize("values", [(1.0,) * 27, (0.0,) * 29, (-1.0,) * 28, (float("nan"),) * 28,
                                    (float("inf"),) * 28, (True,) * 28])
def test_invalid_projection(values):
    with pytest.raises(EngineFailure, match="invalid_predictions"):
        Projection(CHALLENGER, date(2016, 4, 24), values)


def test_missing_package_and_untrusted_manifest(monkeypatch, tmp_path):
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("STOCKPILOT_M5_RESEARCH", "1")
    monkeypatch.setattr(challenger, "PACKAGE", tmp_path.resolve())
    with pytest.raises(EngineFailure, match="artifact_missing"):
        challenger.ResearchChallenger()
    (tmp_path / "manifest.json").write_text("{}")
    with pytest.raises(EngineFailure, match="manifest_checksum"):
        challenger.ResearchChallenger()


@pytest.fixture
def authorized():
    if os.getenv("ENVIRONMENT") not in {"test", "research"} or os.getenv("STOCKPILOT_M5_RESEARCH") != "1":
        pytest.skip("Private research fixture opt-in required")


def test_native_reload_and_isolation(authorized, monkeypatch):
    original = challenger._read
    accessed = set()

    def checked(path, limit):
        assert path == challenger.DEVELOPMENT or path.is_relative_to(challenger.PACKAGE)
        accessed.add(path)
        return original(path, limit)

    monkeypatch.setattr(challenger, "_read", checked)
    engine = challenger.ResearchChallenger()
    first, second = engine.series[:2]
    expected = engine.predict(first)
    assert expected.model == CHALLENGER and len(expected.units) == 28
    engine.predict(second)
    assert engine.predict(first) == expected == challenger.ResearchChallenger().predict(first)
    assert challenger.DEVELOPMENT in accessed
    with pytest.raises(EngineFailure, match="unseen_series_identity"):
        engine.predict("arbitrary-customer-id")
    monkeypatch.setenv("ENVIRONMENT", "production")
    with pytest.raises(EngineFailure, match="research_disabled"):
        engine.predict(first)


@pytest.mark.parametrize("target,reason", [("model.txt", "artifact_checksum"), ("sales.parquet", "fixture_checksum"),
                                           ("manifest.sha256", "manifest_checksum")])
def test_corrupt_bytes(authorized, monkeypatch, target, reason):
    read = challenger._read

    def corrupt(path: Path, limit: int):
        content = read(path, limit)
        return content + b"x" if path.name == target else content

    monkeypatch.setattr(challenger, "_read", corrupt)
    with pytest.raises(EngineFailure, match=reason):
        challenger.ResearchChallenger()


def test_incompatible_environment_and_order(authorized, monkeypatch):
    schema = offline.feature_contract()
    with monkeypatch.context() as patch:
        patch.setattr(offline, "feature_contract", lambda: list(reversed(schema)))
        with pytest.raises(EngineFailure, match="feature_schema_mismatch"):
            challenger.ResearchChallenger()
    monkeypatch.setattr(offline, "environment", lambda: {"lightgbm": "wrong"})
    with pytest.raises(EngineFailure, match="runtime_incompatible"):
        challenger.ResearchChallenger()


def test_reject_phase7_fallback_or_incomplete_history(authorized, monkeypatch):
    engine = challenger.ResearchChallenger()
    for status, reason in [("fallback", "native_prediction_failed"), ("insufficient_data", "requires_28_consecutive_observed_days")]:
        monkeypatch.setattr(offline, "forecast", lambda *args, **kwargs: {"status": status, "reason": reason,
                                                                       "predictions": [{"strategy": "ma28"}] * 28})
        with pytest.raises(EngineFailure, match=reason):
            engine.predict(engine.series[0])


def test_actual_missing_features_and_future_inputs(authorized, monkeypatch):
    import pyarrow as pa

    engine = challenger.ResearchChallenger()
    table = engine._history
    column = table["units_sold"]
    index = engine._days - 1
    altered = column.to_pylist()
    altered[index] = None
    monkeypatch.setattr(engine, "_history", table.set_column(table.schema.get_field_index("units_sold"),
                        "units_sold", pa.array(altered, type=column.type)))
    with pytest.raises(EngineFailure, match="requires_28_consecutive_observed_days"):
        engine.predict(engine.series[0])
    fields = dict(zip(offline.CATEGORICAL_COLUMNS, engine._loaded.identities[engine.series[0]], strict=True))
    payload = dict(**fields, forecast_origin="2016-04-24", history_days=28, observations=[])
    for extra in ({"future_prices": []}, {"snap": []}, {"events": []},
                  {"observations": [{"date": "2016-04-25", "units_sold": 1}]}):
        with pytest.raises(offline.DatasetError):
            offline.parse_context(payload | extra)
