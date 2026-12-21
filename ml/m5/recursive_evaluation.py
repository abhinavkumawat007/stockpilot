"""Train global one-step LightGBM and compare recursive rollouts to frozen experiments."""

import argparse
import hashlib
import json
import resource
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from platform import python_version

import lightgbm as lgb
import narwhals
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import scipy

from ml.m5.backtest import DEFAULT_HORIZON, EVALUATION_METRICS, FORECAST_KEYS, TARGET_COLUMNS, require_schema, schema_entries
from ml.m5.baseline_evaluation import (COHORTS, FrozenCohort, MODEL_VERSIONS as BASELINE_VERSIONS, load_frozen_cohort,
                                      read_scoring_labels, select_examples, verify_bundle_files)
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.direct import DirectConfig, MIN_ORIGIN_DAYS, read_origin_context
from ml.m5.evaluation import MODEL_COLUMNS, SCORED_SCHEMA, error_metrics, metric_tables, score_fold_predictions
from ml.m5.lightgbm_evaluation import (BASELINE_REFERENCES, MODEL as DIRECT_MODEL, MODEL_VERSION as DIRECT_VERSION,
                                       prediction_records, verified_baseline_manifest)
from ml.m5.pipeline import tree_files
from ml.m5.preprocess import publish_result
from ml.m5.recursive import (FEATURE_NAMES, build_origin_context, build_training_examples, feature_contract,
                             fit_model, forecast_recursive)


EXPERIMENT_VERSION = 1
MODEL = "lightgbm_recursive_28"
MODEL_VERSION = "1"
DEFAULT_OUTPUT = Path("ml/artifacts/m5-lightgbm-recursive")
DIRECT_REFERENCES = {
    "lightweight": "22d99f44f2d593ce8e462831944c7c75e7b33824619961669779938afad7938b",
    "diverse": "bb72575bdf02626506dcab4b6681c4cfc6808a7692e72db0efe9ab2d0031461c",
}


def verified_direct_manifest(path: Path, spec: FrozenCohort, baseline_hash: str, expected_hash: str) -> dict:
    """Verify fingerprints without decoding earlier forecasts during model fitting."""
    try:
        content = (path / "manifest.json").read_bytes()
        if hashlib.sha256(content).hexdigest() != expected_hash:
            raise DatasetError("Direct reference manifest differs from the frozen Phase 7.2 experiment.")
        manifest = json.loads(content)
        if (manifest["input"]["cohort"] != spec.name
                or manifest["input"]["pipeline_manifest_sha256"] != spec.manifest_sha256
                or manifest["input"]["baseline_manifest_sha256"] != baseline_hash
                or manifest["model"]["name"] != DIRECT_MODEL or manifest["model"]["version"] != DIRECT_VERSION
                or manifest["scoring"]["observations"] != spec.series_count * DEFAULT_HORIZON * len(spec.origins)
                or manifest["training_configuration"]["origin_days_for_scoring"] != list(spec.origins)
                or manifest["training_configuration"]["horizon_days"] != DEFAULT_HORIZON
                or tree_files(path) - {"execution.json"} != set(manifest["artifacts"]) | {"manifest.json"}):
            raise DatasetError("Direct reference differs from the fixed cohort or fold contract.")
        for name, expected in manifest["artifacts"].items():
            actual = file_metadata(path / name)
            if any(actual[key] != expected[key] for key in ("sha256", "size_bytes")):
                raise DatasetError(f"Direct reference artifact differs: {name}.")
        return manifest
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, DatasetError):
            raise
        raise DatasetError("Cannot verify the frozen direct experiment.") from exc


def combined_evaluation(scored: pa.Table, baseline_path: Path, direct_path: Path) -> tuple[dict, pa.Table]:
    keys = ("cohort", "fold_id", *FORECAST_KEYS, "units_sold")
    sorting = [(name, "ascending") for name in keys[:-1]]
    expected = scored.select(keys).sort_by(sorting)
    references = [(baseline_path, BASELINE_VERSIONS), (direct_path, {DIRECT_MODEL: DIRECT_VERSION})]
    parts = []
    models = {}
    for path, versions in references:
        table = pq.read_table(path / "predictions.parquet")
        require_schema(table, SCORED_SCHEMA, "Frozen reference predictions")
        if set(table["model"].to_pylist()) != set(versions):
            raise DatasetError("Frozen reference model coverage differs.")
        for name, version in versions.items():
            part = table.filter(pc.equal(table["model"], name))
            if (set(part["model_version"].to_pylist()) != {version}
                    or not part.select(keys).sort_by(sorting).equals(expected)):
                raise DatasetError("Reference and recursive scoring keys or recorded labels differ.")
        parts.append(table)
        models.update(versions)
    combined = pa.concat_tables([*parts, scored])
    tables = metric_tables(combined)
    for name, frame in tables.items():
        for path, versions in [(baseline_path, BASELINE_VERSIONS), (direct_path, models)]:
            previous = pd.read_csv(path / f"{name}.csv", dtype={"model_version": str})
            recomputed = frame[frame.model.isin(versions)].reset_index(drop=True)
            try:
                pd.testing.assert_frame_equal(previous, recomputed, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
            except AssertionError as exc:
                raise DatasetError(f"Recomputed {name} differs from frozen reference.") from exc
    return tables, combined


def horizon_group_metrics(scored: pa.Table) -> pd.DataFrame:
    frame = scored.to_pandas()
    rows = []
    for start in range(1, DEFAULT_HORIZON + 1, 7):
        end = start + 6
        group = frame[frame.horizon_step.between(start, end)]
        for key, values in group.groupby(list(MODEL_COLUMNS), sort=True):
            rows.append(dict(zip(MODEL_COLUMNS, key, strict=True)) | {"horizon_group": f"{start}-{end}"}
                        | error_metrics(values.prediction, values.units_sold))
    return pd.DataFrame(rows)


def strategy_comparison(aggregate: pd.DataFrame, groups: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for label, frame in [("1-28", aggregate), *groups.groupby("horizon_group", sort=False)]:
        direct = frame[frame.model.eq(DIRECT_MODEL)].iloc[0]
        recursive = frame[frame.model.eq(MODEL)].iloc[0]
        for metric in ("mae", "rmse", "wape", "bias"):
            rows.append({"cohort": direct.cohort, "horizon_group": label, "metric": metric,
                         "direct": direct[metric], "recursive": recursive[metric],
                         "delta_recursive_minus_direct": recursive[metric] - direct[metric]})
    return pd.DataFrame(rows)


def train_and_evaluate(root: Path, baseline_path: Path, direct_path: Path, output: Path, spec: FrozenCohort,
                       config: DirectConfig = DirectConfig(), baseline_sha256: str | None = None, direct_sha256: str | None = None) -> dict:
    started = datetime.now(UTC)
    timer = time.perf_counter()
    root, baseline_path, direct_path, output = root.resolve(), baseline_path.resolve(), direct_path.resolve(), output.resolve()
    repo = Path(__file__).resolve().parents[2]
    protected = (root, baseline_path, direct_path, repo / "data/raw", repo / "data/processed",
                 repo / "ml/artifacts/m5-baselines", repo / "ml/artifacts/m5-lightgbm")
    if any(output.is_relative_to(path) or path.is_relative_to(output) for path in protected):
        raise DatasetError("Recursive output must be separate from source and frozen reference directories.")
    if output.exists() and (not output.is_dir() or not (output / "manifest.json").is_file()):
        raise DatasetError("Incomplete LightGBM output exists; choose a new directory.")
    if output.exists():
        tree_files(output)
    source = load_frozen_cohort(root, spec)
    baseline_hash = baseline_sha256 or BASELINE_REFERENCES[spec.name]
    # Verify opaque fingerprints now; decode reference predictions after every fold is forecast.
    baseline_manifest = verified_baseline_manifest(baseline_path, spec, baseline_hash)
    direct_hash = direct_sha256 or DIRECT_REFERENCES[spec.name]
    direct_manifest = verified_direct_manifest(direct_path, spec, baseline_hash, direct_hash)
    output.parent.mkdir(parents=True, exist_ok=True)
    telemetry, fold_records, predictions, importance = [], [], [], []
    examples, histories = [], {}
    with tempfile.TemporaryDirectory(prefix=".m5-recursive-", dir=output.parent) as temporary:
        staged = Path(temporary) / "experiment"
        staged.mkdir()
        for fold in source.folds:
            t0 = time.perf_counter()
            history = read_origin_context(source.path, fold)
            context = build_origin_context(history, fold)
            training = build_training_examples(context, config)
            if not examples:
                examples = select_examples(history.select(TARGET_COLUMNS), fold)
            for example in examples:
                i = next(index for index, row in enumerate(fold.series_rows) if row.series_id == example["series_id"])
                group = history.slice(i * fold.origin_day, fold.origin_day).select(TARGET_COLUMNS)
                histories[(fold.fold_id, example["series_id"])] = group.slice(fold.origin_day - DEFAULT_HORIZON).to_pandas()
            build_seconds = time.perf_counter() - t0
            t0 = time.perf_counter()
            model = fit_model(training, config)
            train_seconds = time.perf_counter() - t0
            t0 = time.perf_counter()
            values, clipped = forecast_recursive(context, training.encoder, model, config)
            inference_seconds = time.perf_counter() - t0
            model_path = staged / f"{fold.fold_id}.txt"
            model.save_model(str(model_path))
            reloaded = lgb.Booster(model_file=str(model_path))
            reloaded_predictions, reloaded_clipped = forecast_recursive(context, training.encoder, reloaded, config)
            if not np.array_equal(values, reloaded_predictions) or clipped != reloaded_clipped:
                raise DatasetError("Native LightGBM reload changed forecast predictions.")
            for name, splits, gain in zip(FEATURE_NAMES, model.feature_importance("split"), model.feature_importance("gain"), strict=True):
                importance.append({"cohort": spec.name, "fold_id": fold.fold_id, "feature": name,
                                   "split_count": int(splits), "gain": float(gain)})
            unscored = prediction_records(values, fold, spec.name, model=MODEL, model_version=MODEL_VERSION)
            # The complete forecast has been produced and verified before labels are read.
            labels = read_scoring_labels(source.path, fold)
            if labels["units_sold"].null_count:
                raise DatasetError("Frozen development scoring targets must be complete.")
            predictions.append(score_fold_predictions(unscored, labels, fold, spec.name, {MODEL: MODEL_VERSION}))
            fold_records.append(fold.manifest_entry() | {
                "training_examples": len(training.labels), "training_origins": training.block_count,
                "first_example_origin_day": int(training.origin_days.min()), "last_example_origin_day": int(training.origin_days.max()),
                "latest_training_label_day": int(training.origin_days.max()) + 1,
                "skipped_missing_next_day_labels": training.skipped_label_windows, "matrix_bytes": training.matrix.nbytes,
                "label_bytes": training.labels.nbytes, "category_vocabulary": training.encoder.manifest_entry(),
                "trained_boosting_rounds": model.current_iteration(), "native_model": model_path.name,
                "clipped_negative_predictions": clipped,
            })
            telemetry.append({"fold_id": fold.fold_id, "training_example_build_seconds": build_seconds,
                              "training_seconds": train_seconds, "inference_seconds": inference_seconds})
            print(f"{spec.name} {fold.fold_id}: trained {len(training.labels):,} examples, forecast {len(values):,} targets", flush=True)
            del training, context, history, model, reloaded
        scored = pa.concat_tables(predictions)
        if scored.num_rows != spec.series_count * DEFAULT_HORIZON * len(source.folds):
            raise DatasetError("LightGBM scoring count differs from the frozen protocol.")
        tables, combined = combined_evaluation(scored, baseline_path, direct_path)
        tables["horizon_group_metrics"] = horizon_group_metrics(combined)
        comparison = strategy_comparison(tables["aggregate_metrics"], tables["horizon_group_metrics"])
        pq.write_table(scored, staged / "predictions.parquet", compression="zstd")
        for name, frame in tables.items():
            frame.to_csv(staged / f"{name}.csv", index=False, float_format="%.17g", lineterminator="\n")
        comparison.to_csv(staged / "strategy_comparison.csv", index=False, float_format="%.17g", lineterminator="\n")
        pd.DataFrame(importance).to_csv(staged / "feature_importance.csv", index=False, float_format="%.17g", lineterminator="\n")
        from ml.m5.recursive_charts import save_comparison_charts
        import matplotlib
        save_comparison_charts(combined, tables, examples, histories, staged, spec.name, DIRECT_MODEL, MODEL)
        verify_bundle_files(root, spec, source.manifest)
        verified_baseline_manifest(baseline_path, spec, baseline_hash)
        verified_direct_manifest(direct_path, spec, baseline_hash, direct_hash)
        artifacts = {name: {"path": name, **file_metadata(staged / name)} for name in sorted(tree_files(staged))}
        manifest = {
            "schema_version": EXPERIMENT_VERSION, "experiment_version": "m5-lightgbm-recursive-v1",
            "scope": "experimental observed-sales development backtests only",
            "input": {"cohort": spec.name, "pipeline_manifest_sha256": spec.manifest_sha256,
                      "cohort_selection": source.manifest["cohort"], "artifact_fingerprints": source.manifest["artifacts"],
                      "baseline_manifest_sha256": baseline_hash, "baseline_artifact_fingerprints": baseline_manifest["artifacts"],
                      "direct_manifest_sha256": direct_hash, "direct_artifact_fingerprints": direct_manifest["artifacts"]},
            "model": {"name": MODEL, "version": MODEL_VERSION, "parameters": config.parameters(),
                      "boosting_rounds": config.boosting_rounds, "validation_early_stopping": False,
                      "output_policy": "clip finite negative regression predictions to zero; preserve fractional units"},
            "training_configuration": {"horizon_days": 1, "rollout_days": DEFAULT_HORIZON, "origin_stride_days": config.origin_stride,
                                       "first_candidate_origin_day": MIN_ORIGIN_DAYS, "origin_days_for_scoring": list(spec.origins),
                                       "sampling": "all eligible calendar origins on stride; next-day label through cutoff; skip missing next-day label",
                                       "categorical_policy": "sorted training-eligible series identities encoded as native categorical integer codes; unseen -1",
                                       "matrix_dtype": "float32", "label_storage_dtype": "int64", "missing_policy": "native NaN; no imputation"},
            "forecast_strategy": {"name": "recursive one-step", "feedback": "clipped fractional expected sales appended to private history per series",
                                  "price_policy": "freeze historical origin price features across rollout",
                                  "calendar_policy": "deterministic date only; exclude event schedules and SNAP",
                                  "intermittency_policy": "exact zero counts as zero; any positive fractional prediction counts as positive; unknown observations stay missing"},
            "feature_schema": feature_contract(), "fold_training": fold_records,
            "prediction_schema": schema_entries(SCORED_SCHEMA),
            "scoring": {"observations": scored.num_rows, "metrics": {name: EVALUATION_METRICS[name] for name in ("MAE", "RMSE", "WAPE", "bias")},
                        "aggregation": "pooled equal observation error; WAPE ratio of sums; reference metrics recomputed and checked against immutable Phase 7.1 and 7.2",
                        "metric_tables_include": [*BASELINE_VERSIONS, DIRECT_MODEL, MODEL], "comparison_model": DIRECT_MODEL,
                        "horizon_groups": ["1-7", "8-14", "15-21", "22-28"]},
            "feature_importance": "native tree split count and total gain per fold; descriptive, not causal",
            "plot_selection": {"rule": "first-fold history zero proportions, same identifiers as baseline", "examples": examples},
            "environment": {"python": python_version(), "lightgbm": lgb.__version__, "scipy": scipy.__version__,
                            "narwhals": narwhals.__version__, "numpy": np.__version__, "pandas": pd.__version__,
                            "pyarrow": pa.__version__, "matplotlib": matplotlib.__version__},
            "execution_metadata": {"path": "execution.json", "included_in_deterministic_checksums": False},
            "artifacts": artifacts,
        }
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if output.exists() and tree_files(output) - {"execution.json"} != tree_files(staged):
            raise DatasetError("Existing deterministic LightGBM artifacts are missing or unexpected.")
        publish_result(staged, output, manifest)
    execution = {"started_at_utc": started.isoformat(), "completed_at_utc": datetime.now(UTC).isoformat(),
                 "elapsed_seconds": time.perf_counter() - timer,
                 "peak_process_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 1024),
                 "fold_timings": telemetry, "training_seconds": sum(row["training_seconds"] for row in telemetry),
                 "inference_seconds": sum(row["inference_seconds"] for row in telemetry),
                 "deterministic_output_bytes": sum(item["size_bytes"] for item in artifacts.values()) + (output / "manifest.json").stat().st_size}
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output, delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(execution, stream, indent=2, allow_nan=False)
        stream.write("\n")
    try:
        temporary.replace(output / "execution.json")
    finally:
        temporary.unlink(missing_ok=True)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", choices=tuple(COHORTS), default="lightweight")
    parser.add_argument("--bundle-dir", type=Path)
    parser.add_argument("--baseline-dir", type=Path)
    parser.add_argument("--direct-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    root = args.bundle_dir or Path(f"data/processed/m5-pipeline-{args.cohort}")
    baseline = args.baseline_dir or Path(f"ml/artifacts/m5-baselines/{args.cohort}")
    direct = args.direct_dir or Path(f"ml/artifacts/m5-lightgbm/{args.cohort}")
    output = args.output_dir or DEFAULT_OUTPUT / args.cohort
    try:
        manifest = train_and_evaluate(root, baseline, direct, output, COHORTS[args.cohort])
    except (DatasetError, OSError, pa.ArrowException, lgb.basic.LightGBMError) as exc:
        parser.exit(2, f"Recursive evaluation rejected: {exc}\n")
    print(f"{args.cohort}: {manifest['scoring']['observations']:,} fixed-origin scored predictions. Results: {output}")


if __name__ == "__main__":
    main()
