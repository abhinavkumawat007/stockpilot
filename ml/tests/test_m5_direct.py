"""Synthetic direct-horizon regression tests, including native LightGBM training."""

import json
from datetime import date, timedelta
from pathlib import Path
from decimal import Decimal

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.m5 import lightgbm_evaluation as runner
from ml.m5.backtest import generate_folds
from ml.m5.baseline_evaluation import FrozenCohort, run_experiment
from ml.m5.dataset import CALENDAR, CALENDAR_COLUMNS, EVALUATION, PRICE_COLUMNS, PRICES, SALES_IDS, VALIDATION, DatasetError, file_metadata
from ml.m5.direct import (FEATURE_NAMES, HISTORY_SCHEMA, CategoryEncoder, DirectConfig, build_origin_context,
                          build_prediction_matrix, build_training_examples, read_origin_context)
from ml.m5.features import build_series_features
from ml.m5.pipeline import run_pipeline
from test_m5_features import series
from test_m5_preprocessing import write_csv


def synthetic_table(days=184):
    return pa.concat_tables([build_series_features(series([i % 9 for i in range(days)], item="SYNTH_A")),
                             build_series_features(series([i % 5 for i in range(days)], item="SYNTH_B", state="TX"))])


def isolate(table, fold):
    return table.select(HISTORY_SCHEMA.names).filter(pa.compute.less_equal(table["date"], pa.scalar(fold.origin)))


def test_exact_origin_inclusive_anchors_horizons_and_training_cutoff():
    table = synthetic_table()
    fold = generate_folds(table, (100,128,156))[0]
    context = build_origin_context(isolate(table,fold),fold)
    ex = build_training_examples(context)
    expected_origins = list(range(28, 100-28+1, 8))
    assert ex.origin_days.tolist() == expected_origins * 2
    assert ex.matrix.shape == (len(expected_origins)*28*2,len(FEATURE_NAMES))
    assert ex.series_indices.tolist() == [0]*len(expected_origins)+[1]*len(expected_origins)
    assert max(ex.origin_days)+28 <= fold.origin_day
    row = ex.matrix[0]; ix = FEATURE_NAMES.index
    y = context.series[0].quantities
    assert row[ix("origin_lag_1")] == y[27]
    assert row[ix("origin_lag_7")] == y[21]
    assert row[ix("origin_lag_28")] == y[0]
    assert row[ix("origin_rolling_mean_7")] == pytest.approx(y[21:28].mean())
    assert row[ix("origin_rolling_std_28")] == pytest.approx(y[:28].std(ddof=1))
    assert row[ix("origin_historical_observed_days")] == 28
    assert row[ix("target_day_of_week")] == (fold.first_date+timedelta(days=28)).isoweekday()
    assert ex.matrix[:28,ix("horizon_step")].tolist()==list(range(1,29))
    for name in FEATURE_NAMES:
        if name.startswith("origin_"):
            np.testing.assert_array_equal(ex.matrix[:28,ix(name)],np.repeat(row[ix(name)],28))
    for block, (series_i, origin) in enumerate(zip(ex.series_indices,ex.origin_days,strict=True)):
        np.testing.assert_array_equal(ex.labels[block*28:(block+1)*28],context.series[series_i].quantities[origin:origin+28])
    pred = build_prediction_matrix(context,ex.encoder)
    assert pred.shape == (fold.validation_count,len(FEATURE_NAMES))
    assert pred[0, ix("origin_lag_1")] == y[-1]
    assert pred[0, ix("origin_rolling_mean_28")] == pytest.approx(y[-28:].mean())
    assert pred[0,ix("target_day_of_week")] == fold.validation_start.isoweekday()


def test_missing_sales_price_and_unseen_category_preservation():
    frames = [series([0]*100),series([0]*28+[None]*72,item="SYNTH_OTHER",state="TX")]
    frames[0].loc[25,"units_sold"] = pd.NA
    frames[0].loc[26,"sell_price"] = None
    frames[0].loc[26,"price_record_present"] = False
    table = pa.concat_tables([build_series_features(f) for f in frames])
    fold = generate_folds(table,(56,),(28))[0]
    context=build_origin_context(isolate(table,fold),fold); ex=build_training_examples(context)
    ix=FEATURE_NAMES.index
    assert ex.block_count==1 and ex.skipped_label_windows==1
    assert ex.labels.tolist()==[0]*28
    assert np.isnan(ex.matrix[0,ix("origin_rolling_mean_7")])
    assert np.isnan(ex.matrix[0,ix("origin_price_lag_1")])
    assert ex.matrix[0,ix("origin_price_lag_1_missing")]==1
    assert np.isnan(ex.matrix[0,ix("origin_days_since_last_positive")])
    assert np.isnan(ex.matrix[0,ix("origin_historical_nonzero_mean")])
    assert len(ex.encoder.categories[0])==1
    pred=build_prediction_matrix(context,ex.encoder)
    assert pred[28,ix("series_id")]==-1 and pred[28,ix("store_id")]==-1
    assert np.isnan(pred[28,ix("origin_lag_1")])
    assert ex.encoder.encode(("unseen",)*5)==[-1]*5


def test_reject_history_after_cutoff_target_dated_features_and_inconsistent_ids():
    table=synthetic_table(); fold=generate_folds(table,(100,128,156))[0]; history=isolate(table,fold)
    with pytest.raises(DatasetError,match="information boundary"):
        build_origin_context(table.select(HISTORY_SCHEMA.names),fold)
    with pytest.raises(DatasetError,match="Unavailable or unexpected"):
        build_origin_context(history.append_column("lag_1",pa.array([1]*len(history))),fold)
    ix=history.schema.get_field_index("item_id")
    bad=history.set_column(ix,history.schema.field("item_id"),pa.array(["wrong"]+history["item_id"].to_pylist()[1:]))
    with pytest.raises(DatasetError,match="identity differs"):
        build_origin_context(bad,fold)


def test_adversarial_future_sales_and_prices_do_not_change_training_or_prediction(tmp_path):
    frames=[series([i%9 for i in range(184)],item="SYNTH_A"),series([i%5 for i in range(184)],item="SYNTH_B",state="TX")]
    original=pa.concat_tables([build_series_features(f) for f in frames]);fold=generate_folds(original,(100,128,156))[0]
    full=tmp_path/"full.parquet";pq.write_table(original,full)
    history=read_origin_context(full,fold);ctx=build_origin_context(history,fold);ex=build_training_examples(ctx)
    changes=[]
    for frame in frames:
        changed=frame.copy();changed.loc[fold.origin_day:,"units_sold"]=987654
        changed.loc[fold.origin_day:,"sell_price"]=Decimal("99.9999");changed.loc[fold.origin_day:,"price_record_present"]=True
        changes.append(build_series_features(changed))
    modified=pa.concat_tables(changes);perturbed=tmp_path/"perturbed.parquet";pq.write_table(modified,perturbed)
    truncated=tmp_path/"truncated.parquet";pq.write_table(history,truncated)
    pred=build_prediction_matrix(ctx,ex.encoder)
    config=DirectConfig(boosting_rounds=3,num_threads=1)
    model=runner.fit_model(ex,config);expected,_=runner.predict_model(model,pred,config)
    for path in (perturbed,truncated):
        another=build_origin_context(read_origin_context(path,fold),fold);other=build_training_examples(another)
        np.testing.assert_array_equal(ex.matrix,other.matrix);np.testing.assert_array_equal(ex.labels,other.labels)
        assert ex.encoder==other.encoder
        new_pred=build_prediction_matrix(another,other.encoder);np.testing.assert_array_equal(pred,new_pred)
        np.testing.assert_array_equal(expected,runner.predict_model(model,new_pred,config)[0])
    assert original['units_sold'][fold.origin_day].as_py()!=modified['units_sold'][fold.origin_day].as_py()


def test_native_model_deterministic_serialization_and_nonnegative_predictions(tmp_path):
    table=synthetic_table();fold=generate_folds(table,(100,128,156))[0]
    ctx=build_origin_context(isolate(table,fold),fold);ex=build_training_examples(ctx);matrix=build_prediction_matrix(ctx,ex.encoder)
    config=DirectConfig(boosting_rounds=4,num_threads=1)
    a=runner.fit_model(ex,config);b=runner.fit_model(ex,config)
    assert a.model_to_string()==b.model_to_string()
    path=tmp_path/"native.txt";a.save_model(str(path));reloaded=lgb.Booster(model_file=str(path))
    predictions,clipped=runner.predict_model(a,matrix,config)
    assert predictions.shape==(56,) and np.isfinite(predictions).all() and (predictions>=0).all()
    reload_values,reload_clipped=runner.predict_model(reloaded,matrix,config)
    np.testing.assert_array_equal(predictions,reload_values);assert clipped==reload_clipped
    assert len(runner.prediction_records(predictions,fold,"synthetic"))==56


def test_clipping_negative_and_rejecting_nonfinite_predictions():
    class Stub:
        def __init__(self, values):self.values=values
        def feature_name(self):return list(FEATURE_NAMES)
        def predict(self,matrix,num_threads):return self.values
    x=np.zeros((2,len(FEATURE_NAMES)),dtype=np.float32)
    values,count=runner.predict_model(Stub([-0.25,1.25]),x,DirectConfig())
    np.testing.assert_array_equal(values,[0,1.25]);assert count==1
    with pytest.raises(DatasetError,match="non-finite"):
        runner.predict_model(Stub([np.nan,1]),x,DirectConfig())


@pytest.fixture
def synthetic_experiments(tmp_path):
    raw=tmp_path/"synthetic-raw";raw.mkdir();days=184
    cal=[]
    for i in range(days):
        d=date(2020,1,4)+timedelta(days=i)
        cal.append((d.isoformat(),i//7+1,d.strftime("%A"),(d.weekday()+2)%7+1,d.month,d.year,f"d_{i+1}","","","", "",1,0,0))
    write_csv(raw/CALENDAR,CALENDAR_COLUMNS,cal)
    rows=[(f"ITEM_{i}_CA_SYNTH_validation",f"ITEM_{i}","SYNTH_DEPT","SYNTH_CAT","CA_SYNTH","CA",*[(j+i)%(5+i) for j in range(days)]) for i in range(2)]
    write_csv(raw/VALIDATION,(*SALES_IDS,*(f"d_{i+1}" for i in range(days))),rows)
    write_csv(raw/PRICES,PRICE_COLUMNS,[("CA_SYNTH",f"ITEM_{i}",w,"1.25") for i in range(2) for w in range(1,(days+6)//7+1)])
    (raw/EVALUATION).write_bytes(b"SEALED SYNTHETIC HOLDOUT")
    bundle=tmp_path/"bundle";run_pipeline(raw,bundle,series_count=2,origins=(100,128,156),batch_series=2)
    spec=FrozenCohort("lightweight",2,file_metadata(bundle/"manifest.json")["sha256"],(100,128,156))
    baseline=tmp_path/"baseline";run_experiment(bundle,baseline,spec)
    return bundle,baseline,spec,file_metadata(baseline/"manifest.json")["sha256"]


def test_execution_and_metrics_repeat_without_holdout_or_early_label_access(synthetic_experiments,tmp_path,monkeypatch):
    bundle,baseline,spec,digest=synthetic_experiments;output=tmp_path/"direct";config=DirectConfig(boosting_rounds=4,num_threads=1)
    original_read=pq.read_table; original_fit=runner.fit_model; original_predict=runner.predict_model; original_open=Path.open; events=[]
    def read(path,*args,**kwargs):
        if Path(path)==bundle/"features/features.parquet":
            if kwargs["filters"][0][1]=="<=":
                assert kwargs["columns"]==list(HISTORY_SCHEMA.names);events.append("history")
            else:events.append("labels")
        elif Path(path)==baseline/"predictions.parquet":events.append("baseline_comparison")
        return original_read(path,*args,**kwargs)
    def fit(*args,**kwargs):events.append("train");return original_fit(*args,**kwargs)
    def predict(*args,**kwargs):events.append("predict");return original_predict(*args,**kwargs)
    def open_path(path,*args,**kwargs):
        assert EVALUATION not in path.parts and "holdout" not in path.parts
        return original_open(path,*args,**kwargs)
    monkeypatch.setattr(pq,"read_table",read);monkeypatch.setattr(runner,"fit_model",fit);monkeypatch.setattr(runner,"predict_model",predict);monkeypatch.setattr(Path,"open",open_path)
    before={p.name:file_metadata(p) for p in baseline.iterdir()}
    manifest=runner.train_and_evaluate(bundle,baseline,output,spec,config,digest)
    assert events==["history","train","predict","predict","labels"]*3+["baseline_comparison"]
    assert manifest['scoring']['observations']==168
    assert [r['training_examples'] for r in manifest['fold_training']]==[336,560,728]
    assert all(r['latest_training_label_day']<=spec.origins[i] for i,r in enumerate(manifest['fold_training']))
    assert all((output/f'fold_{i}.txt').is_file() for i in range(1,4))
    assert len(pd.read_csv(output/'aggregate_metrics.csv'))==5
    assert len(pd.read_csv(output/'feature_importance.csv'))==3*len(FEATURE_NAMES)
    comp=pd.read_csv(output/'comparison_to_ma28.csv').set_index('metric');assert comp.loc['mae','delta_lightgbm_minus_ma28']==pytest.approx(comp.loc['mae','lightgbm']-comp.loc['mae','ma28'])
    deterministic={p.name:file_metadata(p) for p in output.iterdir() if p.name!='execution.json'}
    assert runner.train_and_evaluate(bundle,baseline,output,spec,config,digest)==manifest
    assert deterministic=={p.name:file_metadata(p) for p in output.iterdir() if p.name!='execution.json'}
    assert before=={p.name:file_metadata(p) for p in baseline.iterdir()}
