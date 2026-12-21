"""Read-only verification of Phase 7 artifacts and consolidated selection evidence."""

from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc

from ml.m5.baseline_evaluation import COHORTS, load_frozen_cohort, verify_bundle_files
from ml.m5.comparison import MODELS, DIRECT, RECURSIVE, grouped_metrics, rankings, series_diagnostics
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.evaluation import metric_tables
from ml.m5.hyperparameter_search import default_inputs, search_plan, verify_training_design
from ml.m5.lightgbm_evaluation import BASELINE_REFERENCES
from ml.m5.model_comparison import (RECURSIVE_REFERENCES, verify_references, reference_predictions,
                                    verify_metric_tables, origin_diagnostics, resource_rows)
from ml.m5.pipeline import tree_files
from ml.m5.recursive_evaluation import DIRECT_REFERENCES, horizon_group_metrics
from ml.m5.search import generate_candidates, select_candidate
from ml.m5.final_inference import FROZEN_CANDIDATE as CANDIDATE
from ml.m5.search_trials import MODEL as OPTIMIZED, verify_trial, scoring_labels, read_json


COMPARISON_HASHES = {
    "lightweight": "76dd9cfe025de43030ddde94814750ab5a7af70532b9f8566a418faddc9ebbf5",
    "diverse": "e1e9af4523961fc3f7443821fc1a307d0e9f643fc00223d41fd17b51ed101403",
}
SEARCH_HASHES = {
    "search.json": "301d914c24347e81c963e8a5f78aabd3ea0b758f79da3ced63d0b99fcff50fe5",
    "selected.json": "1f896617029e45b896762a6389d3830bc58e4e541e7dc9e01c90d9aa989e1b99",
    "summary/manifest.json": "62403a19de7594ec9cbe078373c2483748fad86dd7e436593b1cf30c0259bb94",
}
MA28 = "moving_average_28"
MA7 = "moving_average_7"
ARTIFACT_ROOT = Path("ml/artifacts")
SEARCH_ROOT = ARTIFACT_ROOT / "m5-hyperparameter-search/direct-v1"


def verified_manifest(path: Path, expected_hash: str, variable_files: set[str] = frozenset()) -> dict:
    """Check pinned manifest and every deterministic artifact before reading results."""
    files = tree_files(path)
    if file_metadata(path/"manifest.json")["sha256"] != expected_hash:
        raise DatasetError("Upstream manifest fingerprint differs.")
    manifest = read_json(path/"manifest.json")
    if (files - variable_files != set(manifest["artifacts"]) | {"manifest.json"}
            or not variable_files.issubset(files)):
        raise DatasetError("Upstream artifact coverage differs.")
    for name, expected in manifest["artifacts"].items():
        actual = file_metadata(path/name)
        if expected["path"] != name or any(actual[key] != expected[key] for key in ("sha256","size_bytes")):
            raise DatasetError(f"Upstream artifact fingerprint differs: {name}.")
    return manifest


def assert_metrics(path: Path, tables: dict, names=None):
    for name in names or tables:
        expected = pd.read_csv(path/f"{name}.csv",dtype={"model_version":str})
        try:
            pd.testing.assert_frame_equal(expected,tables[name],check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-12)
        except AssertionError as exc:
            raise DatasetError(f"Prior metric table differs: {name}.") from exc


def audit_search(sources, manifests, scored):
    root = SEARCH_ROOT
    for name, digest in SEARCH_HASHES.items():
        if file_metadata(root/name)["sha256"] != digest:
            raise DatasetError(f"Frozen search fingerprint differs: {name}.")
    plan = read_json(root/"search.json")
    selected = read_json(root/"selected.json")
    summary = verified_manifest(root/"summary", SEARCH_HASHES["summary/manifest.json"])
    candidates = generate_candidates(18,42,2)
    if (plan != search_plan(default_inputs("diverse"),default_inputs("lightweight"),candidates,42)
            or summary["selection"] != selected or summary["completed_trials"] != 18 or summary["failed_trials"] != 0
            or set(summary["trial_manifest_sha256"]) != {c.trial_id for c in candidates}
            or selected["trial_id"] != CANDIDATE.trial_id
            or {p.name for p in (root/"trials").iterdir()} != {c.trial_id for c in candidates}
            or (root/"failures").exists() and any((root/"failures").iterdir())):
        raise DatasetError("Frozen search plan, candidate or trial coverage differs.")
    source = sources["diverse"]
    labels = scoring_labels(source)
    rows, tables_by_trial, best_scored, best_execution = [], [], None, None
    for candidate in candidates:
        path = root/"trials"/candidate.trial_id
        if file_metadata(path/"manifest.json")["sha256"] != summary["trial_manifest_sha256"][candidate.trial_id]:
            raise DatasetError("Frozen trial manifest fingerprint differs.")
        manifest,tables,forecasts,execution = verify_trial(path,source,candidate,SEARCH_HASHES["search.json"],labels)
        verify_training_design(manifest,manifests["diverse"]["direct"])
        rows.append({"status":"complete","trial_id":candidate.trial_id,"mae":float(tables["aggregate_metrics"].iloc[0].mae)})
        tables_by_trial.append(tables)
        if candidate == CANDIDATE:
            best_scored,best_execution = forecasts,execution
        if candidate == candidates[0]:
            original = scored["diverse"].filter(pc.equal(scored["diverse"]["model"],DIRECT))
            order = [("fold_id","ascending"),("series_id","ascending"),("date","ascending")]
            if not np.array_equal(original.sort_by(order)["prediction"].to_numpy(),forecasts.sort_by(order)["prediction"].to_numpy()):
                raise DatasetError("Frozen search control prediction differs.")
    best = select_candidate(pd.DataFrame(rows))
    if best.trial_id != selected["trial_id"] or float(best.mae) != selected["pooled_diverse_mae"]:
        raise DatasetError("Frozen development-search selection differs.")
    for name in tables_by_trial[0]:
        actual = pd.concat([t[name] for t in tables_by_trial],ignore_index=True)
        assert_metrics(root/"summary",{f"trial_{name}":actual})
    light = sources["lightweight"]
    if file_metadata(root/"lightweight/manifest.json")["sha256"] != summary["diagnostic_manifest_sha256"]:
        raise DatasetError("Frozen lightweight diagnostic fingerprint differs.")
    manifest,_,diagnostic,diagnostic_execution = verify_trial(root/"lightweight",light,CANDIDATE,SEARCH_HASHES["search.json"],scoring_labels(light))
    verify_training_design(manifest,manifests["lightweight"]["direct"])
    combined = pa.concat_tables([scored["diverse"],best_scored,scored["lightweight"],diagnostic])
    benchmark = combined.filter(pc.is_in(combined["model"],value_set=pa.array([MA7,MA28,DIRECT,OPTIMIZED])))
    assert_metrics(root/"summary",{f"comparison_{name}":table for name,table in
                   (metric_tables(benchmark) | {"horizon_group_metrics":horizon_group_metrics(benchmark)}).items()})
    return combined, {"diverse":best_execution,"lightweight":diagnostic_execution}


def evidence_tables(combined, diagnostics):
    tables = metric_tables(combined) | {"horizon_group_metrics":horizon_group_metrics(combined)}
    frame = combined.to_pandas().merge(diagnostics,on=["cohort","fold_id","series_id","forecast_origin"],
                                       validate="many_to_one",how="left",indicator=True)
    if not frame["_merge"].eq("both").all():
        raise DatasetError("Evidence diagnostics differ from the frozen origin keys.")
    tables["aggregate_rankings"] = rankings(tables["aggregate_metrics"])
    tables["fold_rankings"] = rankings(tables["fold_metrics"],("fold_id",))
    tables["series_fold_metrics"] = grouped_metrics(frame,("series_id","fold_id"))
    tables["series_rankings"] = series_diagnostics(tables["series_fold_metrics"],rankings(tables["series_metrics"],("series_id",)))
    for column in ("store_id","category_id","department_id","demand_group"):
        tables[f"{column.removesuffix('_id')}_metrics"] = grouped_metrics(frame,(column,))
    tables["history_diagnostics"] = diagnostics
    return tables


def selection_decision(tables) -> dict:
    """A cautious, cohort-wide policy, with no outcome-driven series switching."""
    comparisons = []
    for cohort, frame in tables["aggregate_metrics"].groupby("cohort",sort=True):
        metrics = frame.set_index("model")
        ml, simple = metrics.loc[OPTIMIZED],metrics.loc[MA28]
        fold = tables["fold_metrics"].query("cohort == @cohort").pivot(index="fold_id",columns="model",values="mae")
        series = tables["series_metrics"].query("cohort == @cohort").pivot(index="series_id",columns="model",values="mae")
        comparisons.append({"cohort":cohort,"candidate_mae":float(ml.mae),"ma28_mae":float(simple.mae),
                            "candidate_bias":float(ml.bias),"ma28_bias":float(simple.bias),
                            "fold_wins":int((fold[OPTIMIZED]<fold[MA28]).sum()),"fold_count":len(fold),
                            "series_wins":int((series[OPTIMIZED]<series[MA28]-1e-12).sum()),"series_count":len(series),
                            "candidate_rmse":float(ml.rmse),"ma28_rmse":float(simple.rmse)})
    # Require broad pooled and fold improvement plus no larger magnitude of bias before
    # elevating the fitted model, even provisionally. Evidence remains selection-biased.
    consistent = all(r["candidate_mae"]<r["ma28_mae"] and r["fold_wins"]>=2
                     and abs(r["candidate_bias"])<=abs(r["ma28_bias"]) for r in comparisons)
    return {"status":"provisional development champion/challenger","champion":OPTIMIZED if consistent else MA28,
            "challenger":MA28 if consistent else OPTIMIZED,"ml_candidate":OPTIMIZED,
            "selected_trial_id":CANDIDATE.trial_id,"selected_configuration":asdict(CANDIDATE),
            "policy":"require lower pooled MAE, at least two of three fold wins, and no larger absolute bias in both cohorts before elevating ML; mixed or selection-biased evidence favors simple benchmark",
            "comparisons":comparisons,"reference_benchmark":MA7,
            "fallback_policy":"origin-only complete trailing 28 days; no validation-optimized per-series switching",
            "limitations":["searched-fold selection bias","two small nonrepresentative cohorts with shared dates and one common item",
                           "observed sales only","no independent final evaluation","noncommercial M5 research-use restrictions"]}


def run_audit():
    sources, manifests, scored, histories, resources, provenance = {}, {}, {}, [], [], {}
    for cohort,spec in COHORTS.items():
        source=load_frozen_cohort(Path(f"data/processed/m5-pipeline-{cohort}"),spec)
        paths={"baseline":ARTIFACT_ROOT/f"m5-baselines/{cohort}","direct":ARTIFACT_ROOT/f"m5-lightgbm/{cohort}",
               "recursive":ARTIFACT_ROOT/f"m5-lightgbm-recursive/{cohort}"}
        hashes={"baseline":BASELINE_REFERENCES[cohort],"direct":DIRECT_REFERENCES[cohort],"recursive":RECURSIVE_REFERENCES[cohort]}
        refs=verify_references(source,paths,hashes)
        forecasts=reference_predictions(source,paths)
        tables=metric_tables(forecasts) | {"horizon_group_metrics":horizon_group_metrics(forecasts)}
        verify_metric_tables(tables,paths)
        comp=ARTIFACT_ROOT/"m5-model-comparison"/("lightweight-matched" if cohort=="lightweight" else cohort)
        comparison=verified_manifest(comp,COMPARISON_HASHES[cohort],{"execution.json","inference-cost.png"})
        if (comparison["input"]["cohort"]!=cohort or comparison["input"]["pipeline_manifest_sha256"]!=spec.manifest_sha256
                or comparison["input"]["experiment_manifest_sha256"]!=hashes
                or comparison["models"]!=MODELS or comparison["predictions_per_model"]!=spec.series_count*84):
            raise DatasetError("Frozen comparison manifest lineage differs.")
        assert_metrics(comp,tables)
        if read_json(comp/"execution.json")["inference_cost_chart"] != file_metadata(comp/"inference-cost.png"):
            raise DatasetError("Frozen comparison timing chart fingerprint differs.")
        sources[cohort],manifests[cohort],scored[cohort]=source,refs,forecasts
        histories.append(origin_diagnostics(source))
        resources.extend({"cohort":cohort,**row} for row in resource_rows(paths,refs))
        provenance[cohort]={"pipeline_manifest_sha256":spec.manifest_sha256,"experiment_manifest_sha256":hashes,
                            "comparison_manifest_sha256":COMPARISON_HASHES[cohort],"folds":[f.manifest_entry() for f in source.folds],
                            "cohort_selection":source.manifest["cohort"]}
    combined,optimized_resources=audit_search(sources,manifests,scored)
    for cohort,execution in optimized_resources.items():
        path=SEARCH_ROOT/("lightweight" if cohort=="lightweight" else f"trials/{CANDIDATE.trial_id}")
        manifest=read_json(path/"manifest.json")
        resources.append({"cohort":cohort,"model":OPTIMIZED,"source_execution_sha256":file_metadata(path/"execution.json")["sha256"],
                          "elapsed_seconds":execution["elapsed_seconds"],"training_seconds":execution["training_seconds"],
                          "inference_seconds":execution["inference_seconds"],"peak_process_rss_mib":execution["peak_process_rss_mib"],
                          "native_model_bytes":sum(row["native_model_bytes"] for row in manifest["fold_training"]),
                          "forecast_horizon":28,"additional_training_dependencies":3})
    tables=evidence_tables(combined,pd.concat(histories,ignore_index=True))
    for source in sources.values():verify_bundle_files(source.root,source.spec,source.manifest)
    return sources["diverse"],tables,selection_decision(tables),{"cohorts":provenance,"search":SEARCH_HASHES},resources
