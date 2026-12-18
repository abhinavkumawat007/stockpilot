"""Baseline and evaluation tests use only explicitly synthetic observation histories."""

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.m5 import baseline_evaluation as runner
from ml.m5.backtest import DEFAULT_HORIZON, FORECAST_KEYS, TARGET_SCHEMA, format_validation_targets, generate_folds
from ml.m5.baselines import BASELINES, moving_average_7, moving_average_28, naive, seasonal_naive_7
from ml.m5.dataset import CALENDAR, CALENDAR_COLUMNS, EVALUATION, PRICE_COLUMNS, PRICES, SALES_IDS, VALIDATION, DatasetError, file_metadata
from ml.m5.evaluation import PREDICTION_SCHEMA, SCORED_SCHEMA, error_metrics, metric_tables, score_fold_predictions
from ml.m5.features import build_series_features
from ml.m5.pipeline import run_pipeline
from test_m5_features import series
from test_m5_preprocessing import write_csv


@pytest.mark.parametrize("method,expected", [
    (naive, np.full(28, 28.0)),
    (seasonal_naive_7, np.tile(np.arange(22, 29), 4)),
    (moving_average_7, np.full(28, 25.0)),
    (moving_average_28, np.full(28, 14.5)),
])
def test_baseline_formulas_and_fixed_horizon(method, expected):
    result = method(list(range(1, 29)))
    np.testing.assert_array_equal(result, expected)
    assert result.shape == (28,) and np.isfinite(result).all() and (result >= 0).all()


@pytest.mark.parametrize("method", [naive, seasonal_naive_7, moving_average_7, moving_average_28])
def test_all_zero_history(method):
    assert np.array_equal(method([0] * 28), np.zeros(28))


def test_latest_known_naive_and_complete_calendar_window_requirements():
    assert np.array_equal(naive([2, 0, None, np.nan]), np.zeros(28))
    for history in ([], [None, np.nan, pd.NA]):
        with pytest.raises(DatasetError, match="recorded"):
            naive(history)
    for method, window in ((seasonal_naive_7, 7), (moving_average_7, 7), (moving_average_28, 28)):
        with pytest.raises(DatasetError, match="consecutive"):
            method([1] * (window - 1))
        with pytest.raises(DatasetError, match="consecutive"):
            method([1] * window + [None])
        assert len(method([None] + [1] * window)) == 28


@pytest.mark.parametrize("value", [-1, np.inf, -np.inf, 1.5, True, "1", "invalid", 2**53])
def test_invalid_sales_rejected(value):
    with pytest.raises(DatasetError):
        naive([1, value])


def test_error_metrics_and_zero_denominator():
    result = error_metrics([1, 1, 6, 7], [0, 2, 4, None])
    assert result["scored_rows"] == 3 and result["missing_actuals"] == 1
    assert result["absolute_error_sum"] == 4 and result["actual_units_total"] == 6
    assert result["mae"] == pytest.approx(4/3) and result["rmse"] == pytest.approx(np.sqrt(2))
    assert result["wape"] == pytest.approx(4/6) and result["bias"] == pytest.approx(2/3)
    zero = error_metrics([1, 3], [0, 0])
    assert zero["wape"] is None and zero["mae"] == 2 and zero["bias"] == 2
    missing = error_metrics([1, 2], [None, None])
    assert missing["scored_rows"] == 0 and all(missing[k] is None for k in ("mae", "rmse", "wape", "bias"))
    with pytest.raises(DatasetError):
        error_metrics([1, -2], [0, 1])
    with pytest.raises(DatasetError):
        error_metrics([1], [0, 1])


def test_poolederrors_use_sums_not_mean_series_ratios():
    rows = []
    for fold, entries in (("fold_1", [("A", 1, 2), ("B", 100, 90), ("C", 0, 5)]),
                          ("fold_2", [("A", 1, 1), ("B", 100, 100), ("C", 0, 0)])):
        for key, actual, prediction in entries:
            rows.append({"cohort": "synthetic", "model": "naive", "model_version": "1", "fold_id": fold,
                         "series_id": key, "forecast_origin": date(2020, 4, 1) if fold == "fold_1" else date(2020, 4, 29),
                         "date": date(2020, 4, 2) if fold == "fold_1" else date(2020, 4, 30), "horizon_step": 1,
                         "prediction": float(prediction), "units_sold": actual})
    tables = metric_tables(pa.Table.from_pylist(rows, schema=SCORED_SCHEMA))
    pooled = tables["aggregate_metrics"].iloc[0]
    assert pooled["mae"] == pytest.approx(16 / 6) and pooled["wape"] == pytest.approx(16 / 202)
    assert pooled["rmse"] == pytest.approx(np.sqrt(126 / 6))
    assert pooled["bias"] == pytest.approx(-4/6)
    by_series = tables["series_metrics"].set_index("series_id")
    assert pd.isna(by_series.loc["C", "wape"])
    assert tables["fold_metrics"]["scored_rows"].tolist() == [3, 3]
    assert tables["horizon_metrics"]["scored_rows"].tolist() == [6]


@pytest.fixture
def synthetic_features():
    return pa.concat_tables([build_series_features(series([i % 5 for i in range(112)], item="SYNTH_A")),
                             build_series_features(series([i % 3 for i in range(112)], item="SYNTH_B"))])


def test_forecasts_order_alignment_and_scoring_separation(synthetic_features, tmp_path):
    path = tmp_path / "features.parquet"
    pq.write_table(synthetic_features, path)
    fold = generate_folds(synthetic_features, (28, 56, 84))[0]
    history = runner.read_origin_history(path, fold)
    forecast = runner.forecast_fold(history, fold, "synthetic")
    assert forecast.schema.equals(PREDICTION_SCHEMA) and "units_sold" not in forecast.column_names
    assert forecast["model"].to_pylist() == [model.name for model in BASELINES for _ in range(56)]
    assert forecast["horizon_step"].to_pylist() == list(range(1, 29)) * 8
    assert forecast["series_id"].to_pylist() == [row.series_id for _ in BASELINES for row in fold.series_rows for _ in range(28)]
    assert forecast.equals(runner.forecast_fold(history, fold, "synthetic"))
    labels = runner.read_scoring_labels(path, fold)
    scored = score_fold_predictions(forecast, labels, fold, "synthetic", runner.MODEL_VERSIONS)
    assert scored.schema.equals(SCORED_SCHEMA) and scored["units_sold"].to_pylist() == labels["units_sold"].to_pylist() * 4
    for model in BASELINES:
        part = scored.filter(pa.compute.equal(scored["model"], model.name))
        assert part.select(FORECAST_KEYS).equals(labels.select(FORECAST_KEYS))
    with pytest.raises(DatasetError, match="information boundary"):
        runner.forecast_fold(synthetic_features.select(TARGET_SCHEMA.names), fold, "synthetic")
    with pytest.raises(DatasetError, match="Prediction keys"):
        score_fold_predictions(forecast.take(pa.array(list(reversed(range(forecast.num_rows))))), labels, fold, "synthetic", runner.MODEL_VERSIONS)
    with pytest.raises(DatasetError, match="Scoring labels"):
        score_fold_predictions(forecast, labels.take(pa.array(list(reversed(range(labels.num_rows))))), fold, "synthetic", runner.MODEL_VERSIONS)


def test_adversarial_future_change_and_truncated_history_preserve_every_forecast(synthetic_features, tmp_path):
    full = tmp_path / "full.parquet"
    pq.write_table(synthetic_features, full)
    for fold in generate_folds(synthetic_features, (28, 56, 84)):
        history = runner.read_origin_history(full, fold)
        expected = runner.forecast_fold(history, fold, "synthetic")
        truncated = tmp_path / "truncated.parquet"
        pq.write_table(history, truncated)
        assert expected.equals(runner.forecast_fold(runner.read_origin_history(truncated, fold), fold, "synthetic"))
        dates = synthetic_features["date"].to_pylist()
        changed = synthetic_features.set_column(synthetic_features.schema.get_field_index("units_sold"),
                   synthetic_features.schema.field("units_sold"), pa.array([v if day <= fold.origin else 999999
                           for day, v in zip(dates, synthetic_features["units_sold"].to_pylist(), strict=True)], type=pa.int64()))
        perturbed = tmp_path / "perturbed.parquet"
        pq.write_table(changed, perturbed)
        assert expected.equals(runner.forecast_fold(runner.read_origin_history(perturbed, fold), fold, "synthetic"))
        assert not runner.read_scoring_labels(full, fold).equals(runner.read_scoring_labels(perturbed, fold))


@pytest.fixture
def synthetic_bundle(tmp_path):
    raw = tmp_path / "synthetic-raw"
    raw.mkdir()
    days = 112
    cal = []
    for i in range(days):
        d = date(2020, 1, 4) + timedelta(days=i)
        cal.append((d.isoformat(), i//7+1, d.strftime("%A"), (d.weekday()+2)%7+1, d.month, d.year, f"d_{i+1}", "", "", "", "", 1, 0, 0))
    write_csv(raw / CALENDAR, CALENDAR_COLUMNS, cal)
    sales = [(f"ITEM_{i}_CA_SYNTH_validation", f"ITEM_{i}", "SYNTH_DEPT", "SYNTH_CAT", "CA_SYNTH", "CA",
              *[(j+i) % (5+i) for j in range(days)]) for i in range(2)]
    write_csv(raw / VALIDATION, (*SALES_IDS, *(f"d_{i+1}" for i in range(days))), sales)
    write_csv(raw / PRICES, PRICE_COLUMNS, [("CA_SYNTH", f"ITEM_{i}", w, "1.25") for i in range(2) for w in range(1,17)])
    (raw / EVALUATION).write_bytes(b"SEALED SYNTHETIC HOLDOUT")
    bundle = tmp_path / "bundle"
    run_pipeline(raw, bundle, series_count=2, origins=(28, 56, 84), batch_series=2)
    spec = runner.FrozenCohort("lightweight", 2, file_metadata(bundle / "manifest.json")["sha256"], (28, 56, 84))
    return bundle, spec


def test_experiment_order_reproducibility_and_no_holdout_or_price_access(synthetic_bundle, tmp_path, monkeypatch):
    bundle, spec = synthetic_bundle
    events = []
    original_read, original_forecast, original_open = pq.read_table, runner.forecast_fold, Path.open

    def read_table(path, *args, **kwargs):
        assert Path(path) == bundle / runner.FEATURE_PATH
        assert kwargs["columns"] == list(TARGET_SCHEMA.names)
        events.append("history" if kwargs["filters"][0][1] == "<=" else "labels")
        return original_read(path, *args, **kwargs)

    def forecast(*args, **kwargs):
        events.append("forecast")
        return original_forecast(*args, **kwargs)

    def open_path(path, *args, **kwargs):
        assert EVALUATION not in path.parts and "holdout" not in path.parts
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(pq, "read_table", read_table)
    monkeypatch.setattr(runner, "forecast_fold", forecast)
    monkeypatch.setattr(Path, "open", open_path)
    output = tmp_path / "results"
    manifest = runner.run_experiment(bundle, output, spec)
    assert events == ["history", "forecast", "labels"] * 3
    assert manifest["scoring"]["observations_per_model"] == 168
    assert manifest["scoring"]["total_prediction_rows"] == 672
    assert len(manifest["artifacts"]) == 8
    assert (output / "execution.json").is_file()
    assert {a["kind"] for a in manifest["plot_selection"]["examples"]} == {"least-zero-heavy", "most-zero-heavy"}
    snapshots = {name: file_metadata(output / name) for name in manifest["artifacts"] | {"manifest.json": None}}
    assert runner.run_experiment(bundle, output, spec) == manifest
    assert snapshots == {name: file_metadata(output / name) for name in snapshots}
    assert json.loads((output / "execution.json").read_text())["prediction_rows"] == 672


def test_frozen_bundle_tampering_is_rejected(synthetic_bundle):
    bundle, spec = synthetic_bundle
    path = bundle / runner.FEATURE_PATH
    payload = path.read_bytes()
    path.write_bytes(b"x" + payload[1:])
    with pytest.raises(DatasetError, match="checksum"):
        runner.load_frozen_cohort(bundle, spec)
