"""Train and compare fixed-origin direct multi-horizon LightGBM models."""

import argparse
import hashlib
import json
import resource
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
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
from ml.m5.direct import (CATEGORICAL_INDICES, FEATURE_NAMES, MIN_ORIGIN_DAYS, DirectConfig, TrainingExamples,
                           build_origin_context, build_prediction_matrix, build_training_examples,
                           feature_contract, read_origin_context)
from ml.m5.evaluation import PREDICTION_SCHEMA, SCORED_SCHEMA, metric_tables, score_fold_predictions, validate_predictions
from ml.m5.pipeline import tree_files
from ml.m5.preprocess import publish_result


EXPERIMENT_VERSION = 1
MODEL = "lightgbm_direct_28"
MODEL_VERSION = "1"
DEFAULT_OUTPUT = Path("ml/artifacts/m5-lightgbm")
BASELINE_MODEL = "moving_average_28"
BASELINE_REFERENCES = {
    "lightweight": "10656e47def967d527c43bd67818bbc99ea6393abee8ac7f96ee3f158ef7e219",
    "diverse": "fe944860b74adb16217d37f00bdd2d0d4875c8cdf54cd1fbe1cc37fdc45f55e2",
}


def fit_model(examples: TrainingExamples, config: DirectConfig) -> lgb.Booster:
    dataset = lgb.Dataset(examples.matrix, label=examples.labels,
                          feature_name=list(FEATURE_NAMES), categorical_feature=list(CATEGORICAL_INDICES))
    # No validation dataset or early stopping: the scored window cannot affect fitting.
    return lgb.train(config.parameters(), dataset, num_boost_round=config.boosting_rounds)


def predict_model(booster: lgb.Booster, matrix: np.ndarray, config: DirectConfig) -> tuple[np.ndarray, int]:
    if matrix.ndim != 2 or matrix.shape[1] != len(FEATURE_NAMES) or booster.feature_name() != list(FEATURE_NAMES):
        raise DatasetError("Prediction feature matrix differs from the fitted direct-model contract.")
    raw = np.asarray(booster.predict(matrix, num_threads=config.num_threads), dtype=np.float64)
    if raw.shape != (len(matrix),) or not np.isfinite(raw).all():
        raise DatasetError("LightGBM produced non-finite or mismatched predictions.")
    return validate_predictions(np.maximum(raw, 0.0), len(matrix)), int(np.count_nonzero(raw < 0))


def prediction_records(values: np.ndarray, fold, cohort: str, *, model: str = MODEL, model_version: str = MODEL_VERSION) -> pa.Table:
    values = validate_predictions(values, fold.validation_count)
    return pa.Table.from_pydict({
        "cohort": [cohort] * fold.validation_count, "model": [model] * fold.validation_count,
        "model_version": [model_version] * fold.validation_count, "fold_id": [fold.fold_id] * fold.validation_count,
        "series_id": [row.series_id for row in fold.series_rows for _ in range(fold.horizon)],
        "forecast_origin": [fold.origin] * fold.validation_count,
        "date": [fold.origin + timedelta(days=h) for _ in fold.series_rows for h in range(1, fold.horizon + 1)],
        "horizon_step": list(range(1, fold.horizon + 1)) * len(fold.series_rows), "prediction": values,
    }, schema=PREDICTION_SCHEMA)


def verified_baseline_manifest(path: Path, spec: FrozenCohort, expected_hash: str) -> dict:
    """Verify the earlier experiment without opening its scoring labels during training."""
    try:
        files = tree_files(path)
        content = (path / "manifest.json").read_bytes()
        if hashlib.sha256(content).hexdigest() != expected_hash:
            raise DatasetError("Baseline reference manifest differs from the frozen Phase 7.1 experiment.")
        manifest = json.loads(content)
        if (manifest["input"]["cohort"] != spec.name or manifest["input"]["pipeline_manifest_sha256"] != spec.manifest_sha256
                or manifest["scoring"]["observations_per_model"] != spec.series_count * DEFAULT_HORIZON * len(spec.origins)
                or manifest["forecast_configuration"]["origin_days"] != list(spec.origins)
                or manifest["forecast_configuration"]["forecast_horizon_days"] != DEFAULT_HORIZON
                or files - {"execution.json"} != set(manifest["artifacts"]) | {"manifest.json"}):
            raise DatasetError("Baseline experiment differs from the fixed cohort or fold contract.")
        for name, expected in manifest["artifacts"].items():
            actual = file_metadata(path / name)
            if any(actual[key] != expected[key] for key in ("sha256", "size_bytes")):
                raise DatasetError(f"Baseline reference artifact differs: {name}.")
        return manifest
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, DatasetError):
            raise
        raise DatasetError("Cannot verify the frozen baseline experiment.") from exc


def combined_evaluation(scored: pa.Table, baseline_path: Path) -> tuple[dict[str, pd.DataFrame], pa.Table, pd.DataFrame]:
    baseline = pq.read_table(baseline_path / "predictions.parquet")
    require_schema(baseline, SCORED_SCHEMA, "Frozen baseline predictions")
    compare_keys = ("cohort", "fold_id", *FORECAST_KEYS, "units_sold")
    sorting = [(name, "ascending") for name in compare_keys[:-1]]
    expected = scored.select(compare_keys).sort_by(sorting)
    if set(baseline["model"].to_pylist()) != set(BASELINE_VERSIONS):
        raise DatasetError("Frozen baseline model coverage differs.")
    for name, version in BASELINE_VERSIONS.items():
        part = baseline.filter(pc.equal(baseline["model"], name))
        if (set(part["model_version"].to_pylist()) != {version}
                or not part.select(compare_keys).sort_by(sorting).equals(expected)):
            raise DatasetError("Baseline and LightGBM scoring keys or recorded labels differ.")
    combined = pa.concat_tables([baseline, scored])
    tables = metric_tables(combined)
    aggregate = tables["aggregate_metrics"]
    previous = pd.read_csv(baseline_path / "aggregate_metrics.csv", dtype={"model_version": str})
    recomputed = aggregate[aggregate.model.ne(MODEL)].reset_index(drop=True)
    try:
        pd.testing.assert_frame_equal(previous, recomputed, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
    except AssertionError as exc:
        raise DatasetError("Recomputed baseline metrics differ from the original Phase 7.1 results.") from exc
    ref = aggregate[aggregate.model.eq(BASELINE_MODEL)].iloc[0]
    current = aggregate[aggregate.model.eq(MODEL)].iloc[0]
    rows = []
    for metric in ("mae", "rmse", "wape", "bias"):
        old, new = ref[metric], current[metric]
        rows.append({"cohort": current.cohort, "metric": metric, "ma28": old, "lightgbm": new,
                     "delta_lightgbm_minus_ma28": new - old,
                     "relative_error_reduction": (old - new) / old if metric != "bias" and pd.notna(old) and old > 0 else None})
    return tables, combined, pd.DataFrame(rows)


def train_and_evaluate(root: Path, baseline_path: Path, output: Path, spec: FrozenCohort,
                       config: DirectConfig = DirectConfig(), baseline_sha256: str | None = None) -> dict:
    started = datetime.now(UTC)
    timer = time.perf_counter()
    root, baseline_path, output = root.resolve(), baseline_path.resolve(), output.resolve()
    repo = Path(__file__).resolve().parents[2]
    if any(output.is_relative_to(path) or path.is_relative_to(output) for path in (root, baseline_path, repo / "data/raw", repo / "data/processed")):
        raise DatasetError("LightGBM output must be separate from source and baseline directories.")
    if output.exists() and (not output.is_dir() or not (output / "manifest.json").is_file()):
        raise DatasetError("Incomplete LightGBM output exists; choose a new directory.")
    if output.exists():
        tree_files(output)
    source = load_frozen_cohort(root, spec)
    baseline_hash = baseline_sha256 or BASELINE_REFERENCES[spec.name]
    # Only opaque fingerprints verified before training; scoring rows from the
    # baseline experiment are decoded after all LightGBM folds are forecast.
    baseline_manifest = verified_baseline_manifest(baseline_path, spec, baseline_hash)
    output.parent.mkdir(parents=True, exist_ok=True)
    telemetry, fold_records, predictions, importance = [], [], [], []
    examples, histories = [], {}
    with tempfile.TemporaryDirectory(prefix=".m5-lightgbm-", dir=output.parent) as temporary:
        staged = Path(temporary) / "experiment"
        staged.mkdir()
        for fold in source.folds:
            t0 = time.perf_counter()
            history = read_origin_context(source.path, fold)
            context = build_origin_context(history, fold)
            training = build_training_examples(context, config)
            matrix = build_prediction_matrix(context, training.encoder)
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
            values, clipped = predict_model(model, matrix, config)
            inference_seconds = time.perf_counter() - t0
            model_path = staged / f"{fold.fold_id}.txt"
            model.save_model(str(model_path))
            reloaded = lgb.Booster(model_file=str(model_path))
            reloaded_predictions, reloaded_clipped = predict_model(reloaded, matrix, config)
            if not np.array_equal(values, reloaded_predictions) or clipped != reloaded_clipped:
                raise DatasetError("Native LightGBM reload changed forecast predictions.")
            for name, splits, gain in zip(FEATURE_NAMES, model.feature_importance("split"), model.feature_importance("gain"), strict=True):
                importance.append({"cohort": spec.name, "fold_id": fold.fold_id, "feature": name,
                                   "split_count": int(splits), "gain": float(gain)})
            unscored = prediction_records(values, fold, spec.name)
            # The complete forecast has been produced and verified before labels are read.
            labels = read_scoring_labels(source.path, fold)
            if labels["units_sold"].null_count:
                raise DatasetError("Frozen development scoring targets must be complete.")
            predictions.append(score_fold_predictions(unscored, labels, fold, spec.name, {MODEL: MODEL_VERSION}))
            fold_records.append(fold.manifest_entry() | {
                "training_examples": len(training.labels), "training_origin_blocks": training.block_count,
                "first_example_origin_day": int(training.origin_days.min()), "last_example_origin_day": int(training.origin_days.max()),
                "latest_training_label_day": int(training.origin_days.max()) + DEFAULT_HORIZON,
                "skipped_missing_label_windows": training.skipped_label_windows, "matrix_bytes": training.matrix.nbytes,
                "label_bytes": training.labels.nbytes, "category_vocabulary": training.encoder.manifest_entry(),
                "trained_boosting_rounds": model.current_iteration(), "native_model": model_path.name,
                "clipped_negative_predictions": clipped,
            })
            telemetry.append({"fold_id": fold.fold_id, "training_example_build_seconds": build_seconds,
                              "training_seconds": train_seconds, "inference_seconds": inference_seconds})
            print(f"{spec.name} {fold.fold_id}: trained {len(training.labels):,} examples, forecast {len(values):,} targets", flush=True)
            del training, matrix, context, history, model, reloaded
        scored = pa.concat_tables(predictions)
        if scored.num_rows != spec.series_count * DEFAULT_HORIZON * len(source.folds):
            raise DatasetError("LightGBM scoring count differs from the frozen protocol.")
        tables, combined, comparison = combined_evaluation(scored, baseline_path)
        pq.write_table(scored, staged / "predictions.parquet", compression="zstd")
        for name, frame in tables.items():
            frame.to_csv(staged / f"{name}.csv", index=False, float_format="%.17g", lineterminator="\n")
        comparison.to_csv(staged / "comparison_to_ma28.csv", index=False, float_format="%.17g", lineterminator="\n")
        pd.DataFrame(importance).to_csv(staged / "feature_importance.csv", index=False, float_format="%.17g", lineterminator="\n")
        from ml.m5.forecast_charts import save_charts
        import matplotlib
        save_charts(combined.to_pandas(), tables["horizon_metrics"], examples, histories, staged, spec.name,
                    model_lines={BASELINE_MODEL: ("Moving average (28)", "#295C97", ":"),
                                 MODEL: ("LightGBM direct", "#C65024", "-")},
                    experiment_label="Experimental direct multi-horizon forecasts")
        verify_bundle_files(root, spec, source.manifest)
        verified_baseline_manifest(baseline_path, spec, baseline_hash)
        artifacts = {name: {"path": name, **file_metadata(staged / name)} for name in sorted(tree_files(staged))}
        manifest = {
            "schema_version": EXPERIMENT_VERSION, "experiment_version": "m5-lightgbm-direct-v1",
            "scope": "experimental observed-sales development backtests only",
            "input": {"cohort": spec.name, "pipeline_manifest_sha256": spec.manifest_sha256,
                      "cohort_selection": source.manifest["cohort"], "artifact_fingerprints": source.manifest["artifacts"],
                      "baseline_manifest_sha256": baseline_hash, "baseline_artifact_fingerprints": baseline_manifest["artifacts"]},
            "model": {"name": MODEL, "version": MODEL_VERSION, "parameters": config.parameters(),
                      "boosting_rounds": config.boosting_rounds, "validation_early_stopping": False,
                      "output_policy": "clip finite negative regression predictions to zero; preserve fractional units"},
            "training_configuration": {"horizon_days": DEFAULT_HORIZON, "origin_stride_days": config.origin_stride,
                                       "first_candidate_origin_day": MIN_ORIGIN_DAYS, "origin_days_for_scoring": list(spec.origins),
                                       "sampling": "all eligible calendar origins on stride; require full 28-date label window through cutoff; skip block if any label is missing",
                                       "categorical_policy": "sorted training-eligible series identities encoded as native categorical integer codes; unseen -1",
                                       "matrix_dtype": "float32", "label_storage_dtype": "int64", "missing_policy": "native NaN; no imputation"},
            "feature_schema": feature_contract(), "fold_training": fold_records,
            "prediction_schema": schema_entries(SCORED_SCHEMA),
            "scoring": {"observations": scored.num_rows, "metrics": {name: EVALUATION_METRICS[name] for name in ("MAE", "RMSE", "WAPE", "bias")},
                        "aggregation": "pooled equal observation error; WAPE ratio of sums; baseline metrics recomputed and checked against immutable Phase 7.1",
                        "metric_tables_include": [*BASELINE_VERSIONS, MODEL], "comparison_model": BASELINE_MODEL},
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
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--origin-stride", type=int, default=8)
    args = parser.parse_args()
    root = args.bundle_dir or Path(f"data/processed/m5-pipeline-{args.cohort}")
    baseline = args.baseline_dir or Path(f"ml/artifacts/m5-baselines/{args.cohort}")
    output = args.output_dir or DEFAULT_OUTPUT / args.cohort
    try:
        manifest = train_and_evaluate(root, baseline, output, COHORTS[args.cohort], DirectConfig(origin_stride=args.origin_stride))
    except (DatasetError, OSError, pa.ArrowException, lgb.basic.LightGBMError) as exc:
        parser.exit(2, f"LightGBM evaluation rejected: {exc}\n")
    print(f"{args.cohort}: {manifest['scoring']['observations']:,} fixed-origin scored predictions. Results: {output}")


if __name__ == "__main__":
    main()
