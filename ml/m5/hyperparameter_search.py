"""Resumable, bounded direct-LightGBM development-fold optimization."""

import argparse
import fcntl
import json
import signal
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from ml.m5.backtest import DEFAULT_HORIZON, EVALUATION_METRICS
from ml.m5.baseline_evaluation import COHORTS, FrozenCohort, MODEL_VERSIONS, load_frozen_cohort, verify_bundle_files
from ml.m5.comparison import aligned_predictions
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.direct import feature_contract
from ml.m5.evaluation import metric_tables
from ml.m5.lightgbm_evaluation import BASELINE_REFERENCES, MODEL as DIRECT, MODEL_VERSION as DIRECT_VERSION, verified_baseline_manifest
from ml.m5.pipeline import tree_files
from ml.m5.preprocess import publish_result
from ml.m5.recursive_evaluation import DIRECT_REFERENCES, verified_direct_manifest, horizon_group_metrics
from ml.m5.search import Candidate, DEFAULT_BUDGET, SEARCH_SEED, SPACE, generate_candidates, select_candidate
from ml.m5.search_trials import MODEL, METRIC_FILES, read_json, write_json, rss_mib, run_trial, scoring_labels


DEFAULT_OUTPUT = Path("ml/artifacts/m5-hyperparameter-search/direct-v1")
REFERENCE_MODELS = ("moving_average_7", "moving_average_28", DIRECT)


@dataclass(frozen=True)
class CohortInputs:
    spec: FrozenCohort
    bundle: Path
    baseline: Path
    direct: Path
    baseline_hash: str
    direct_hash: str

    def fingerprint(self):
        return {"cohort": self.spec.name, "series_count": self.spec.series_count, "origin_days": list(self.spec.origins),
                "pipeline_manifest_sha256": self.spec.manifest_sha256, "baseline_manifest_sha256": self.baseline_hash,
                "direct_manifest_sha256": self.direct_hash}


def default_inputs(cohort: str) -> CohortInputs:
    return CohortInputs(COHORTS[cohort], Path(f"data/processed/m5-pipeline-{cohort}"),
                        Path(f"ml/artifacts/m5-baselines/{cohort}"), Path(f"ml/artifacts/m5-lightgbm/{cohort}"),
                        BASELINE_REFERENCES[cohort], DIRECT_REFERENCES[cohort])


def verify_inputs(inputs: CohortInputs):
    source = load_frozen_cohort(inputs.bundle, inputs.spec)
    baseline = verified_baseline_manifest(inputs.baseline, inputs.spec, inputs.baseline_hash)
    direct = verified_direct_manifest(inputs.direct, inputs.spec, inputs.baseline_hash, inputs.direct_hash)
    for manifest, folds in ((baseline, baseline["folds"]), (direct, direct["fold_training"])):
        if (manifest["input"]["cohort_selection"] != source.manifest["cohort"]
                or manifest["input"]["artifact_fingerprints"] != source.manifest["artifacts"]
                or len(folds) != len(source.folds)
                or any(any(row.get(k) != v for k,v in fold.manifest_entry().items())
                       for row,fold in zip(folds,source.folds,strict=True))):
            raise DatasetError("Frozen reference lineage or fold configuration differs.")
    if direct["input"]["baseline_artifact_fingerprints"] != baseline["artifacts"]:
        raise DatasetError("Frozen direct baseline artifact lineage differs.")
    if direct["feature_schema"] != feature_contract():
        raise DatasetError("Search feature contract differs from the frozen direct model.")
    return source, direct


def references(inputs, source, labels):
    baseline = aligned_predictions(pq.read_table(inputs.baseline/"predictions.parquet"),source.folds,labels,
                                   source.spec.name,MODEL_VERSIONS)
    direct = aligned_predictions(pq.read_table(inputs.direct/"predictions.parquet"),source.folds,labels,
                                 source.spec.name,{DIRECT:DIRECT_VERSION})
    combined = pa.concat_tables([baseline,direct])
    for name, frame in metric_tables(combined).items():
        previous = pd.read_csv(inputs.direct/f"{name}.csv",dtype={"model_version":str})
        try:
            pd.testing.assert_frame_equal(previous,frame,check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-12)
        except AssertionError as exc:
            raise DatasetError("Frozen reference metrics differ.") from exc
    return combined.filter(pc.is_in(combined["model"],value_set=pa.array(REFERENCE_MODELS)))


def search_plan(primary, diagnostic, candidates, search_seed):
    return {"schema_version":1,"experiment_version":"m5-direct-search-v1",
            "scope":"development-search optimization; lightweight diagnostic only after selection",
            "search_seed":search_seed,"trial_budget":len(candidates),"space":{name:list(values) for name,values in SPACE.items()},
            "sampling":"seeded discrete random choices; reject invalid depth/leaves combinations and duplicate IDs; frozen control first",
            "objective":"pooled MAE across the three diverse development folds; exact ties by ascending trial ID",
            "forecast_horizon_days":DEFAULT_HORIZON,"validation_early_stopping":False,
            "feature_schema":feature_contract(),"missing_policy":"native NaN; no imputation; unchanged training-only category encoder",
            "metrics":{name:EVALUATION_METRICS[name] for name in ("MAE","RMSE","WAPE","bias")},
            "primary":primary.fingerprint(),"diagnostic":diagnostic.fingerprint(),
            "candidates":[{"trial_id":candidate.trial_id,"control":index==0,"configuration":asdict(candidate)}
                          for index,candidate in enumerate(candidates)],
            "environment":{"python":python_version(),**{package:version(package) for package in ("lightgbm","numpy","pandas","pyarrow","scipy","narwhals","matplotlib")}}}


def initialize_plan(output, plan):
    path=output/"search.json"
    if path.exists():
        if read_json(path)!=plan:
            raise DatasetError("Existing search configuration or source manifests are incompatible. Choose a new output directory.")
    else:
        if any(p.name!=".lock" for p in output.iterdir()):
            raise DatasetError("Unexpected existing search files without a search manifest.")
        write_json(path,plan)
    expected = {entry["trial_id"] for entry in plan["candidates"]}
    trial_root = output / "trials"
    if trial_root.exists() and (not trial_root.is_dir() or trial_root.is_symlink()
            or any(p.name not in expected or not p.is_dir() or p.is_symlink() for p in trial_root.iterdir())):
        raise DatasetError("Unexpected or incompatible trial directory in search output.")
    failure_root = output / "failures"
    if failure_root.exists() and (not failure_root.is_dir() or failure_root.is_symlink()
            or any(p.name not in {f"{trial}.json" for trial in expected} | {"lightweight.json"}
                   or not p.is_file() or p.is_symlink() for p in failure_root.iterdir())):
        raise DatasetError("Unexpected or incompatible failure record in search output.")
    return file_metadata(path)["sha256"]



def verify_training_design(manifest, frozen_direct):
    """Compare the training sample contract with the original fixed direct model."""
    for actual, previous in zip(manifest["fold_training"], frozen_direct["fold_training"], strict=True):
        for key in ("training_examples", "training_origin_blocks", "first_example_origin_day", "last_example_origin_day",
                    "latest_training_label_day", "skipped_missing_label_windows", "category_vocabulary"):
            if actual[key] != previous[key]:
                raise DatasetError("Search trial changed the frozen training-example design.")

def summary_row(candidate, result, index):
    common={"trial_id":candidate.trial_id,"trial_order":index+1,"control":index==0,**asdict(candidate)}
    if result is None:
        return common | {"status":"failed"}
    manifest,tables,_,_=result
    metric=tables["aggregate_metrics"].iloc[0].to_dict()
    return common | {"status":"complete", **{k:v for k,v in metric.items() if k not in ("cohort","model","model_version")},
                     "trees":sum(row["trees"] for row in manifest["fold_training"]),
                     "total_leaves":sum(row["total_leaves"] for row in manifest["fold_training"]),
                     "native_model_bytes":sum(row["native_model_bytes"] for row in manifest["fold_training"]),
                     "clipped_negative_predictions":sum(row["clipped_negative_predictions"] for row in manifest["fold_training"])}


def lock_selection(output, table, search_hash):
    best=select_candidate(table)
    value={"search_manifest_sha256":search_hash,"trial_id":best.trial_id,"pooled_diverse_mae":float(best.mae),
           "objective":"pooled diverse development MAE","selection_status":"development search candidate only"}
    path=output/"selected.json"
    if path.exists():
        if read_json(path)!=value:
            raise DatasetError("Previously locked development candidate differs.")
    else:
        write_json(path,value)
    return value


def publish_summary(output, table, results, diagnostic_result, primary_refs, diagnostic_refs, selection, search_hash):
    best=selection["trial_id"]
    completed=table[table.status.eq("complete")].sort_values(["mae","trial_id"]).reset_index(drop=True)
    ranked=completed.assign(mae_rank=np.arange(1,len(completed)+1))
    combined=pa.concat_tables([primary_refs,results[best][2],diagnostic_refs,diagnostic_result[2]])
    comparison=metric_tables(combined) | {"horizon_group_metrics":horizon_group_metrics(combined)}
    deltas=[]
    for cohort, frame in comparison["aggregate_metrics"].groupby("cohort",sort=True):
        tuned=frame[frame.model.eq(MODEL)].iloc[0]
        for ref in REFERENCE_MODELS:
            old=frame[frame.model.eq(ref)].iloc[0]
            deltas.append({"cohort":cohort,"reference":ref,"trial_id":best,"reference_mae":old.mae,
                           "candidate_mae":tuned.mae,"mae_delta":tuned.mae-old.mae,
                           "relative_mae_change":(tuned.mae-old.mae)/old.mae if old.mae else None,
                           **{f"{metric}_delta":tuned[metric]-old[metric] for metric in ("rmse","wape","bias")}})
    with tempfile.TemporaryDirectory(prefix="summary-",dir=output/"work") as temp:
        staged=Path(temp)
        table.to_csv(staged/"trials.csv",index=False,float_format="%.17g",lineterminator="\n")
        ranked.to_csv(staged/"rankings.csv",index=False,float_format="%.17g",lineterminator="\n")
        for name in METRIC_FILES:
            pd.concat([result[1][name] for result in results.values()],ignore_index=True).to_csv(
                staged/f"trial_{name}.csv",index=False,float_format="%.17g",lineterminator="\n")
            comparison[name].to_csv(staged/f"comparison_{name}.csv",index=False,float_format="%.17g",lineterminator="\n")
        pd.DataFrame(deltas).to_csv(staged/"comparison_deltas.csv",index=False,float_format="%.17g",lineterminator="\n")
        from ml.m5.search_charts import save_charts, write_report
        save_charts(staged,ranked,results,comparison,best)
        write_report(staged,table,ranked,comparison,selection)
        artifacts={name:{"path":name,**file_metadata(staged/name)} for name in sorted(tree_files(staged))}
        manifest={"search_manifest_sha256":search_hash,"selection":selection,"completed_trials":len(results),
                  "failed_trials":len(table)-len(results),
                  "trial_manifest_sha256":{trial:file_metadata(output/"trials"/trial/"manifest.json")["sha256"] for trial in results},
                  "diagnostic_manifest_sha256":file_metadata(output/"lightweight"/"manifest.json")["sha256"],
                  "artifacts":artifacts}
        write_json(staged/"manifest.json",manifest)
        target=output/"summary"
        if target.exists() and tree_files(target)!=tree_files(staged):
            raise DatasetError("Existing summary artifacts differ.")
        publish_result(staged,target,manifest)
    return ranked,comparison


def record_session(output, session, results, diagnostic_result, started, run_id):
    rows=[]
    for trial_id,result in results.items():
        row=result[3]
        rows.append({"cohort":"diverse","trial_id":trial_id,**{key:row[key] for key in ("elapsed_seconds","training_seconds","inference_seconds","peak_process_rss_mib","deterministic_output_bytes")}})
    if diagnostic_result is not None:
        row=diagnostic_result[3]
        rows.append({"cohort":"lightweight","trial_id":diagnostic_result[0]["trial_id"],**{key:row[key] for key in ("elapsed_seconds","training_seconds","inference_seconds","peak_process_rss_mib","deterministic_output_bytes")}})
    session.update({"elapsed_seconds":time.perf_counter()-started,"parent_peak_rss_mib":rss_mib(),
                    "maximum_worker_peak_rss_mib":max((row["peak_process_rss_mib"] for row in rows),default=0),
                    "completed_at_utc":datetime.now(UTC).isoformat(),"trial_resources":rows})
    write_json(output/"runs"/f"{run_id}.json",session)
    write_json(output/"execution.json",session)


def run_search(primary: CohortInputs, diagnostic: CohortInputs, output: Path, *,
               count: int=DEFAULT_BUDGET, search_seed: int=SEARCH_SEED, threads: int=2):
    if primary.spec.name!="diverse" or diagnostic.spec.name!="lightweight":
        raise DatasetError("Search and robustness diagnostic cohort roles must remain fixed.")
    output=output.resolve()
    repo=Path(__file__).resolve().parents[2]
    protected=[repo/"data/raw",repo/"data/processed",repo/"data/reports",
               *(repo/"ml/artifacts"/name for name in ("m5-baselines","m5-lightgbm","m5-lightgbm-recursive","m5-model-comparison")),
               *(item.resolve() for inputs in (primary,diagnostic) for item in (inputs.bundle,inputs.baseline,inputs.direct))]
    if any(output.is_relative_to(path) or path.is_relative_to(output) for path in protected):
        raise DatasetError("Search output must be separate from frozen source and experiment directories.")
    candidates=generate_candidates(count,search_seed,threads)
    plan=search_plan(primary,diagnostic,candidates,search_seed)
    output.mkdir(parents=True,exist_ok=True)
    with (output/".lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise DatasetError("Another process is operating on this search directory.") from exc
        search_hash=initialize_plan(output,plan)
        started=time.perf_counter()
        run_id=uuid.uuid4().hex
        session={"started_at_utc":datetime.now(UTC).isoformat(),"status":"running","completed_this_run":0,"skipped_complete":0,
                 "failed_this_run":0,"skipped_failed":0,"diagnostic_status":"pending"}
        results={}
        diagnostic_result=None
        try:
            source, frozen_direct=verify_inputs(primary)
            labels=scoring_labels(source)
            primary_refs=references(primary,source,labels)
            rows=[]
            for index,candidate in enumerate(candidates):
                print(f"[{index+1}/{len(candidates)}] {candidate.trial_id}",flush=True)
                status,result=run_trial(output,source,candidate,search_hash,labels)
                session[{"complete":"completed_this_run","skipped":"skipped_complete",
                         "failed":"failed_this_run","failed_skipped":"skipped_failed"}[status]]+=1
                rows.append(summary_row(candidate,result,index))
                if result is not None:
                    results[candidate.trial_id]=result
                    verify_training_design(result[0], frozen_direct)
                    if index==0:
                        expected=primary_refs.filter(pc.equal(primary_refs["model"],DIRECT))
                        order=[("fold_id","ascending"),("series_id","ascending"),("date","ascending")]
                        if not np.array_equal(result[2].sort_by(order)["prediction"].to_numpy(),
                                              expected.sort_by(order)["prediction"].to_numpy()):
                            raise DatasetError("Search control predictions differ from frozen direct model.")
                    print(f"  {status}: MAE {rows[-1]['mae']:.6f}",flush=True)
                else:
                    print(f"  {status}",flush=True)
            table=pd.DataFrame(rows)
            selection=lock_selection(output,table,search_hash)
            selected=next(c for c in candidates if c.trial_id==selection["trial_id"])
            print(f"Locked development candidate {selected.trial_id}, MAE {selection['pooled_diverse_mae']:.6f}",flush=True)
            # The lightweight scoring labels are not decoded until the selected configuration is locked.
            light,light_frozen_direct=verify_inputs(diagnostic)
            light_labels=scoring_labels(light)
            diagnostic_refs=references(diagnostic,light,light_labels)
            status,diagnostic_result=run_trial(output,light,selected,search_hash,light_labels,diagnostic=True)
            session["diagnostic_status"]=status
            if diagnostic_result is None:
                raise DatasetError("Lightweight diagnostic did not complete.")
            verify_training_design(diagnostic_result[0],light_frozen_direct)
            verify_bundle_files(source.root,source.spec,source.manifest)
            verify_bundle_files(light.root,light.spec,light.manifest)
            verify_inputs(primary)
            verify_inputs(diagnostic)
            ranked,comparison=publish_summary(output,table,results,diagnostic_result,primary_refs,diagnostic_refs,selection,search_hash)
            from ml.m5.search_charts import save_resource_chart
            save_resource_chart(output,ranked,results)
            session["status"]="complete"
            return selection
        except KeyboardInterrupt:
            session["status"]="interrupted"
            raise
        except Exception:
            session["status"]="failed"
            raise
        finally:
            record_session(output,session,results,diagnostic_result,started,run_id)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials",type=int,default=DEFAULT_BUDGET)
    parser.add_argument("--seed",type=int,default=SEARCH_SEED)
    parser.add_argument("--threads",type=int,default=2)
    parser.add_argument("--output-dir",type=Path,default=DEFAULT_OUTPUT)
    args=parser.parse_args()
    def terminate(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,terminate)
    try:
        selection=run_search(default_inputs("diverse"),default_inputs("lightweight"),args.output_dir,
                             count=args.trials,search_seed=args.seed,threads=args.threads)
    except KeyboardInterrupt:
        parser.exit(130,"Search interrupted; rerun the same command to resume.\n")
    except (DatasetError,OSError,pa.ArrowException) as exc:
        parser.exit(2,f"Search rejected: {exc}\n")
    print(f"Development candidate {selection['trial_id']}; results: {args.output_dir}")


if __name__=="__main__":
    main()
