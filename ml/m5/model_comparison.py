"""Verify and diagnose the immutable six-model development benchmarks."""

import argparse
import json
import resource
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from ml.m5.backtest import DEFAULT_HORIZON, EVALUATION_METRICS, STATIC_COLUMNS, TARGET_COLUMNS, check_keys
from ml.m5.baseline_evaluation import COHORTS, FrozenCohort, load_frozen_cohort, verify_bundle_files
from ml.m5.comparison import (MODELS, DIRECT, RECURSIVE, GROUP_RULES, BOOTSTRAP_SEED, BOOTSTRAP_REPLICATES,
                              TIE_TOLERANCE, aligned_predictions, read_source_labels, history_statistics, grouped_metrics,
                              rankings, series_diagnostics, paired_diagnostics)
from ml.m5.comparison_control import run_control
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.evaluation import metric_tables
from ml.m5.lightgbm_evaluation import BASELINE_REFERENCES, BASELINE_VERSIONS, verified_baseline_manifest
from ml.m5.pipeline import tree_files
from ml.m5.preprocess import publish_result
from ml.m5.recursive_evaluation import DIRECT_REFERENCES, verified_direct_manifest, horizon_group_metrics


DEFAULT_OUTPUT = Path("ml/artifacts/m5-model-comparison")
RECURSIVE_REFERENCES = {
    "lightweight": "88be902a8a43288060d1094f208b72e6e88573d1b8b67b231f7cc88889c80888",
    "diverse": "83f9b59900fa15124f44b13ed8e27506dc072894f8ed7a82e61b94ee240ea632",
}
VARIABLE_FILES = {"execution.json", "inference-cost.png"}


def verify_recursive_manifest(path: Path, spec: FrozenCohort, hashes: dict[str, str]) -> dict:
    try:
        files = tree_files(path)
        if file_metadata(path / "manifest.json")["sha256"] != hashes["recursive"]:
            raise DatasetError("Recursive reference manifest fingerprint differs.")
        manifest = json.loads((path / "manifest.json").read_text())
        lineage = manifest["input"]
        if (lineage["cohort"] != spec.name or lineage["pipeline_manifest_sha256"] != spec.manifest_sha256
                or lineage["baseline_manifest_sha256"] != hashes["baseline"] or lineage["direct_manifest_sha256"] != hashes["direct"]
                or manifest["model"]["name"] != RECURSIVE or manifest["model"]["version"] != MODELS[RECURSIVE]
                or manifest["training_configuration"]["origin_days_for_scoring"] != list(spec.origins)
                or manifest["training_configuration"]["rollout_days"] != DEFAULT_HORIZON
                or manifest["scoring"]["observations"] != spec.series_count * DEFAULT_HORIZON * len(spec.origins)
                or files - {"execution.json"} != set(manifest["artifacts"]) | {"manifest.json"}):
            raise DatasetError("Recursive reference cohort, fold or lineage differs.")
        for name, expected in manifest["artifacts"].items():
            actual = file_metadata(path / name)
            if any(actual[key] != expected[key] for key in ("size_bytes", "sha256")):
                raise DatasetError(f"Recursive reference artifact differs: {name}.")
        return manifest
    except (OSError, KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, DatasetError):
            raise
        raise DatasetError("Cannot verify frozen recursive reference.") from exc


def verify_references(source, paths, hashes) -> dict:
    spec = source.spec
    manifests = {
        "baseline": verified_baseline_manifest(paths["baseline"], spec, hashes["baseline"]),
        "direct": verified_direct_manifest(paths["direct"], spec, hashes["baseline"], hashes["direct"]),
        "recursive": verify_recursive_manifest(paths["recursive"], spec, hashes),
    }
    for name, manifest in manifests.items():
        expected_folds = [fold.manifest_entry() for fold in source.folds]
        entries = manifest["folds"] if name == "baseline" else manifest["fold_training"]
        if (manifest["input"]["cohort_selection"] != source.manifest["cohort"]
                or manifest["input"]["artifact_fingerprints"] != source.manifest["artifacts"]
                or len(entries) != len(expected_folds)
                or any({key: row.get(key) for key in expected} != expected
                       for row, expected in zip(entries, expected_folds, strict=True))):
            raise DatasetError("Reference cohort selection or fold definitions differ.")
    if (manifests["direct"]["input"]["baseline_artifact_fingerprints"] != manifests["baseline"]["artifacts"]
            or manifests["recursive"]["input"]["baseline_artifact_fingerprints"] != manifests["baseline"]["artifacts"]
            or manifests["recursive"]["input"]["direct_artifact_fingerprints"] != manifests["direct"]["artifacts"]):
        raise DatasetError("Reference artifact lineage differs.")
    return manifests


def origin_diagnostics(source) -> pd.DataFrame:
    rows = []
    for fold in source.folds:
        history = pq.read_table(source.path, columns=[*TARGET_COLUMNS, *STATIC_COLUMNS], filters=[("date", "<=", fold.origin)])
        check_keys(history, fold)
        for index, series in enumerate(fold.series_rows):
            group = history.slice(index * fold.origin_day, fold.origin_day)
            identity = {name: group[name][0].as_py() for name in STATIC_COLUMNS}
            if any(value is None or group[name].to_pylist() != [value] * fold.origin_day for name, value in identity.items()):
                raise DatasetError("Inconsistent static origin metadata.")
            rows.append({"cohort": source.spec.name, "fold_id": fold.fold_id, "forecast_origin": fold.origin,
                         "series_id": series.series_id, **identity, **history_statistics(group["units_sold"].to_numpy())})
    return pd.DataFrame(rows)


def reference_predictions(source, paths) -> pa.Table:
    labels = {fold.fold_id: read_source_labels(source, fold) for fold in source.folds}
    parts = []
    for key, versions in (("baseline", BASELINE_VERSIONS), ("direct", {DIRECT: MODELS[DIRECT]}), ("recursive", {RECURSIVE: MODELS[RECURSIVE]})):
        parts.append(aligned_predictions(pq.read_table(paths[key] / "predictions.parquet"), source.folds, labels, source.spec.name, versions))
    return pa.concat_tables(parts)


def verify_metric_tables(tables, paths):
    for key, models in (("baseline", list(BASELINE_VERSIONS)), ("direct", [*BASELINE_VERSIONS, DIRECT]), ("recursive", list(MODELS))):
        names = ["aggregate_metrics", "fold_metrics", "horizon_metrics", "series_metrics"]
        if key == "recursive":
            names.append("horizon_group_metrics")
        for name in names:
            previous = pd.read_csv(paths[key] / f"{name}.csv", dtype={"model_version": str})
            actual = tables[name][tables[name].model.isin(models)].reset_index(drop=True)
            try:
                pd.testing.assert_frame_equal(previous, actual, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
            except AssertionError as exc:
                raise DatasetError(f"Recomputed {name} differs from {key} reference.") from exc


def analyze(scored, diagnostics):
    tables = metric_tables(scored) | {"horizon_group_metrics": horizon_group_metrics(scored)}
    frame = scored.to_pandas().merge(diagnostics, on=["cohort", "fold_id", "series_id", "forecast_origin"],
                                     validate="many_to_one", how="left", indicator=True)
    if not frame["_merge"].eq("both").all():
        raise DatasetError("Forecast diagnostics do not match origin identities.")
    tables["history_diagnostics"] = diagnostics
    tables["aggregate_rankings"] = rankings(tables["aggregate_metrics"])
    tables["fold_rankings"] = rankings(tables["fold_metrics"], ("fold_id",))
    tables["series_fold_metrics"] = grouped_metrics(frame, ("series_id", "fold_id"))
    tables["series_rankings"] = series_diagnostics(tables["series_fold_metrics"], rankings(tables["series_metrics"], ("series_id",)))
    for column in ("store_id", "category_id", "department_id", "demand_group"):
        name = column if column == "demand_group" else column.removesuffix("_id")
        tables[f"{name}_metrics"] = grouped_metrics(frame, (column,))
    ranks = tables["series_rankings"]
    tables["series_win_counts"] = pd.DataFrame([
        {"cohort": group.cohort.iloc[0], "model": model, "model_version": MODELS[model],
         "series_count": len(group), **{f"{metric}_wins": int(group[f"{metric}_rank"].eq(1).sum()) for metric in ("mae", "rmse", "wape")}}
        for model, group in ranks.groupby("model", sort=True)
    ])
    tables.update(paired_diagnostics(frame))
    return tables


def resource_rows(paths, manifests):
    rows = []
    for key, name in (("baseline", "four_baselines_combined"), ("direct", DIRECT), ("recursive", RECURSIVE)):
        path = paths[key] / "execution.json"
        elapsed = json.loads(path.read_text())
        model_files = [item for name, item in manifests[key]["artifacts"].items() if name.endswith(".txt")]
        rows.append({"model": name, "source_execution_sha256": file_metadata(path)["sha256"],
                     "elapsed_seconds": elapsed["elapsed_seconds"], "peak_process_rss_mib": elapsed["peak_process_rss_mib"],
                     "training_seconds": elapsed.get("training_seconds"), "inference_seconds": elapsed.get("inference_seconds"),
                     "native_model_bytes": sum(item["size_bytes"] for item in model_files),
                     "deterministic_output_bytes": elapsed["deterministic_output_bytes"],
                     "forecast_horizon": DEFAULT_HORIZON, "additional_training_dependencies": 0 if key == "baseline" else 3})
    return rows


def fairness_manifest(manifests):
    return {key: {"model": manifests[key]["model"], "feature_schema": manifests[key]["feature_schema"],
                  "training_configuration": manifests[key]["training_configuration"],
                  "fold_training": [{k: row[k] for k in ("fold_id", "training_examples", "first_example_origin_day",
                                                         "last_example_origin_day", "latest_training_label_day")} for row in manifests[key]["fold_training"]]}
            for key in ("direct", "recursive")}


def run_comparison(root: Path, paths: dict[str, Path], output: Path, spec: FrozenCohort, *,
                   hashes: dict[str, str] | None = None, matched: bool = False) -> dict:
    started = datetime.now(UTC)
    timer = time.perf_counter()
    root, output = root.resolve(), output.resolve()
    paths = {key: value.resolve() for key, value in paths.items()}
    repo = Path(__file__).resolve().parents[2]
    protected = (root, *paths.values(), repo / "data/raw", repo / "data/processed", repo / "data/reports",
                 *(repo / "ml/artifacts" / name for name in ("m5-baselines", "m5-lightgbm", "m5-lightgbm-recursive")))
    if any(output.is_relative_to(path) or path.is_relative_to(output) for path in protected):
        raise DatasetError("Comparison output must be separate from all frozen sources.")
    if output.exists() and (not output.is_dir() or not (output / "manifest.json").is_file()):
        raise DatasetError("Incomplete comparison output exists; choose a new directory.")
    if matched and spec.name != "lightweight":
        raise DatasetError("The supplemental matched diagnostic is restricted to lightweight.")
    if hashes is None:
        hashes = {"baseline": BASELINE_REFERENCES[spec.name], "direct": DIRECT_REFERENCES[spec.name],
                  "recursive": RECURSIVE_REFERENCES[spec.name]}
    source = load_frozen_cohort(root, spec)
    manifests = verify_references(source, paths, hashes)
    diagnostics = origin_diagnostics(source)
    scored = reference_predictions(source, paths)
    tables = analyze(scored, diagnostics)
    verify_metric_tables(tables, paths)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".m5-comparison-", dir=output.parent) as temporary:
        staged = Path(temporary) / "comparison"
        staged.mkdir()
        for name, frame in tables.items():
            frame.to_csv(staged / f"{name}.csv", index=False, float_format="%.17g", lineterminator="\n")
        from ml.m5.comparison_charts import comparison_charts, resource_chart
        import matplotlib
        comparison_charts(tables, staged, spec.name, [fold.origin.isoformat() for fold in source.folds])
        control, control_timings = None, []
        if matched:
            control, control_timings = run_control(source, manifests["direct"], scored.filter(pc.equal(scored["model"], DIRECT)), staged)
        from ml.m5.comparison_report import write_report
        write_report(tables, control, staged, spec.name, [fold.origin.isoformat() for fold in source.folds],
                     spec.series_count * DEFAULT_HORIZON * len(source.folds))
        verify_bundle_files(root, spec, source.manifest)
        verify_references(source, paths, hashes)
        artifacts = {name: {"path": name, **file_metadata(staged / name)} for name in sorted(tree_files(staged))}
        manifest = {"schema_version": 1, "experiment_version": "m5-model-comparison-v1",
                    "scope": "development-only observed-sales diagnostics; cohorts analyzed independently",
                    "input": {"cohort": spec.name, "pipeline_manifest_sha256": spec.manifest_sha256,
                              "cohort_selection": source.manifest["cohort"], "experiment_manifest_sha256": hashes},
                    "folds": [fold.manifest_entry() for fold in source.folds], "models": MODELS,
                    "predictions_per_model": spec.series_count * DEFAULT_HORIZON * len(source.folds),
                    "metrics": {name: EVALUATION_METRICS[name] for name in ("MAE", "RMSE", "WAPE", "bias")},
                    "analysis": {"rank_criteria": "ascending MAE, RMSE, WAPE separately; ties share minimum rank; signed bias unranked",
                                 "pair_direction": "candidate minus reference", "pair_tie_tolerance": TIE_TOLERANCE,
                                 "bootstrap": {"seed": BOOTSTRAP_SEED, "replicates": BOOTSTRAP_REPLICATES,
                                               "unit": "item identifier, retaining all store series, dates and folds",
                                               "interval": "descriptive 2.5/97.5 percentile, conditional on observed origins; shared shocks not modeled"},
                                 "high_error_flag": "MAE >= model-specific series 90th percentile",
                                 "consistent_bias": "same nonzero sign in each fold (tolerance 1e-12)",
                                 "horizon_groups": ["1-7", "8-14", "15-21", "22-28"], "demand_groups": GROUP_RULES},
                    "strategy_fairness": fairness_manifest(manifests), "supplemental_matched": control,
                    "environment": {"numpy": np.__version__, "pandas": pd.__version__, "pyarrow": pa.__version__, "matplotlib": matplotlib.__version__},
                    "variable_outputs": sorted(VARIABLE_FILES), "artifacts": artifacts}
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
        if output.exists() and tree_files(output) - VARIABLE_FILES != tree_files(staged):
            raise DatasetError("Existing comparison artifacts are missing or unexpected.")
        publish_result(staged, output, manifest)
        rows = resource_rows(paths, manifests)
        variable = Path(temporary) / "telemetry"
        variable.mkdir()
        resource_chart(rows, tables["aggregate_metrics"], variable, spec.name)
        execution = {"started_at_utc": started.isoformat(), "completed_at_utc": datetime.now(UTC).isoformat(),
                     "elapsed_seconds": time.perf_counter() - timer,
                     "peak_process_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 1024),
                     "deterministic_output_bytes": sum(p["size_bytes"] for p in artifacts.values()) + (output/"manifest.json").stat().st_size,
                     "reference_resources": rows, "matched_fold_timings": control_timings,
                     "inference_cost_chart": file_metadata(variable/"inference-cost.png"),
                     "timing_scope": "prior baseline total includes all four methods and reporting; direct inference excludes matrix construction; recursive includes feedback feature recalculation"}
        (variable / "execution.json").write_text(json.dumps(execution, indent=2, allow_nan=False) + "\n")
        for name in VARIABLE_FILES:
            (variable / name).replace(output / name)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", choices=tuple(COHORTS), default="lightweight")
    parser.add_argument("--bundle-dir", type=Path)
    parser.add_argument("--baseline-dir", type=Path)
    parser.add_argument("--direct-dir", type=Path)
    parser.add_argument("--recursive-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--matched", action="store_true", help="Run the supplemental matched-origin lightweight diagnostic.")
    args = parser.parse_args()
    cohort = args.cohort
    paths = {"baseline": args.baseline_dir or Path(f"ml/artifacts/m5-baselines/{cohort}"),
             "direct": args.direct_dir or Path(f"ml/artifacts/m5-lightgbm/{cohort}"),
             "recursive": args.recursive_dir or Path(f"ml/artifacts/m5-lightgbm-recursive/{cohort}")}
    root = args.bundle_dir or Path(f"data/processed/m5-pipeline-{cohort}")
    output = args.output_dir or DEFAULT_OUTPUT / (f"{cohort}-matched" if args.matched else cohort)
    try:
        manifest = run_comparison(root, paths, output, COHORTS[cohort], matched=args.matched)
    except (DatasetError, OSError, pa.ArrowException) as exc:
        parser.exit(2, f"Comparison rejected: {exc}\n")
    print(f"{cohort}: {manifest['predictions_per_model']:,} aligned predictions per method; results: {output}")


if __name__ == "__main__":
    main()
