"""Supplemental one-step diagnostic matched to the frozen direct training origins."""

import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5 import direct, recursive
from ml.m5.baseline_evaluation import VerifiedCohort
from ml.m5.comparison import DIRECT, read_source_labels
from ml.m5.dataset import DatasetError
from ml.m5.evaluation import metric_tables, score_fold_predictions
from ml.m5.lightgbm_evaluation import prediction_records


MODEL = "lightgbm_recursive_matched_28"
VERSION = "1"
FEATURE_NAMES = tuple(name for name in recursive.FEATURE_NAMES if not name.startswith(("history_rolling_min_", "history_rolling_max_")))
DIRECT_NAMES = tuple(name.replace("history_", "origin_", 1) if name.startswith("history_") else name for name in FEATURE_NAMES)
# The same ordered covariates, with the intrinsic direct horizon column omitted.
DIRECT_INDICES = [direct.FEATURE_NAMES.index(name) for name in DIRECT_NAMES]
RECURSIVE_INDICES = [recursive.FEATURE_NAMES.index(name) for name in FEATURE_NAMES]


def matched_examples(history: pa.Table, fold, config: direct.DirectConfig) -> tuple[direct.TrainingExamples, direct.TrainingExamples, direct.OriginContext]:
    direct_context = direct.build_origin_context(history, fold)
    direct_training = direct.build_training_examples(direct_context, config)
    context = recursive.build_origin_context(history, fold)
    one_step = recursive.build_training_examples(context, config)
    eligible = set(zip(direct_training.series_indices.tolist(), direct_training.origin_days.tolist()))
    mask = np.array([(index, day) in eligible for index, day in zip(one_step.series_indices, one_step.origin_days, strict=True)])
    selected = one_step.matrix[mask][:, RECURSIVE_INDICES].copy()
    # Fit vocabularies from the exact same eligible identities, including missing-category policy.
    encoder = direct_training.encoder
    for row, index in zip(selected, one_step.series_indices[mask], strict=True):
        row[:recursive.CATEGORY_END] = encoder.encode(context.series[index].identity)
    matched = direct.TrainingExamples(selected, one_step.labels[mask], one_step.origin_days[mask],
                                      one_step.series_indices[mask], encoder, one_step.skipped_label_windows + int((~mask).sum()))
    if (not np.array_equal(matched.origin_days, direct_training.origin_days)
            or not np.array_equal(matched.series_indices, direct_training.series_indices)
            or not np.array_equal(matched.labels, direct_training.labels[::28])
            or not np.array_equal(matched.matrix, direct_training.matrix[::28, DIRECT_INDICES], equal_nan=True)):
        raise DatasetError("Matched one-step samples differ from the direct first-horizon training rows.")
    return matched, direct_training, context


def run_control(source: VerifiedCohort, frozen_direct: dict, direct_scored: pa.Table, staged: Path) -> tuple[dict, list[dict]]:
    config = direct.DirectConfig()
    if (frozen_direct["model"]["parameters"] != config.parameters()
            or frozen_direct["model"]["boosting_rounds"] != config.boosting_rounds
            or frozen_direct["training_configuration"]["origin_stride_days"] != config.origin_stride):
        raise DatasetError("Matched diagnostic requires the frozen direct configuration.")
    output = staged / "matched-lightgbm"
    output.mkdir()
    predictions, records, timings = [], [], []
    for fold, previous in zip(source.folds, frozen_direct["fold_training"], strict=True):
        start = time.perf_counter()
        history = direct.read_origin_context(source.path, fold)
        examples, reference, context = matched_examples(history, fold, config)
        if (len(reference.labels) != previous["training_examples"] or
                reference.encoder.manifest_entry() != previous["category_vocabulary"] or
                int(reference.origin_days.min()) != previous["first_example_origin_day"] or
                int(reference.origin_days.max()) != previous["last_example_origin_day"]):
            raise DatasetError("Reconstructed direct training design differs from frozen metadata.")
        build_seconds = time.perf_counter() - start
        start = time.perf_counter()
        model = recursive.fit_model(examples, config, feature_names=FEATURE_NAMES)
        train_seconds = time.perf_counter() - start
        start = time.perf_counter()
        values, clipped = recursive.forecast_recursive(context, examples.encoder, model, config, feature_names=FEATURE_NAMES)
        inference_seconds = time.perf_counter() - start
        path = output / f"{fold.fold_id}.txt"
        model.save_model(str(path))
        restored = lgb.Booster(model_file=str(path))
        again, again_clipped = recursive.forecast_recursive(context, examples.encoder, restored, config, feature_names=FEATURE_NAMES)
        if not np.array_equal(values, again) or clipped != again_clipped:
            raise DatasetError("Matched recursive model reload changed predictions.")
        labels = read_source_labels(source, fold)
        predictions.append(score_fold_predictions(prediction_records(values, fold, source.spec.name, model=MODEL, model_version=VERSION),
                                                  labels, fold, source.spec.name, {MODEL: VERSION}))
        records.append({"fold_id": fold.fold_id, "forecast_origin": fold.origin.isoformat(),
                        "matched_eligible_origins": len(examples.labels), "direct_training_examples": len(reference.labels),
                        "recursive_training_examples": len(examples.labels), "last_training_label_day": int(examples.origin_days.max()) + 1,
                        "category_vocabulary": examples.encoder.manifest_entry(), "clipped_negative_predictions": clipped,
                        "native_model": f"matched-lightgbm/{path.name}"})
        timings.append({"fold_id": fold.fold_id, "build_seconds": build_seconds, "training_seconds": train_seconds,
                        "inference_seconds": inference_seconds})
    scored = pa.concat_tables(predictions)
    pq.write_table(scored, output / "predictions.parquet", compression="zstd")
    from ml.m5.recursive_evaluation import horizon_group_metrics
    combined = pa.concat_tables([direct_scored, scored])
    tables = metric_tables(combined) | {"horizon_group_metrics": horizon_group_metrics(combined)}
    for name, frame in tables.items():
        frame.to_csv(output / f"{name}.csv", index=False, float_format="%.17g", lineterminator="\n")
    return {"model": MODEL, "version": VERSION, "cohort": source.spec.name, "reference_model": DIRECT,
            "reference_retrained": False, "shared_features": list(FEATURE_NAMES), "parameters": config.parameters(),
            "boosting_rounds": config.boosting_rounds, "origin_stride_days": config.origin_stride,
            "training_policy": "exact direct complete-28-day eligible origins; actual next-day label only; no horizon feature or rolling extrema",
            "remaining_difference": "direct has 28 horizon-conditioned targets per origin; recursive one target and predicted feedback",
            "fold_training": records}, timings
