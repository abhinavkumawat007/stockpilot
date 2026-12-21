"""Synthetic final-selection, native package and offline inference regressions."""

from dataclasses import asdict, replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
import json
import shutil

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.m5 import final_inference as inference
from ml.m5.backtest import generate_folds
from ml.m5.baseline_evaluation import load_frozen_cohort
from ml.m5.dataset import DatasetError, EVALUATION, file_metadata
from ml.m5.direct import CATEGORICAL_COLUMNS, FEATURE_NAMES, build_origin_context, build_training_examples, build_prediction_matrix, feature_contract, read_origin_context
from ml.m5.features import build_series_features
from ml.m5.final_audit import selection_decision, verified_manifest, OPTIMIZED, MA28
from ml.m5.final_model import final_fold, development_contexts
from ml.m5.lightgbm_evaluation import fit_model, predict_model, prediction_records
from ml.m5.search_trials import write_json
from ml.m5.pipeline import tree_files
from test_m5_direct import synthetic_experiments, isolate
from test_m5_features import series


def test_provisional_selection_is_reproducible_and_cautious():
    agg,fold,by_series=[],[],[]
    for cohort,ml_mae,baseline in (("diverse",1.0,1.1),("lightweight",1.2,1.0)):
        for model,mae in ((OPTIMIZED,ml_mae),(MA28,baseline)):
            agg.append({"cohort":cohort,"model":model,"mae":mae,"rmse":mae+1,"bias":.1})
            for n in range(3):fold.append({"cohort":cohort,"model":model,"fold_id":f"f{n}","mae":mae})
            by_series.append({"cohort":cohort,"model":model,"series_id":"s","mae":mae})
    tables={"aggregate_metrics":pd.DataFrame(agg),"fold_metrics":pd.DataFrame(fold),"series_metrics":pd.DataFrame(by_series)}
    decision=selection_decision(tables)
    assert decision["champion"]==MA28 and decision["ml_candidate"]==OPTIMIZED
    assert decision==selection_decision({k:v.sample(frac=1,random_state=2) for k,v in tables.items()})


def test_pinned_upstream_artifact_integrity(tmp_path):
    (tmp_path/"source.txt").write_text("synthetic research")
    write_json(tmp_path/"manifest.json",{"artifacts":{"source.txt":{"path":"source.txt",**file_metadata(tmp_path/"source.txt")}}})
    digest=file_metadata(tmp_path/"manifest.json")["sha256"]
    verified_manifest(tmp_path,digest)
    with pytest.raises(DatasetError,match="fingerprint"):
        verified_manifest(tmp_path,"0"*64)
    (tmp_path/"source.txt").write_text("changed")
    with pytest.raises(DatasetError,match="fingerprint"):
        verified_manifest(tmp_path,digest)
    (tmp_path/"source.txt").unlink()
    with pytest.raises(DatasetError,match="coverage"):
        verified_manifest(tmp_path,digest)


@pytest.fixture(scope="module")
def package_fixture(tmp_path_factory):
    """A fully synthetic model using the versioned input contract and fixed date bounds."""
    path=tmp_path_factory.mktemp("synthetic-final")
    frames=[series([i%7 for i in range(1913)],item="SYNTH_A",start="2011-01-29"),
            series([i%5 for i in range(1913)],item="SYNTH_B",state="TX",start="2011-01-29")]
    frames[0].loc[1910,"sell_price"]=Decimal("3.0000")
    frames[1].loc[1911,"sell_price"]=None
    frames[1].loc[1911,"price_record_present"]=False
    table=pa.concat_tables([build_series_features(frame) for frame in frames])
    source=SimpleNamespace(folds=generate_folds(table,(1885,)))
    fold=final_fold(source)
    context=build_origin_context(table.select(inference.HISTORY_SCHEMA.names),fold)
    config=inference.FROZEN_CANDIDATE
    training=build_training_examples(context,config)
    assert training.origin_days.max()+28<=1913
    matrix=build_prediction_matrix(context,training.encoder)
    model=fit_model(training,config)
    expected,_=predict_model(model,matrix,config)
    model.save_model(str(path/inference.MODEL_FILE))
    pq.write_table(prediction_records(expected,fold,"synthetic",model=inference.MODEL_ID,model_version=inference.MODEL_VERSION),
                   path/"verification_predictions.parquet")
    write_json(path/"baseline.json",inference.BASELINE_CONTRACT)
    write_json(path/"decision.json",{"scope":"synthetic fixture"})
    for name in ("selection_decision.md","model_card.md","holdout_protocol.md"):
        (path/name).write_text("Synthetic test fixture.")
    (path/"evidence").mkdir()
    for name in ("aggregate_metrics","fold_metrics","horizon_metrics","series_metrics"):
        (path/"evidence"/f"{name}.csv").write_text("synthetic_fixture\ntrue\n")
    files={name:{"path":name,**file_metadata(path/name)} for name in sorted(tree_files(path))}
    manifest={"schema_version":1,"dataset_version":"m5-phase-6.6-frozen-development-diverse","scope":"synthetic test fixture",
        "model":{"identifier":inference.MODEL_ID,"version":inference.MODEL_VERSION,"file":inference.MODEL_FILE,
                 "strategy":"direct","horizon":28,"configuration":asdict(config),"parameters":config.parameters()},
        "feature_schema":feature_contract(),"input_schema":inference.INPUT_CONTRACT,"output_schema":inference.OUTPUT_CONTRACT,
        "environment":inference.environment(),"baseline":inference.BASELINE_CONTRACT,
        "training":{"first_date":fold.first_date.isoformat(),"cutoff":fold.origin.isoformat(),"history_days":1913,
                    "last_example_origin_day":int(training.origin_days.max()),"latest_training_label_day":int(training.origin_days.max())+28,
                    "boosting_rounds":model.current_iteration(),"category_vocabulary":training.encoder.manifest_entry(),
                    "eligible_identities":[list(s.identity) for s in context.series]},
        "artifacts":files}
    write_json(path/"manifest.json",manifest)
    (path/"manifest.sha256").write_text(file_metadata(path/"manifest.json")["sha256"]+"\n")
    contexts=[]
    for frame in frames:
        contexts.append(inference.ForecastContext(**{k:frame[k].iloc[0] for k in CATEGORICAL_COLUMNS},
                        forecast_origin=fold.origin,history_days=1913,
                        observations=tuple(inference.Observation(row.date.date(),int(row.units_sold),row.sell_price)
                                           for row in frame.itertuples())))
    return path,contexts,matrix,expected


def test_frozen_model_load_feature_parity_and_series_isolation(package_fixture):
    path,contexts,matrix,expected=package_fixture
    digest=file_metadata(path/"manifest.json")["sha256"]
    loaded=inference.load_model(path,digest)
    outputs=[]
    for i,context in enumerate(contexts):
        np.testing.assert_array_equal(inference.origin_matrix(context,loaded.encoder),matrix[i*28:(i+1)*28])
        result=inference.forecast(context,loaded,strategy="direct")
        assert result["status"]=="ok"
        assert len(result["predictions"])==28
        assert [r["horizon_step"] for r in result["predictions"]]==list(range(1,29))
        assert [r["date"] for r in result["predictions"]]==[(context.forecast_origin+timedelta(days=s)).isoformat() for s in range(1,29)]
        assert all(r["series_id"]==context.series_id and r["model_version"]==inference.MODEL_VERSION for r in result["predictions"])
        values=np.array([r["predicted_units"] for r in result["predictions"]])
        assert np.isfinite(values).all() and (values>=0).all()
        np.testing.assert_array_equal(values,expected[i*28:(i+1)*28])
        outputs.append(result)
    for context,result in zip(reversed(contexts),reversed(outputs),strict=True):
        assert inference.forecast(context,loaded,strategy="direct")==result
    assert inference.forecast_from_package(contexts[0],path,strategy="direct",expected_manifest_sha256=digest)==outputs[0]


def test_missing_history_prices_and_cold_start_policy(package_fixture):
    path,contexts,_,_=package_fixture
    context=contexts[0]
    loaded=inference.load_model(path)
    old_gap=replace(context,observations=context.observations[1:])
    matrix=inference.origin_matrix(old_gap,loaded.encoder)
    assert matrix[0,FEATURE_NAMES.index("origin_historical_observed_days")]==1912
    assert inference.forecast(old_gap,loaded,strategy="direct")["status"]=="ok"
    missing_price=replace(context,observations=tuple(replace(o,sell_price=None) for o in context.observations))
    matrix=inference.origin_matrix(missing_price,loaded.encoder)
    assert np.isnan(matrix[0,FEATURE_NAMES.index("origin_price_lag_1")])
    assert matrix[0,FEATURE_NAMES.index("origin_price_lag_1_missing")]==1
    assert inference.forecast(missing_price,loaded,strategy="direct")["status"]=="ok"
    short=replace(context,history_days=27,observations=context.observations[-27:])
    gap=replace(context,observations=context.observations[:-1])
    unknown=replace(context,observations=tuple(replace(o,units_sold=None) for o in context.observations))
    for case in (short,gap,unknown):
        result=inference.forecast(case,loaded,strategy="direct")
        assert result["status"]=="insufficient_data" and result["predictions"]==[]
    zeros=replace(context,observations=tuple(replace(o,units_sold=0) for o in context.observations))
    result=inference.forecast(zeros,loaded,strategy="direct")
    assert result["reason"]=="all_observed_sales_zero" and result["status"]=="fallback"
    assert all(r["predicted_units"]==0 for r in result["predictions"])


def test_origin_only_fallbacks_and_no_future_inputs(package_fixture):
    path,contexts,_,_=package_fixture
    context=contexts[0]
    loaded=inference.load_model(path)
    cases=[(replace(context,series_id="UNSEEN"),"unseen_series_identity"),
           (replace(context,category_id=None),"incomplete_static_metadata"),
           (replace(context,department_id="different"),"incompatible_series_metadata"),
           (replace(context,forecast_origin=context.forecast_origin-timedelta(days=1),history_days=1912,
                    observations=context.observations[:-1]),"origin_precedes_model_training_cutoff")]
    for case,reason in cases:
        result=inference.forecast(case,loaded,strategy="direct")
        assert result["status"]=="fallback" and result["reason"]==reason
        assert len(result["predictions"])==28 and all(r["model_id"]==inference.BASELINE_ID for r in result["predictions"])
    with pytest.raises(DatasetError,match="outside"):
        replace(context,observations=(*context.observations,inference.Observation(context.forecast_origin+timedelta(days=1),9999)))
    with pytest.raises(DatasetError,match="Duplicate"):
        replace(context,observations=(*context.observations,context.observations[-1]))
    with pytest.raises(DatasetError,match="outside"):
        replace(context,history_days=28)
    class InvalidBooster:
        def feature_name(self):return list(FEATURE_NAMES)
        def predict(self,*args,**kwargs):return np.full(28,np.nan)
    assert inference.forecast(context,replace(loaded,model=InvalidBooster()),strategy="direct")["reason"]=="native_prediction_failed"


def test_artifact_loading_failures_are_explicit(package_fixture,tmp_path):
    path,contexts,_,_=package_fixture
    context=contexts[0]
    missing=inference.forecast_from_package(context,tmp_path/"missing",strategy="direct")
    assert missing["reason"]=="artifact_unavailable" and missing["status"]=="fallback"
    broken=tmp_path/"broken"
    shutil.copytree(path,broken)
    with (broken/"model.txt").open("a") as stream:stream.write("tampered")
    with pytest.raises(DatasetError,match="checksum"):
        inference.load_model(broken)
    assert inference.forecast_from_package(context,broken,strategy="direct")["reason"]=="artifact_incompatible"
    incompatible=tmp_path/"incompatible"
    shutil.copytree(path,incompatible)
    manifest=json.loads((incompatible/"manifest.json").read_text())
    manifest["feature_schema"]=manifest["feature_schema"][:-1]
    write_json(incompatible/"manifest.json",manifest)
    (incompatible/"manifest.sha256").write_text(file_metadata(incompatible/"manifest.json")["sha256"]+"\n")
    with pytest.raises(DatasetError,match="incompatible"):
        inference.load_model(incompatible)
    with pytest.raises(DatasetError,match="checksum"):
        inference.load_model(path,"0"*64)


def test_json_input_schema_and_observation_validation():
    value={"series_id":"AUTHORIZED_SYNTH","item_id":"item","store_id":"store","forecast_origin":"2020-01-28","history_days":28,
           "observations":[{"date":f"2020-01-{i:02d}","units_sold":i%3,"sell_price":"1.25"} for i in range(1,29)]}
    context=inference.parse_context(value)
    assert context.category_id is None
    assert inference.forecast(context)["status"]=="ok"
    for invalid in (value|{"future_sales":[1]},value|{"history_days":True},value|{"forecast_origin":"20200128"},
                    value|{"observations":[{"date":"2020-01-28","units_sold":True}]},
                    value|{"observations":[{"date":"2020-01-28","units_sold":1,"sell_price":"NaN"}]},
                    value|{"observations":[{"date":"2020-01-28","units_sold":1,"sell_price":"0.00001"}]}):
        with pytest.raises(DatasetError):inference.parse_context(invalid)


def test_final_development_readers_never_access_sealed_paths(synthetic_experiments,monkeypatch):
    bundle,_,spec,_=synthetic_experiments
    original_open,original_read,original_parquet=Path.open,pq.read_table,pq.ParquetFile
    def guard(path):
        assert EVALUATION not in Path(path).parts and "holdout" not in Path(path).parts
    def open_path(path,*args,**kwargs):guard(path);return original_open(path,*args,**kwargs)
    def read(path,*args,**kwargs):guard(path);return original_read(path,*args,**kwargs)
    def parquet(path,*args,**kwargs):guard(path);return original_parquet(path,*args,**kwargs)
    monkeypatch.setattr(Path,"open",open_path)
    monkeypatch.setattr(pq,"read_table",read)
    monkeypatch.setattr(pq,"ParquetFile",parquet)
    source=load_frozen_cohort(bundle,spec)
    fold=final_fold(source)
    history=read_origin_context(source.path,fold)
    assert history.num_rows==184*2 and max(history["date"].to_pylist())==fold.origin
    examples=build_training_examples(build_origin_context(history,fold),inference.FROZEN_CANDIDATE)
    assert max(examples.origin_days)+28<=fold.origin_day
    contexts=list(development_contexts(source,fold))
    assert len(contexts)==2 and all(item.history_days==184 for item in contexts)
