"""Synthetic diagnostics and immutable-reference comparison regressions."""

from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pytest

from ml.m5 import direct, lightgbm_evaluation as direct_runner, recursive, recursive_evaluation as recursive_runner
from ml.m5.backtest import generate_folds, format_validation_targets, TARGET_SCHEMA
from ml.m5.baseline_evaluation import forecast_fold, load_frozen_cohort
from ml.m5.comparison import (MODELS, DIRECT, RECURSIVE, KEYS, aligned_predictions, history_statistics,
                              paired_diagnostics, rankings, grouped_metrics)
from ml.m5.comparison_control import matched_examples, FEATURE_NAMES
from ml.m5.dataset import DatasetError, EVALUATION, file_metadata
from ml.m5.evaluation import score_fold_predictions
from ml.m5.model_comparison import run_comparison, verify_references, origin_diagnostics, reference_predictions
from ml.m5.recursive_evaluation import horizon_group_metrics
from test_m5_direct import synthetic_experiments, synthetic_table, isolate


def scored_fixture():
    table = synthetic_table()
    fold = generate_folds(table, (100,))[0]
    history = isolate(table, fold).select(TARGET_SCHEMA.names)
    actual = table.filter(pc.and_(pc.greater(table["date"], fold.origin), pc.less_equal(table["date"], fold.validation_end)))
    labels = format_validation_targets(actual.select(TARGET_SCHEMA.names), fold)
    from ml.m5.baseline_evaluation import MODEL_VERSIONS
    scored = score_fold_predictions(forecast_fold(history, fold, "synthetic"), labels, fold, "synthetic", MODEL_VERSIONS)
    return scored, fold, labels, MODEL_VERSIONS


def test_alignment_accepts_unordered_rows_and_rejects_missing_duplicate_wrong_date_and_labels():
    scored, fold, labels, versions = scored_fixture()
    def check(data):
        return aligned_predictions(data, (fold,), {fold.fold_id: labels}, "synthetic", versions)
    assert check(scored.take(pa.array(list(reversed(range(len(scored))))))).equals(scored)
    with pytest.raises(DatasetError, match="coverage"):
        check(scored.slice(1))
    with pytest.raises(DatasetError, match="target keys"):
        check(pa.concat_tables([scored.slice(1), scored.slice(1, 1)]))
    for name, changed in (("date", fold.origin), ("forecast_origin", fold.validation_start), ("horizon_step", 28), ("units_sold", 999)):
        field = scored.schema.field(name)
        values = scored[name].to_pylist()
        values[0] = changed
        with pytest.raises(DatasetError, match="target keys"):
            check(scored.set_column(scored.schema.get_field_index(name), field, pa.array(values, type=field.type)))
    field = scored.schema.field("cohort")
    with pytest.raises(DatasetError, match="cohort"):
        check(scored.set_column(0, field, pa.array(["other"] * len(scored))))


def test_history_groups_and_missing_zero_distinction():
    assert history_statistics([None] * 30)["demand_group"] == "insufficient"
    assert history_statistics([0]*27 + [None])["demand_group"] == "insufficient"
    zero = history_statistics([0]*28+[None])
    assert zero["demand_group"] == "all_zero" and zero["zero_ratio"] == 1
    assert zero["average_demand_interval_observed_days"] is None
    assert history_statistics([3]*28)["demand_group"] == "low_zero"
    assert history_statistics([0]*7 + [1]*21)["demand_group"] == "medium_zero"
    high = history_statistics([0]*21 + [2]*7 + [None])
    assert high["demand_group"] == "high_zero"
    assert high["average_demand_interval_observed_days"] == 4
    assert high["mean_observed_units"] == .5 and high["missing_days"] == 1


def test_pooled_metrics_rankings_signed_bias_and_undefined_wape():
    frame = pd.DataFrame({"cohort": ["c"]*6, "model": ["a"]*3+["b"]*3, "model_version": ["1"]*6,
                          "series_id": ["s1","s2","s2"]*2, "fold_id": ["f"]*6,
                          "units_sold": [0,0,8]*2, "prediction": [2,0,2,0,0,8]})
    pooled = grouped_metrics(frame, ())
    a = pooled[pooled.model.eq("a")].iloc[0]
    assert a.mae == pytest.approx(8/3) and a.bias == pytest.approx(-4/3) and a.wape == 1
    ranked = rankings(pooled)
    assert ranked.model.tolist() == ["b","a"]
    series = rankings(grouped_metrics(frame, ("series_id",)), ("series_id",))
    assert series[series.series_id.eq("s1")].wape_rank.isna().all()
    assert series[series.series_id.eq("s1")].bias.tolist() == [0,2]


def test_horizon_groups_and_paired_differences_are_pooled_and_deterministic():
    scored, _, _, _ = scored_fixture()
    groups = horizon_group_metrics(scored)
    assert len(groups) == 16 and groups.observations.eq(14).all()
    assert set(groups.horizon_group) == {"1-7","8-14","15-21","22-28"}
    # Two item clusters. All 6 methods predict the same two series, except one worse direct method.
    rows = []
    for model in MODELS:
        for series, actuals in (("a", [0, 4]), ("b", [0, 2])):
            for step, actual in enumerate(actuals, 1):
                rows.append({"cohort":"c", "model":model, "model_version":"1", "fold_id":"f",
                             "series_id":series, "item_id":series, "forecast_origin":"2020-01-01",
                             "date":f"2020-01-0{step+1}", "horizon_step":step, "units_sold":actual,
                             "prediction":actual + (2 if model==DIRECT and series=="a" else 0)})
    frame = pd.DataFrame(rows)
    one, two = paired_diagnostics(frame), paired_diagnostics(frame.sample(frac=1, random_state=3))
    for key in one:
        pd.testing.assert_frame_equal(one[key], two[key])
    assert len(one["paired_aggregate"]) == 15
    row = one["paired_aggregate"].query("reference == 'moving_average_28' and candidate == @DIRECT").iloc[0]
    assert row.mae_delta == 1 and pd.isna(row.relative_mae_change)
    assert row.series_losses == 1 and row.series_ties == 1 and row.series_wins == 0
    assert row.cluster_bootstrap_p025 == 0 and row.cluster_bootstrap_p975 == 2


def test_matched_origin_training_uses_exact_direct_shared_features_and_targets():
    table = synthetic_table()
    fold = generate_folds(table, (100,))[0]
    config = direct.DirectConfig(boosting_rounds=4,num_threads=1)
    matched, reference, context = matched_examples(isolate(table,fold),fold,config)
    assert len(matched.labels)*28 == len(reference.labels)
    assert len(FEATURE_NAMES) == 28
    assert matched.origin_days.tolist() == reference.origin_days.tolist()
    np.testing.assert_array_equal(matched.labels, reference.labels[::28])
    assert max(matched.origin_days)+28 <= fold.origin_day
    booster = recursive.fit_model(matched,config,feature_names=FEATURE_NAMES)
    values,_ = recursive.forecast_recursive(context,matched.encoder,booster,config,feature_names=FEATURE_NAMES)
    assert values.shape == (56,) and np.isfinite(values).all() and (values >= 0).all()


def test_verified_comparison_reproducibility_tampering_and_no_holdout(synthetic_experiments,tmp_path,monkeypatch):
    bundle,baseline,spec,baseline_hash = synthetic_experiments
    direct_path,recursive_path,output = tmp_path/"direct",tmp_path/"recursive",tmp_path/"comparison"
    config = direct.DirectConfig(boosting_rounds=4,num_threads=1)
    direct_runner.train_and_evaluate(bundle,baseline,direct_path,spec,config,baseline_hash)
    direct_hash = file_metadata(direct_path/"manifest.json")["sha256"]
    recursive_runner.train_and_evaluate(bundle,baseline,direct_path,recursive_path,spec,config,baseline_hash,direct_hash)
    paths = {"baseline":baseline, "direct":direct_path, "recursive":recursive_path}
    hashes = {"baseline":baseline_hash, "direct":direct_hash, "recursive":file_metadata(recursive_path/"manifest.json")["sha256"]}
    originals = {p:file_metadata(p) for root in paths.values() for p in root.iterdir()}
    original_open, original_read, original_parquet = Path.open,pq.read_table,pq.ParquetFile
    def guard(path):
        parts = Path(path).parts
        assert EVALUATION not in parts and "holdout" not in parts
    def open_path(path,*args,**kwargs):
        guard(path);return original_open(path,*args,**kwargs)
    def read(path,*args,**kwargs):
        guard(path);return original_read(path,*args,**kwargs)
    def parquet(path,*args,**kwargs):
        guard(path);return original_parquet(path,*args,**kwargs)
    monkeypatch.setattr(Path,"open",open_path)
    monkeypatch.setattr(pq,"read_table",read)
    monkeypatch.setattr(pq,"ParquetFile",parquet)
    manifest = run_comparison(bundle,paths,output,spec,hashes=hashes)
    assert manifest["predictions_per_model"] == 168 and manifest["models"] == MODELS
    fingerprints = {name:file_metadata(output/name) for name in [*manifest["artifacts"],"manifest.json"]}
    assert run_comparison(bundle,paths,output,spec,hashes=hashes) == manifest
    assert fingerprints == {name:file_metadata(output/name) for name in fingerprints}
    assert originals == {p:file_metadata(p) for p in originals}
    source = load_frozen_cohort(bundle,spec)
    assert len(origin_diagnostics(source)) == 6 and reference_predictions(source,paths).num_rows == 1008
    with pytest.raises(DatasetError,match="fingerprint"):
        verify_references(source, paths, hashes | {"recursive":"0"*64})
    with pytest.raises(DatasetError,match="separate"):
        run_comparison(bundle,paths,direct_path,spec,hashes=hashes)
    (recursive_path/"predictions.parquet").write_bytes(b"tampered synthetic output")
    with pytest.raises(DatasetError,match="artifact differs"):
        verify_references(source,paths,hashes)
