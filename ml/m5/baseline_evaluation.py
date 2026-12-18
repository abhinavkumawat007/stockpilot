"""Run reproducible fixed-origin 28-day baselines on the frozen M5 cohorts."""

import argparse
import hashlib
import json
import resource
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5.backtest import (
    DEFAULT_HORIZON, DEFAULT_ORIGINS, EVALUATION_METRICS, TARGET_COLUMNS, TARGET_SCHEMA,
    FoldDefinition, check_keys, format_validation_targets, generate_folds, require_schema, schema_entries,
)
from ml.m5.baselines import BASELINES
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.evaluation import PREDICTION_SCHEMA, SCORED_SCHEMA, metric_tables, score_fold_predictions, validate_predictions
from ml.m5.features import FeatureConfig, feature_schema
from ml.m5.pipeline import PIPELINE_VERSION, tree_files, verify_lineage
from ml.m5.preprocess import publish_result


EXPERIMENT_VERSION = 1
DEFAULT_OUTPUT = Path("ml/artifacts/m5-baselines")
ARTIFACT_PATHS = {
    "inspection.json", "prepared/manifest.json", "prepared/development/sales.parquet",
    "features/manifest.json", "features/features.parquet", "backtest/manifest.json", "backtest/folds.json",
}
FEATURE_PATH = "features/features.parquet"


@dataclass(frozen=True)
class FrozenCohort:
    name: str
    series_count: int
    manifest_sha256: str
    origins: tuple[int, ...] = DEFAULT_ORIGINS


# These are the Phase 6.6 manifests frozen before model comparison.
COHORTS = {
    "lightweight": FrozenCohort("lightweight", 20, "c006945a1a2c547360b1907c00299980355f6d918d10afb50308d66fbde7601d"),
    "diverse": FrozenCohort("diverse", 100, "885f8f9cacdb95055e318e8c24817784fd284954d740f7b7648d1b4bbc5e1d14"),
}
MODEL_VERSIONS = {model.name: model.version for model in BASELINES}


@dataclass(frozen=True)
class VerifiedCohort:
    root: Path
    spec: FrozenCohort
    manifest: dict
    folds: tuple[FoldDefinition, ...]

    @property
    def path(self) -> Path:
        return self.root / FEATURE_PATH


def verify_bundle_files(root: Path, spec: FrozenCohort, manifest: dict) -> None:
    if tree_files(root) != ARTIFACT_PATHS | {"manifest.json"} or set(manifest["artifacts"]) != ARTIFACT_PATHS:
        raise DatasetError("Frozen development cohort has missing or unexpected artifacts.")
    if file_metadata(root / "manifest.json")["sha256"] != spec.manifest_sha256:
        raise DatasetError("Frozen cohort manifest checksum differs from the Phase 6 reference.")
    for name in sorted(ARTIFACT_PATHS):
        expected = manifest["artifacts"][name]
        actual = file_metadata(root / name)
        if expected["path"] != name or any(actual[key] != expected[key] for key in ("sha256", "size_bytes")):
            raise DatasetError(f"Frozen cohort artifact checksum or size differs: {name}.")


def load_frozen_cohort(root: Path, spec: FrozenCohort) -> VerifiedCohort:
    """Verify frozen lineage and date keys without decoding targets or selling prices."""
    root = root.resolve()
    try:
        if tree_files(root) != ARTIFACT_PATHS | {"manifest.json"}:
            raise DatasetError("Expected the complete development-only frozen pipeline bundle.")
        manifest_bytes = (root / "manifest.json").read_bytes()
        if hashlib.sha256(manifest_bytes).hexdigest() != spec.manifest_sha256:
            raise DatasetError("Frozen cohort manifest checksum differs from the Phase 6 reference.")
        manifest = json.loads(manifest_bytes)
        verify_bundle_files(root, spec, manifest)
        settings = manifest["configuration"]
        if (manifest["schema_version"] != PIPELINE_VERSION or manifest["processing_version"] != "m5-development-pipeline-v1"
                or manifest["scope"] != "development_only" or settings["cohort"] != spec.name
                or settings["series_count"] != spec.series_count or settings["origin_days"] != list(spec.origins)
                or settings["forecast_horizon_days"] != DEFAULT_HORIZON):
            raise DatasetError("Frozen cohort version, selection or temporal configuration differs.")
        inspection = json.loads((root / "inspection.json").read_text())
        prepared = json.loads((root / "prepared/manifest.json").read_text())
        features = json.loads((root / "features/manifest.json").read_text())
        backtest = json.loads((root / "backtest/manifest.json").read_text())
        config = FeatureConfig(tuple(settings["lags"]), tuple(settings["windows"]))
        verify_lineage(root, inspection, prepared, features, backtest, config, spec.origins, DEFAULT_HORIZON)
        if (manifest["cohort"] != prepared["subset"] or manifest["folds"] != backtest["fold_summary"]
                or manifest["feature_count"] != features["artifacts"]["features"]["generated_feature_count"]
                or manifest["development_inputs"].keys() != inspection["files"].keys()):
            raise DatasetError("Frozen pipeline summary disagrees with its verified stages.")
        for name, metadata in manifest["development_inputs"].items():
            if any(metadata[key] != inspection["files"][name][key] for key in ("sha256", "size_bytes")):
                raise DatasetError("Frozen input fingerprint disagrees with inspection.")
        with pq.ParquetFile(root / FEATURE_PATH) as parquet:
            if not parquet.schema_arrow.equals(feature_schema(config)):
                raise DatasetError("Frozen feature artifact schema differs from its manifest.")
            # Only identifiers/dates are decoded during lineage/fold verification.
            keys = parquet.read(columns=["series_id", "source_id", "day_id", "date"])
        folds = generate_folds(keys, spec.origins, DEFAULT_HORIZON)
        expected_ids = sorted(f"{row['item_id']}_{row['store_id']}" for row in manifest["cohort"]["series"])
        if (len(expected_ids) != spec.series_count or len(set(expected_ids)) != spec.series_count
                or keys.num_rows != spec.series_count * (spec.origins[-1] + DEFAULT_HORIZON)
                or any([row.series_id for row in fold.series_rows] != expected_ids for fold in folds)):
            raise DatasetError("Frozen cohort series or development observation counts disagree.")
        stored = json.loads((root / "backtest/folds.json").read_text())
        if (len(stored["folds"]) != len(folds)
                or any(fold.manifest_entry() != {k: v for k, v in entry.items() if k != "preprocessing"}
                       for fold, entry in zip(folds, stored["folds"], strict=True))):
            raise DatasetError("Generated fold dates or ranges disagree with the frozen fold definitions.")
    except (OSError, KeyError, TypeError, ValueError, pa.ArrowException) as exc:
        if isinstance(exc, DatasetError):
            raise
        raise DatasetError(f"Cannot verify frozen development cohort: {type(exc).__name__}.") from exc
    return VerifiedCohort(root, spec, manifest, folds)


def read_origin_history(path: Path, fold: FoldDefinition) -> pa.Table:
    """Materialize only origin-eligible dated sales; never request price columns."""
    history = pq.read_table(path, columns=list(TARGET_COLUMNS), filters=[("date", "<=", fold.origin)])
    require_schema(history, TARGET_SCHEMA, "Origin sales history")
    check_keys(history, fold)
    return history


def read_scoring_labels(path: Path, fold: FoldDefinition) -> pa.Table:
    """Materialize only this fold's separate scoring rows after prediction generation."""
    labels = pq.read_table(path, columns=list(TARGET_COLUMNS),
                           filters=[("date", ">=", fold.validation_start), ("date", "<=", fold.validation_end)])
    return format_validation_targets(labels, fold)


def forecast_fold(history: pa.Table, fold: FoldDefinition, cohort: str) -> pa.Table:
    """Generate the full fixed horizon from history alone, with no scoring input."""
    require_schema(history, TARGET_SCHEMA, "Origin sales history")
    check_keys(history, fold)
    if fold.horizon != DEFAULT_HORIZON:
        raise DatasetError("Phase 7.1 baseline horizon must be exactly 28 days.")
    dates = [fold.origin + timedelta(days=step) for step in range(1, fold.horizon + 1)]
    values_by_series = [history["units_sold"].slice(i * fold.origin_day, fold.origin_day).to_numpy()
                        for i in range(len(fold.series_rows))]
    parts = []
    for model in BASELINES:
        try:
            values = np.concatenate([validate_predictions(model.forecast(values), fold.horizon) for values in values_by_series])
        except DatasetError as exc:
            raise DatasetError(f"Cannot generate {model.name} for {fold.fold_id}: {exc}") from exc
        parts.append(pa.Table.from_pydict({
            "cohort": [cohort] * fold.validation_count, "model": [model.name] * fold.validation_count,
            "model_version": [model.version] * fold.validation_count, "fold_id": [fold.fold_id] * fold.validation_count,
            "series_id": [row.series_id for row in fold.series_rows for _ in range(fold.horizon)],
            "forecast_origin": [fold.origin] * fold.validation_count,
            "date": dates * len(fold.series_rows), "horizon_step": list(range(1, fold.horizon + 1)) * len(fold.series_rows),
            "prediction": values,
        }, schema=PREDICTION_SCHEMA))
    return pa.concat_tables(parts)


def select_examples(history: pa.Table, fold: FoldDefinition) -> list[dict]:
    """Select the least and most zero-heavy series from first-fold history only."""
    ranked = []
    for i, rows in enumerate(fold.series_rows):
        values = history["units_sold"].slice(i * fold.origin_day, fold.origin_day).to_numpy()
        observed = values[~np.isnan(values)]
        if len(observed):
            ranked.append({"series_id": rows.series_id, "observed_days": len(observed),
                           "zero_ratio": float(np.mean(observed == 0))})
    if not ranked:
        raise DatasetError("Cannot select plot examples without recorded origin history.")
    least = min(ranked, key=lambda row: (row["zero_ratio"], row["series_id"]))
    examples = [least | {"kind": "least-zero-heavy", "label": "Least zero-heavy"}]
    others = [row for row in ranked if row["series_id"] != least["series_id"]]
    if others:
        most = min(others, key=lambda row: (-row["zero_ratio"], row["series_id"]))
        examples.append(most | {"kind": "most-zero-heavy", "label": "Most zero-heavy"})
    return examples


def run_experiment(root: Path, output: Path, spec: FrozenCohort) -> dict:
    started = datetime.now(UTC)
    timer = time.perf_counter()
    root, output = root.resolve(), output.resolve()
    repo = Path(__file__).resolve().parents[2]
    if any(output.is_relative_to(path) or path.is_relative_to(output) for path in (root, repo / "data/raw", repo / "data/processed")):
        raise DatasetError("Baseline evaluation output must be separate from research source directories.")
    if output.exists() and (not output.is_dir() or not (output / "manifest.json").is_file()):
        raise DatasetError("Incomplete evaluation output exists; choose a new directory.")
    if output.exists():
        tree_files(output)
    source = load_frozen_cohort(root, spec)
    scored_folds, histories = [], {}
    examples = []
    for fold in source.folds:
        history = read_origin_history(source.path, fold)
        # Complete forecasts for all methods and all series BEFORE materializing
        # scoring labels. No loaded validation table enters forecast_fold.
        predictions = forecast_fold(history, fold, spec.name)
        if not examples:
            examples = select_examples(history, fold)
        for example in examples:
            i = next(index for index, row in enumerate(fold.series_rows) if row.series_id == example["series_id"])
            group = history.slice(i * fold.origin_day, fold.origin_day)
            histories[(fold.fold_id, example["series_id"])] = group.slice(fold.origin_day - DEFAULT_HORIZON).to_pandas()
        labels = read_scoring_labels(source.path, fold)
        if labels["units_sold"].null_count:
            raise DatasetError("Frozen development scoring targets must be complete.")
        scored_folds.append(score_fold_predictions(predictions, labels, fold, spec.name, MODEL_VERSIONS))
    scored = pa.concat_tables(scored_folds)
    expected_per_model = spec.series_count * DEFAULT_HORIZON * len(source.folds)
    if scored.num_rows != expected_per_model * len(BASELINES):
        raise DatasetError("Scoring row count differs from the frozen evaluation protocol.")
    tables = metric_tables(scored)
    if not tables["aggregate_metrics"]["scored_rows"].eq(expected_per_model).all():
        raise DatasetError("Models do not have identical complete scoring coverage.")
    from ml.m5.forecast_charts import save_charts
    import matplotlib

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".m5-baselines-", dir=output.parent) as temporary:
        staged = Path(temporary) / "experiment"
        staged.mkdir()
        pq.write_table(scored, staged / "predictions.parquet", compression="zstd")
        for name, table in tables.items():
            table.to_csv(staged / f"{name}.csv", index=False, float_format="%.17g", lineterminator="\n")
        save_charts(scored.to_pandas(), tables["horizon_metrics"], examples, histories, staged, spec.name)
        verify_bundle_files(root, spec, source.manifest)
        artifacts = {name: {"path": name, **file_metadata(staged / name)} for name in sorted(tree_files(staged))}
        manifest = {
            "schema_version": EXPERIMENT_VERSION, "experiment_version": "m5-baselines-v1",
            "scope": "experimental observed-sales development backtests only",
            "input": {"cohort": spec.name, "pipeline_manifest_sha256": spec.manifest_sha256,
                      "cohort_selection": source.manifest["cohort"], "artifact_fingerprints": source.manifest["artifacts"]},
            "forecast_configuration": {"forecast_horizon_days": DEFAULT_HORIZON, "origin_days": list(spec.origins),
                                       "forecast_information": "dated sales through each origin; no future realized covariates"},
            "models": [{"name": model.name, "label": model.label, "version": model.version,
                        "definition": model.definition, "missing_policy": model.missing_policy} for model in BASELINES],
            "folds": [fold.manifest_entry() for fold in source.folds],
            "prediction_schema": schema_entries(SCORED_SCHEMA),
            "scoring": {"keys": ["cohort", "model", "model_version", "fold_id", *SCORED_SCHEMA.names[4:8]],
                        "target": "units_sold (scoring only)", "observations_per_model": expected_per_model,
                        "total_prediction_rows": scored.num_rows,
                        "metrics": {name: EVALUATION_METRICS[name] for name in ("MAE", "RMSE", "WAPE", "bias")},
                        "aggregation": "pooled observation-level errors, equally weighted scored observations; WAPE is a ratio of sums",
                        "missing_label_policy": "reject incomplete frozen labels; shared generic evaluator reports missing-label coverage"},
            "plot_selection": {"rule": "minimum and maximum zero proportion among recorded first-fold history days; lexical series tie-break; select distinct series",
                               "examples": examples, "history_days_displayed": DEFAULT_HORIZON},
            "environment": {"python": python_version(), "numpy": np.__version__, "pandas": pd.__version__,
                            "pyarrow": pa.__version__, "matplotlib": matplotlib.__version__},
            "execution_metadata": {"path": "execution.json", "included_in_deterministic_checksums": False},
            "artifacts": artifacts,
        }
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if output.exists() and tree_files(output) - {"execution.json"} != tree_files(staged):
            raise DatasetError("Existing deterministic evaluation artifacts are missing or unexpected.")
        publish_result(staged, output, manifest)
    execution = {
        "started_at_utc": started.isoformat(), "completed_at_utc": datetime.now(UTC).isoformat(),
        "elapsed_seconds": time.perf_counter() - timer,
        "peak_process_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (2**20 if sys.platform == "darwin" else 1024),
        "deterministic_output_bytes": sum(item["size_bytes"] for item in artifacts.values()) + (output / "manifest.json").stat().st_size,
        "prediction_rows": scored.num_rows,
    }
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
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    root = args.bundle_dir or Path(f"data/processed/m5-pipeline-{args.cohort}")
    output = args.output_dir or DEFAULT_OUTPUT / args.cohort
    try:
        manifest = run_experiment(root, output, COHORTS[args.cohort])
    except (DatasetError, OSError, pa.ArrowException) as exc:
        parser.exit(2, f"Baseline evaluation rejected: {exc}\n")
    print(f"{args.cohort}: {manifest['scoring']['observations_per_model']:,} observed validation targets per model, "
          f"{manifest['scoring']['total_prediction_rows']:,} scored predictions")
    print(f"Results: {output}")


if __name__ == "__main__":
    main()
