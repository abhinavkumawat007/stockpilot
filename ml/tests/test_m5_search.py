"""Synthetic regressions for bounded optimization, resume and causal training."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.m5 import hyperparameter_search as runner, search_trials as trials
from ml.m5.backtest import generate_folds
from ml.m5.baseline_evaluation import FrozenCohort, load_frozen_cohort, run_experiment
from ml.m5.dataset import DatasetError, EVALUATION, file_metadata
from ml.m5.direct import DirectConfig, FEATURE_NAMES, build_origin_context, build_prediction_matrix, build_training_examples, read_origin_context
from ml.m5.features import build_series_features
from ml.m5.lightgbm_evaluation import fit_model, predict_model, train_and_evaluate
from ml.m5.pipeline import run_pipeline
from ml.m5.search import Candidate, SPACE, generate_candidates, select_candidate
from test_m5_direct import synthetic_experiments
from test_m5_features import series


@pytest.mark.parametrize("kwargs",[
    {"learning_rate":float("nan")},{"learning_rate":.2},{"num_leaves":47,"max_depth":4},
    {"num_leaves":23.5},{"min_data_in_leaf":0},{"boosting_rounds":0},
    {"feature_fraction":0},{"lambda_l1":-1},{"lambda_l2":float("inf")},
    {"origin_stride":1},{"seed":1},{"num_threads":0},
])
def test_candidate_validation(kwargs):
    with pytest.raises(DatasetError):
        Candidate(**kwargs)


def test_seeded_unique_search_and_control():
    a=generate_candidates()
    b=generate_candidates()
    assert a==b and len(a)==18 and len({c.trial_id for c in a})==18
    assert generate_candidates(4)==a[:4] and generate_candidates(seed=43)[1:]!=a[1:]
    assert generate_candidates(1)[0].parameters()==(DirectConfig().parameters() | {"feature_fraction":1.0,"lambda_l1":0.0})
    assert all(c.num_leaves<=2**c.max_depth for c in a)
    assert all(getattr(c,name) in allowed for c in a for name,allowed in SPACE.items())
    for count in (0,257,True):
        with pytest.raises(DatasetError):generate_candidates(count)
    assert all(c.num_threads==1 for c in generate_candidates(4,threads=1))


def test_primary_selection_uses_mae_only_with_stable_ties():
    frame=pd.DataFrame([{"trial_id":"trial-z","status":"complete","mae":1.0,"rmse":.1},
                        {"trial_id":"trial-a","status":"complete","mae":1.0,"rmse":3.0},
                        {"trial_id":"trial-0","status":"failed","mae":0.0,"rmse":0.0},
                        {"trial_id":"trial-b","status":"complete","mae":1.1,"rmse":.01}])
    assert select_candidate(frame).trial_id=="trial-a"
    assert select_candidate(frame.sample(frac=1,random_state=3)).trial_id=="trial-a"
    with pytest.raises(DatasetError):select_candidate(frame[frame.status.eq("failed")])


def test_searched_model_future_perturbation_physical_cutoff_and_reload(tmp_path):
    frames=[series([i%9 for i in range(184)],item="SYNTH_A"),
            series([i%5 for i in range(184)],item="SYNTH_B",state="TX")]
    original=pa.concat_tables([build_series_features(f) for f in frames])
    fold=generate_folds(original,(100,))[0]
    full=tmp_path/"full.parquet"
    pq.write_table(original,full)
    historic=read_origin_context(full,fold)
    truncated=tmp_path/"truncated.parquet"
    pq.write_table(historic,truncated)
    changed=[]
    for f in frames:
        copy=f.copy()
        copy.loc[fold.origin_day:,"units_sold"]=9999
        copy.loc[fold.origin_day:,"sell_price"]=Decimal("99.9999")
        copy.loc[fold.origin_day:,"event_status_1"]="present"
        copy.loc[fold.origin_day:,"snap_CA"]=False
        changed.append(build_series_features(copy))
    altered=tmp_path/"altered.parquet"
    pq.write_table(pa.concat_tables(changed),altered)
    candidate=generate_candidates(2,threads=1)[1]
    context=build_origin_context(historic,fold)
    training=build_training_examples(context,candidate)
    assert training.origin_days.max()+28<=fold.origin_day
    for block,(index,day) in enumerate(zip(training.series_indices,training.origin_days,strict=True)):
        np.testing.assert_array_equal(training.labels[block*28:(block+1)*28],context.series[index].quantities[day:day+28])
    matrix=build_prediction_matrix(context,training.encoder)
    model=fit_model(training,candidate)
    assert model.feature_name()==list(FEATURE_NAMES)
    expected,_=predict_model(model,matrix,candidate)
    assert np.isfinite(expected).all() and (expected>=0).all()
    model_path=tmp_path/"native.txt"
    model.save_model(str(model_path))
    np.testing.assert_array_equal(expected,predict_model(lgb.Booster(model_file=str(model_path)),matrix,candidate)[0])
    for path in (altered,truncated):
        other=build_origin_context(read_origin_context(path,fold),fold)
        examples=build_training_examples(other,candidate)
        np.testing.assert_array_equal(training.matrix,examples.matrix)
        np.testing.assert_array_equal(training.labels,examples.labels)
        other_matrix=build_prediction_matrix(other,examples.encoder)
        np.testing.assert_array_equal(matrix,other_matrix)
        np.testing.assert_array_equal(expected,predict_model(model,other_matrix,candidate)[0])
    with pytest.raises(DatasetError,match="feature matrix"):
        predict_model(model,matrix[:,:-1],candidate)


@pytest.fixture
def search_inputs(synthetic_experiments,tmp_path):
    light_bundle,light_base,light_spec,light_hash=synthetic_experiments
    diverse_bundle=tmp_path/"diverse-bundle"
    run_pipeline(tmp_path/"synthetic-raw",diverse_bundle,cohort="diverse",series_count=2,origins=light_spec.origins,batch_series=2)
    diverse_spec=FrozenCohort("diverse",2,file_metadata(diverse_bundle/"manifest.json")["sha256"],light_spec.origins)
    diverse_base=tmp_path/"diverse-baseline"
    run_experiment(diverse_bundle,diverse_base,diverse_spec)
    values=[]
    for spec,bundle,baseline,digest in [(diverse_spec,diverse_bundle,diverse_base,file_metadata(diverse_base/"manifest.json")["sha256"]),
                                        (light_spec,light_bundle,light_base,light_hash)]:
        path=tmp_path/f"{spec.name}-direct"
        train_and_evaluate(bundle,baseline,path,spec,DirectConfig(num_threads=1),digest)
        values.append(runner.CohortInputs(spec,bundle,baseline,path,digest,file_metadata(path/"manifest.json")["sha256"]))
    return tuple(values)


class InlineProcess:
    """Run the real worker synchronously to preserve the test's file-access guards."""
    def __init__(self,target,args):
        self.target,self.args=target,args
        self.exitcode=None
    def start(self):
        self.target(*self.args)
        self.exitcode=0
    def join(self):
        pass
    def is_alive(self):
        return False


class InlineContext:
    Process=InlineProcess


def test_interruption_resume_diagnostic_lock_and_source_fingerprint_checks(search_inputs,tmp_path,monkeypatch):
    primary,light=search_inputs
    output=tmp_path/"search"
    original_open,original_read,original_parquet=Path.open,pq.read_table,pq.ParquetFile
    original_trial=runner.run_trial
    original_fit=trials.fit_trial
    training=[]
    def guard(path):
        parts=Path(path).parts
        assert EVALUATION not in parts and "holdout" not in parts
    def read(path,*args,**kwargs):
        guard(path)
        if Path(path)==light.bundle/"prepared/development/sales.parquet" and kwargs.get("filters"):
            assert (output/"selected.json").exists()
        return original_read(path,*args,**kwargs)
    def open_path(path,*args,**kwargs):
        guard(path);return original_open(path,*args,**kwargs)
    def parquet(path,*args,**kwargs):
        guard(path);return original_parquet(path,*args,**kwargs)
    def fit(root,spec,candidate,*args):
        training.append((spec.name,candidate.trial_id))
        return original_fit(root,spec,candidate,*args)
    def interrupt(*args,**kwargs):
        if len(training)==1:
            raise KeyboardInterrupt
        return original_trial(*args,**kwargs)
    monkeypatch.setattr(Path,"open",open_path)
    monkeypatch.setattr(pq,"read_table",read)
    monkeypatch.setattr(pq,"ParquetFile",parquet)
    monkeypatch.setattr(trials.multiprocessing,"get_context",lambda _:InlineContext())
    monkeypatch.setattr(trials,"fit_trial",fit)
    monkeypatch.setattr(runner,"run_trial",interrupt)
    with pytest.raises(KeyboardInterrupt):
        runner.run_search(primary,light,output,count=2,threads=1)
    assert len(training)==1 and not (output/"selected.json").exists()
    assert trials.read_json(output/"execution.json")["status"]=="interrupted"
    first=output/"trials"/training[0][1]
    before={p.name:file_metadata(p) for p in first.iterdir()}
    orphan=output/"work"/"orphaned-incomplete"
    orphan.mkdir()
    (orphan/"partial.txt").write_text("partial")
    monkeypatch.setattr(runner,"run_trial",original_trial)
    chosen=runner.run_search(primary,light,output,count=2,threads=1)
    assert len(training)==3 and training[-1]==("lightweight",chosen["trial_id"])
    assert before=={p.name:file_metadata(p) for p in first.iterdir()}
    status=trials.read_json(output/"execution.json")
    assert status["skipped_complete"]==1 and status["completed_this_run"]==1
    assert status["diagnostic_status"]=="complete"
    summary=output/"summary"
    hashes={p.name:file_metadata(p) for p in summary.iterdir()}
    assert runner.run_search(primary,light,output,count=2,threads=1)==chosen and len(training)==3
    assert hashes=={p.name:file_metadata(p) for p in summary.iterdir()}
    assert trials.read_json(output/"execution.json")["skipped_complete"]==2
    with pytest.raises(DatasetError,match="incompatible"):
        runner.run_search(replace(primary,spec=replace(primary.spec,manifest_sha256="0"*64)),light,output,count=2,threads=1)
    with pytest.raises(DatasetError,match="cohort roles"):
        runner.run_search(light,primary,output,count=2,threads=1)
    unexpected=output/"trials"/"another-search-trial"
    unexpected.mkdir()
    with pytest.raises(DatasetError,match="incompatible trial directory"):
        runner.run_search(primary,light,output,count=2,threads=1)
    unexpected.rmdir()
    # Tampering a completed trial prevents reuse rather than silently retraining it.
    (first/"predictions.parquet").write_bytes(b"synthetic corruption")
    with pytest.raises(DatasetError,match="fingerprint"):
        runner.run_search(primary,light,output,count=2,threads=1)


def test_failed_trial_status_and_clean_skip(synthetic_experiments,tmp_path,monkeypatch):
    bundle,_,spec,_=synthetic_experiments
    source=load_frozen_cohort(bundle,spec)
    labels=trials.scoring_labels(source)
    output=tmp_path/"failed-search"
    output.mkdir()
    candidate=generate_candidates(1,threads=1)[0]
    monkeypatch.setattr(trials.multiprocessing,"get_context",lambda _:InlineContext())
    def fail(*args,**kwargs):
        raise ValueError("synthetic failed trial")
    monkeypatch.setattr(trials,"fit_trial",fail)
    assert trials.run_trial(output,source,candidate,"search-hash",labels)==("failed",None)
    assert not (output/"trials"/candidate.trial_id).exists()
    failure=output/"failures"/f"{candidate.trial_id}.json"
    assert trials.read_json(failure)["error_type"]=="ValueError"
    prior=file_metadata(failure)
    assert trials.run_trial(output,source,candidate,"search-hash",labels)==("failed_skipped",None)
    assert file_metadata(failure)==prior
    with pytest.raises(DatasetError,match="Incompatible"):
        trials.run_trial(output,source,candidate,"different-hash",labels)


def test_interrupt_live_worker_discards_unpublished_trial(synthetic_experiments,tmp_path,monkeypatch):
    bundle,_,spec,_=synthetic_experiments
    source=load_frozen_cohort(bundle,spec)
    output=tmp_path/"interrupted-worker"
    output.mkdir()
    candidate=generate_candidates(1,threads=1)[0]
    state={"terminated":False,"joins":0}
    class InterruptedProcess:
        def __init__(self,target,args):
            self.staged=args[-1]
        def start(self):
            (self.staged/"partial-model.txt").write_text("incomplete")
        def join(self):
            state["joins"]+=1
            if state["joins"]==1:
                raise KeyboardInterrupt
        def is_alive(self):
            return not state["terminated"]
        def terminate(self):
            state["terminated"]=True
    class InterruptedContext:
        Process=InterruptedProcess
    monkeypatch.setattr(trials.multiprocessing,"get_context",lambda _:InterruptedContext())
    with pytest.raises(KeyboardInterrupt):
        trials.run_trial(output,source,candidate,"search-hash",trials.scoring_labels(source))
    assert state=={"terminated":True,"joins":2}
    assert not (output/"trials").exists() and not (output/"failures").exists()
    assert not list((output/"work").iterdir())
