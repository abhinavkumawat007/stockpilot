"""Atomic, isolated direct-model trial fitting and verified trial reuse."""

import json
import multiprocessing
import resource
import sys
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5.backtest import DEFAULT_HORIZON
from ml.m5.baseline_evaluation import FrozenCohort, load_frozen_cohort, read_scoring_labels, verify_bundle_files
from ml.m5.comparison import aligned_predictions, read_source_labels
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.direct import build_origin_context, build_prediction_matrix, build_training_examples, read_origin_context
from ml.m5.evaluation import metric_tables, score_fold_predictions
from ml.m5.lightgbm_evaluation import fit_model, predict_model, prediction_records
from ml.m5.pipeline import tree_files
from ml.m5.recursive_evaluation import horizon_group_metrics
from ml.m5.search import Candidate


MODEL = "lightgbm_direct_search"
METRIC_FILES = ("aggregate_metrics", "fold_metrics", "horizon_metrics", "series_metrics", "horizon_group_metrics")


def write_json(path: Path, value: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".write-", delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text())
        if not isinstance(value, dict):
            raise DatasetError(f"Experiment metadata must be an object: {path.name}.")
        return value
    except (OSError, ValueError) as exc:
        raise DatasetError(f"Cannot read experiment metadata: {path.name}.") from exc


def rss_mib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 1024)


def trial_identity(spec: FrozenCohort, candidate: Candidate, search_hash: str) -> dict:
    return {"cohort": spec.name, "pipeline_manifest_sha256": spec.manifest_sha256,
            "search_manifest_sha256": search_hash, "trial_id": candidate.trial_id, "configuration": asdict(candidate)}


def fit_trial(root: Path, spec: FrozenCohort, candidate: Candidate, search_hash: str, staged: Path):
    """A single child fits one fold at a time using the established direct pipeline."""
    started = time.perf_counter()
    source = load_frozen_cohort(root, spec)
    records, timings, predictions = [], [], []
    for fold in source.folds:
        clock = time.perf_counter()
        history = read_origin_context(source.path, fold)
        context = build_origin_context(history, fold)
        examples = build_training_examples(context, candidate)
        matrix = build_prediction_matrix(context, examples.encoder)
        latest = int(examples.origin_days.max()) + DEFAULT_HORIZON
        if latest > fold.origin_day:
            raise DatasetError("Training labels exceed the permitted fold cutoff.")
        build_seconds = time.perf_counter() - clock
        clock = time.perf_counter()
        model = fit_model(examples, candidate)
        training_seconds = time.perf_counter() - clock
        clock = time.perf_counter()
        values, clipped = predict_model(model, matrix, candidate)
        inference_seconds = time.perf_counter() - clock
        path = staged / f"{fold.fold_id}.txt"
        model.save_model(str(path))
        reloaded = lgb.Booster(model_file=str(path))
        again, again_clipped = predict_model(reloaded, matrix, candidate)
        if not np.array_equal(values, again) or clipped != again_clipped:
            raise DatasetError("Native trial model reload changed predictions.")
        leaves = [tree["num_leaves"] for tree in model.dump_model()["tree_info"]]
        # The complete forecast and reload check precede any target-window read.
        labels = read_scoring_labels(source.path, fold)
        if labels["units_sold"].null_count:
            raise DatasetError("Frozen development scoring targets must be complete.")
        predictions.append(score_fold_predictions(prediction_records(values, fold, spec.name, model=MODEL,
                                                                     model_version=candidate.trial_id),
                                                  labels, fold, spec.name, {MODEL: candidate.trial_id}))
        records.append(fold.manifest_entry() | {"training_examples": len(examples.labels),
            "training_origin_blocks": examples.block_count, "first_example_origin_day": int(examples.origin_days.min()),
            "last_example_origin_day": int(examples.origin_days.max()), "latest_training_label_day": latest,
            "skipped_missing_label_windows": examples.skipped_label_windows,
            "category_vocabulary": examples.encoder.manifest_entry(), "matrix_bytes": examples.matrix.nbytes,
            "boosting_rounds": model.current_iteration(), "trees": model.num_trees(), "total_leaves": sum(leaves),
            "maximum_tree_leaves": max(leaves), "native_model": path.name,
            "native_model_bytes": path.stat().st_size, "clipped_negative_predictions": clipped})
        timings.append({"fold_id": fold.fold_id, "build_seconds": build_seconds, "training_seconds": training_seconds,
                        "inference_seconds": inference_seconds})
        del history, context, examples, matrix, model, reloaded
    scored = pa.concat_tables(predictions)
    tables = metric_tables(scored) | {"horizon_group_metrics": horizon_group_metrics(scored)}
    pq.write_table(scored, staged / "predictions.parquet", compression="zstd")
    for name, frame in tables.items():
        frame.to_csv(staged / f"{name}.csv", index=False, float_format="%.17g", lineterminator="\n")
    verify_bundle_files(root, spec, source.manifest)
    artifacts = {name: {"path": name, **file_metadata(staged/name)} for name in sorted(tree_files(staged))}
    manifest = trial_identity(spec, candidate, search_hash) | {"status": "complete", "model": MODEL,
        "parameters": candidate.parameters(), "fold_training": records, "scoring_observations": scored.num_rows,
        "artifacts": artifacts}
    write_json(staged/"manifest.json", manifest)
    write_json(staged/"execution.json", {"elapsed_seconds": time.perf_counter()-started, "peak_process_rss_mib": rss_mib(),
        "fold_timings": timings, "training_seconds": sum(row["training_seconds"] for row in timings),
        "inference_seconds": sum(row["inference_seconds"] for row in timings),
        "deterministic_output_bytes": sum(a["size_bytes"] for a in artifacts.values()) + (staged/"manifest.json").stat().st_size})


def trial_worker(root, spec, candidate, search_hash, staged):
    try:
        fit_trial(root, spec, candidate, search_hash, staged)
    except Exception as exc:
        # Error text is local to a data-only experiment; failed outputs are never published as complete.
        write_json(staged/"failure.json", {"error_type": type(exc).__name__, "message": str(exc)})


def verify_trial(path: Path, source, candidate: Candidate, search_hash: str, labels: dict) -> tuple[dict, dict, pa.Table, dict]:
    files = tree_files(path)
    manifest = read_json(path/"manifest.json")
    identity = trial_identity(source.spec, candidate, search_hash)
    expected_files = {"predictions.parquet", *(f"{name}.csv" for name in METRIC_FILES),
                      *(f"{fold.fold_id}.txt" for fold in source.folds)}
    if (any(manifest.get(key) != value for key, value in identity.items())
            or manifest.get("status") != "complete" or manifest.get("model") != MODEL
            or manifest.get("parameters") != candidate.parameters()
            or set(manifest.get("artifacts", {})) != expected_files
            or files != expected_files | {"manifest.json", "execution.json"}):
        raise DatasetError("Completed trial is incompatible or incomplete.")
    for name, expected in manifest["artifacts"].items():
        actual = file_metadata(path/name)
        if any(actual[k] != expected[k] for k in ("sha256", "size_bytes")):
            raise DatasetError(f"Completed trial artifact fingerprint differs: {name}.")
    records = manifest["fold_training"]
    if len(records) != len(source.folds):
        raise DatasetError("Trial fold coverage differs.")
    for fold, row in zip(source.folds, records, strict=True):
        if (any(row.get(k) != v for k,v in fold.manifest_entry().items())
                or row["latest_training_label_day"] > fold.origin_day
                or row["latest_training_label_day"] != row["last_example_origin_day"] + DEFAULT_HORIZON):
            raise DatasetError("Trial fold or training cutoff differs.")
    scored = aligned_predictions(pq.read_table(path/"predictions.parquet"), source.folds, labels, source.spec.name,
                                 {MODEL: candidate.trial_id})
    if scored.num_rows != manifest["scoring_observations"]:
        raise DatasetError("Trial prediction count differs.")
    tables = metric_tables(scored) | {"horizon_group_metrics": horizon_group_metrics(scored)}
    for name, actual in tables.items():
        previous = pd.read_csv(path/f"{name}.csv", dtype={"model_version":str})
        try:
            pd.testing.assert_frame_equal(previous, actual, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)
        except AssertionError as exc:
            raise DatasetError(f"Trial metric table differs: {name}.") from exc
    execution = read_json(path/"execution.json")
    return manifest, tables, scored, execution


def run_trial(output: Path, source, candidate: Candidate, search_hash: str, labels: dict, *, diagnostic=False):
    """Return (status, verified result); an interrupted worker leaves no completed trial."""
    location = output/"lightweight" if diagnostic else output/"trials"/candidate.trial_id
    failure = output/"failures"/("lightweight.json" if diagnostic else f"{candidate.trial_id}.json")
    identity = trial_identity(source.spec, candidate, search_hash)
    if location.exists():
        if failure.exists():
            raise DatasetError("Trial has conflicting completion and failure records.")
        return "skipped", verify_trial(location, source, candidate, search_hash, labels)
    if failure.exists():
        record = read_json(failure)
        if any(record.get(key) != value for key, value in identity.items()) or record.get("status") != "failed":
            raise DatasetError("Incompatible failed trial record.")
        return "failed_skipped", None
    work = output/"work"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=candidate.trial_id+"-",dir=work) as temp:
        staged = Path(temp)
        process = multiprocessing.get_context("spawn").Process(target=trial_worker,
                        args=(source.root, source.spec, candidate, search_hash, staged))
        process.start()
        try:
            process.join()
        except KeyboardInterrupt:
            if process.is_alive():
                process.terminate()
            process.join()
            raise
        if process.exitcode != 0 or (staged/"failure.json").exists():
            error = read_json(staged/"failure.json") if (staged/"failure.json").exists() else {"error_type":"WorkerExit","message":str(process.exitcode)}
            write_json(failure, identity | {"status":"failed", **error})
            return "failed", None
        try:
            result = verify_trial(staged, source, candidate, search_hash, labels)
        except (DatasetError, OSError, pa.ArrowException) as exc:
            write_json(failure, identity | {"status": "failed", "error_type": type(exc).__name__, "message": str(exc)})
            return "failed", None
        location.parent.mkdir(parents=True, exist_ok=True)
        staged.rename(location)
        return "complete", result


def scoring_labels(source) -> dict:
    return {fold.fold_id: read_source_labels(source, fold) for fold in source.folds}
