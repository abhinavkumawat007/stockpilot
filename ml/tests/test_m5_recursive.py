"""Synthetic one-step alignment, recursive feedback and leakage regressions."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.m5 import lightgbm_evaluation as direct_runner, recursive as model, recursive_evaluation as runner
from ml.m5.backtest import generate_folds
from ml.m5.dataset import EVALUATION, DatasetError, file_metadata
from ml.m5.direct import DirectConfig, read_origin_context
from ml.m5.evaluation import error_metrics
from ml.m5.features import build_series_features
from test_m5_direct import isolate, synthetic_experiments, synthetic_table
from test_m5_features import series


CONFIG = DirectConfig(boosting_rounds=4, num_threads=1)


class RecordingBooster:
    def __init__(self, increment=0.25):
        self.rows = []
        self.increment = increment

    def feature_name(self):
        return list(model.FEATURE_NAMES)

    def predict(self, matrix, num_threads):
        self.rows.append(matrix.copy())
        return np.nan_to_num(matrix[:, model.FEATURE_NAMES.index("history_lag_1")]).astype(float) + self.increment


def context_for(table, origin=100):
    fold = generate_folds(table, (origin,))[0]
    return model.build_origin_context(isolate(table, fold), fold)


def test_one_step_training_features_and_cutoffs():
    context = context_for(synthetic_table())
    ex = model.build_training_examples(context, CONFIG)
    expected_origins = list(range(28, 100, 8))
    assert ex.origin_days.tolist() == expected_origins * 2
    assert ex.matrix.shape == (len(expected_origins) * 2, len(model.FEATURE_NAMES))
    assert max(ex.origin_days) + 1 <= context.fold.origin_day
    daily = model.build_training_examples(context, DirectConfig(origin_stride=1))
    assert max(daily.origin_days) + 1 == context.fold.origin_day
    for index, day, label in zip(daily.series_indices, daily.origin_days, daily.labels, strict=True):
        assert label == context.series[index].quantities[day]
    for row, label, day, index in zip(ex.matrix, ex.labels, ex.origin_days, ex.series_indices, strict=True):
        source = context.series[index]
        assert label == source.quantities[day]
        np.testing.assert_array_equal(row[:model.CATEGORY_END], ex.encoder.encode(source.identity))
        np.testing.assert_array_equal(row[model.CATEGORY_END:model.SALES_END],
                                      model.latest_sales_features(source.quantities[:day], context.dates[:day]))
        np.testing.assert_array_equal(row[model.SALES_END:model.PRICE_END], source.anchors[day-1, -3:])
        np.testing.assert_array_equal(row[model.PRICE_END:], model.calendar_values(context.dates[day:day+1])[0])


def test_all_28_steps_use_fractional_predictions_and_correct_dates():
    context = context_for(synthetic_table())
    ex = model.build_training_examples(context, CONFIG)
    booster = RecordingBooster()
    originals = [s.quantities.copy() for s in context.series]
    predictions, clipped = model.forecast_recursive(context, ex.encoder, booster, CONFIG)
    assert len(booster.rows) == 28 and clipped == 0 and predictions.shape == (56,)
    ix = model.FEATURE_NAMES.index
    for i, source in enumerate(context.series):
        buffer = originals[i].tolist()
        for step, matrix in enumerate(booster.rows):
            row = matrix[i]
            assert row[ix("history_lag_1")] == buffer[-1]
            for lag in (7, 14, 28):
                assert row[ix(f"history_lag_{lag}")] == buffer[-lag]
            for window in (7, 14, 28):
                tail = np.array(buffer[-window:])
                assert row[ix(f"history_rolling_mean_{window}")] == pytest.approx(tail.mean())
                assert row[ix(f"history_rolling_min_{window}")] == tail.min()
                assert row[ix(f"history_rolling_max_{window}")] == tail.max()
                if window != 14:
                    assert row[ix(f"history_rolling_std_{window}")] == pytest.approx(tail.std(ddof=1), abs=1e-6)
                    assert row[ix(f"history_rolling_zero_ratio_{window}")] == pytest.approx((tail == 0).mean())
            assert row[ix("history_historical_zero_ratio")] == pytest.approx(np.mean(np.array(buffer) == 0))
            assert row[ix("history_days_since_last_positive")] == next(n for n, value in enumerate(reversed(buffer)) if value > 0)
            assert row[ix("target_day_of_week")] == (context.fold.origin + timedelta(days=step+1)).isoweekday()
            np.testing.assert_array_equal(row[:model.CATEGORY_END], ex.encoder.encode(source.identity))
            np.testing.assert_array_equal(row[model.SALES_END:model.PRICE_END], source.anchors[-1, -3:])
            expected = buffer[-1] + .25
            assert predictions[i*28+step] == expected
            buffer.append(expected)
        np.testing.assert_array_equal(source.quantities, originals[i])


def test_zero_missing_and_unseen_history():
    a = series([0]*100, item="SYNTH_A", prices=[None]*100)
    b = series([0]*28+[None]*72, item="SYNTH_B", state="TX")
    table = pa.concat_tables([build_series_features(frame) for frame in (a,b)])
    context = context_for(table, 56)
    ex = model.build_training_examples(context, CONFIG)
    assert len(ex.labels) == 4 and ex.skipped_label_windows == 4
    assert (ex.labels == 0).all()
    booster = RecordingBooster(0)
    results, _ = model.forecast_recursive(context, ex.encoder, booster, CONFIG)
    assert (results == 0).all()
    ix = model.FEATURE_NAMES.index
    first, second = booster.rows[0]
    assert first[ix("history_historical_zero_ratio")] == 1
    assert np.isnan(first[ix("history_days_since_last_positive")])
    assert np.isnan(first[ix("history_historical_nonzero_mean")])
    assert np.isnan(first[ix("origin_price_lag_1")])
    assert first[ix("origin_price_lag_1_missing")] == 1
    assert second[ix("series_id")] == -1 and second[ix("store_id")] == -1
    assert np.isnan(second[ix("history_lag_1")])
    assert np.isnan(booster.rows[-1][1, ix("history_rolling_mean_28")])
    assert booster.rows[-1][1, ix("history_historical_observed_days")] == 55
    assert booster.rows[-1][1, ix("history_historical_zero_ratio")] == 1


def test_future_perturbation_and_physical_truncation(tmp_path):
    original_frames = [series([i%9 for i in range(184)], item="SYNTH_A"),
                       series([i%5 for i in range(184)], item="SYNTH_B", state="TX")]
    table = pa.concat_tables([build_series_features(frame) for frame in original_frames])
    fold = generate_folds(table, (100,))[0]
    full = tmp_path/"full.parquet"
    pq.write_table(table, full)
    history = read_origin_context(full, fold)
    ctx = model.build_origin_context(history, fold)
    ex = model.build_training_examples(ctx, CONFIG)
    trained = model.fit_model(ex, CONFIG)
    expected = model.forecast_recursive(ctx, ex.encoder, trained, CONFIG)[0]
    altered = []
    for frame in original_frames:
        frame = frame.copy()
        frame.loc[fold.origin_day:, "units_sold"] = 987654
        frame.loc[fold.origin_day:, "sell_price"] = Decimal("99.9999")
        frame.loc[fold.origin_day:, "event_status_1"] = "present"
        frame.loc[fold.origin_day:, "snap_CA"] = False
        altered.append(build_series_features(frame))
    changed = tmp_path/"changed.parquet"
    truncated = tmp_path/"truncated.parquet"
    pq.write_table(pa.concat_tables(altered), changed)
    pq.write_table(history, truncated)
    for path in (changed, truncated):
        other = model.build_origin_context(read_origin_context(path, fold), fold)
        new = model.build_training_examples(other, CONFIG)
        np.testing.assert_array_equal(ex.matrix, new.matrix)
        np.testing.assert_array_equal(ex.labels, new.labels)
        assert ex.encoder == new.encoder
        np.testing.assert_array_equal(expected, model.forecast_recursive(other, new.encoder, trained, CONFIG)[0])
    with pytest.raises(DatasetError, match="information boundary"):
        model.build_origin_context(table.select(history.schema.names), fold)


def test_model_reload_determinism_and_nonnegative_predictions(tmp_path):
    context = context_for(synthetic_table())
    ex = model.build_training_examples(context, CONFIG)
    a = model.fit_model(ex, CONFIG)
    b = model.fit_model(ex, CONFIG)
    assert a.model_to_string() == b.model_to_string()
    path = tmp_path/"native.txt"
    a.save_model(str(path))
    predictions, clipped = model.forecast_recursive(context, ex.encoder, a, CONFIG)
    restored, other_clipped = model.forecast_recursive(context, ex.encoder, lgb.Booster(model_file=str(path)), CONFIG)
    np.testing.assert_array_equal(predictions, restored)
    assert clipped == other_clipped and np.isfinite(predictions).all() and (predictions >= 0).all()
    negative, count = model.predict_step(RecordingBooster(-1), np.zeros((2, len(model.FEATURE_NAMES)), dtype=np.float32), CONFIG)
    assert count == 2 and (negative == 0).all()
    with pytest.raises(DatasetError, match="non-finite"):
        model.predict_step(RecordingBooster(np.inf), np.zeros((2, len(model.FEATURE_NAMES)), dtype=np.float32), CONFIG)


def test_complete_experiment_repeat_and_scoring_boundaries(synthetic_experiments, tmp_path, monkeypatch):
    bundle, baseline, spec, baseline_hash = synthetic_experiments
    direct, output = tmp_path/"direct", tmp_path/"recursive"
    direct_runner.train_and_evaluate(bundle, baseline, direct, spec, CONFIG, baseline_hash)
    direct_hash = file_metadata(direct/"manifest.json")["sha256"]
    before = {p: file_metadata(p) for root in (baseline, direct) for p in root.iterdir()}
    read, parquet_file, open_path = pq.read_table, pq.ParquetFile, Path.open
    forecast, fit = runner.forecast_recursive, runner.fit_model
    events = []

    def read_guard(path, *args, **kwargs):
        assert EVALUATION not in Path(path).parts and "holdout" not in Path(path).parts
        if Path(path) == bundle/"features/features.parquet":
            events.append("history" if kwargs["filters"][0][1] == "<=" else "labels")
        elif Path(path) in (baseline/"predictions.parquet", direct/"predictions.parquet"):
            events.append("reference")
        return read(path, *args, **kwargs)

    def parquet_guard(path, *args, **kwargs):
        assert EVALUATION not in Path(path).parts and "holdout" not in Path(path).parts
        return parquet_file(path, *args, **kwargs)

    def open_guard(path, *args, **kwargs):
        assert EVALUATION not in path.parts and "holdout" not in path.parts
        return open_path(path, *args, **kwargs)

    def fit_guard(*args, **kwargs):
        events.append("fit")
        return fit(*args, **kwargs)

    def forecast_guard(*args, **kwargs):
        events.append("forecast")
        return forecast(*args, **kwargs)

    monkeypatch.setattr(pq, "read_table", read_guard)
    monkeypatch.setattr(pq, "ParquetFile", parquet_guard)
    monkeypatch.setattr(Path, "open", open_guard)
    monkeypatch.setattr(runner, "fit_model", fit_guard)
    monkeypatch.setattr(runner, "forecast_recursive", forecast_guard)
    manifest = runner.train_and_evaluate(bundle, baseline, direct, output, spec, CONFIG, baseline_hash, direct_hash)
    assert events == ["history", "fit", "forecast", "forecast", "labels"]*3 + ["reference", "reference"]
    assert manifest["scoring"]["observations"] == 168
    assert [r["training_examples"] for r in manifest["fold_training"]] == [18, 26, 32]
    assert all(r["latest_training_label_day"] <= origin for r, origin in zip(manifest["fold_training"], spec.origins))
    frame = pq.read_table(output/"predictions.parquet").to_pandas()
    aggregate = pd.read_csv(output/"aggregate_metrics.csv").set_index("model")
    assert len(aggregate) == 6
    for key, value in error_metrics(frame.prediction, frame.units_sold).items():
        assert aggregate.loc[runner.MODEL,key] == pytest.approx(value)
    groups = pd.read_csv(output/"horizon_group_metrics.csv")
    assert len(groups) == 24
    for start in (1,8,15,22):
        selected = frame[frame.horizon_step.between(start,start+6)]
        group = groups[(groups.model == runner.MODEL) & (groups.horizon_group == f"{start}-{start+6}")].iloc[0]
        assert group.mae == pytest.approx(error_metrics(selected.prediction, selected.units_sold)["mae"])
    fingerprints = {p: file_metadata(p) for p in output.iterdir() if p.name != "execution.json"}
    assert runner.train_and_evaluate(bundle, baseline, direct, output, spec, CONFIG, baseline_hash, direct_hash) == manifest
    assert fingerprints == {p: file_metadata(p) for p in output.iterdir() if p.name != "execution.json"}
    assert before == {p: file_metadata(p) for root in (baseline,direct) for p in root.iterdir()}
    with pytest.raises(DatasetError, match="separate"):
        runner.train_and_evaluate(bundle, baseline, direct, direct, spec, CONFIG, baseline_hash, direct_hash)
