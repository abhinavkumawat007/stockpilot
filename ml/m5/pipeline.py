"""Orchestrate and audit the M5 development research pipeline as one atomic run."""

import argparse
import hashlib
import json
import shutil
import tempfile
from datetime import date
from pathlib import Path
from platform import python_version

import pyarrow as pa

from ml.m5.backtest import (BACKTEST_VERSION, DEFAULT_HORIZON, DEFAULT_ORIGINS,
                            availability_contract, run_backtest)
from ml.m5.dataset import COMPETITION_URL, DatasetError, development_files, file_metadata
from ml.m5.eda import run_eda
from ml.m5.features import FEATURE_VERSION, FeatureConfig, contracts, run_features
from ml.m5.inspect import inspect_dataset, write_report
from ml.m5.preprocess import SCHEMA_VERSION, preprocess, publish_result


PIPELINE_VERSION = 1
DEFAULT_RAW = Path("data/raw/m5-forecasting-accuracy")


def read_reference(path: Path | None, acquired_on: date | None) -> tuple[dict | None, str | None, date | None]:
    """Use only acquisition provenance and relevant input fingerprints from the historical report."""
    if path is None:
        return None, None, acquired_on
    try:
        if path.suffix != ".json" or path.is_symlink():
            raise DatasetError("Reference inspection must be an actual JSON report.")
        content = path.read_bytes()
        report = json.loads(content)
        source = report["source"]
        if source["competition_url"] != COMPETITION_URL:
            raise DatasetError("Reference inspection provenance differs from M5 Accuracy.")
        reference_date = date.fromisoformat(source["acquired_on"]) if source["acquired_on"] else None
        if acquired_on and reference_date and acquired_on != reference_date:
            raise DatasetError("Acquisition date differs from the reference inspection.")
        return report, hashlib.sha256(content).hexdigest(), acquired_on or reference_date
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, DatasetError):
            raise
        raise DatasetError("Invalid reference inspection report.") from exc


def tree_files(root: Path) -> set[str]:
    """Enumerate metadata only and reject aliases or sealed paths before hashing."""
    files = set()
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if path.is_symlink() or "holdout" in relative.parts:
            raise DatasetError(f"Unexpected alias or holdout path in pipeline output: {relative}.")
        if path.is_file():
            files.add(relative.as_posix())
        elif not path.is_dir():
            raise DatasetError(f"Unexpected pipeline output entry: {relative}.")
    return files


def verify_lineage(root: Path, inspection: dict, prepared: dict, features: dict, backtest: dict,
                   config: FeatureConfig, origins: tuple[int, ...], horizon: int) -> None:
    """Check the dependency chain and per-fold contract before publishing the bundle."""
    dev = prepared["artifacts"]["development"]
    feature = features["artifacts"]["features"]
    folds = backtest["artifacts"]["folds"]
    if (inspection.get("schema_version") != 1 or inspection.get("scope") != "development_only"
            or prepared["schema_version"] != SCHEMA_VERSION or not prepared["parameters"].get("development_only")
            or set(prepared["artifacts"]) != {"development"}
            or features["schema_version"] != FEATURE_VERSION or backtest["schema_version"] != BACKTEST_VERSION):
        raise DatasetError("Unsupported or non-development pipeline manifest version or scope.")
    inspect_hash = file_metadata(root / "inspection.json")["sha256"]
    prep_hash = file_metadata(root / "prepared/manifest.json")["sha256"]
    feature_hash = file_metadata(root / "features/manifest.json")["sha256"]
    if (prepared["inspection_report_sha256"] != inspect_hash
            or prepared["subset"]["series"] != inspection["subset"]["series"]
            or set(prepared["source_files"]) != set(inspection["files"])):
        raise DatasetError("Inspection and preprocessing lineage disagree.")
    for name, source in prepared["source_files"].items():
        if any(source[key] != inspection["files"][name][key] for key in ("sha256", "size_bytes")):
            raise DatasetError("Preprocessing source fingerprint differs from inspected source.")
    if (features["input"]["preprocessing_manifest_sha256"] != prep_hash
            or features["input"]["development_sha256"] != dev["sha256"]
            or features["input"]["subset"] != prepared["subset"]
            or features["schema"] != [column.manifest_entry() for column in contracts(config)]
            or features["configuration"]["lags"] != list(config.lags)
            or features["configuration"]["windows"] != list(config.windows)
            or any(feature[key] != dev[key] for key in ("row_count", "series_count", "date_coverage", "units_sold_total",
                                                        "zero_sales_rows", "unique_series_date_count"))):
        raise DatasetError("Feature artifact lineage, schema or preserved observations disagree.")
    if (backtest["input"]["development"] != features["input"]
            or backtest["input"]["feature_manifest_sha256"] != feature_hash
            or backtest["input"]["feature_sha256"] != feature["sha256"]
            or backtest["configuration"]["origin_days"] != list(origins)
            or backtest["configuration"]["forecast_horizon_days"] != horizon
            or backtest["feature_schema_and_availability"] != availability_contract(config)):
        raise DatasetError("Backtest lineage or forecast-origin availability contract disagrees.")
    count = dev["series_count"]
    if (len(backtest["fold_summary"]) != len(origins) or folds["fold_count"] != len(origins)
            or any(fold["series_count"] != count or fold["training_rows"] != origin * count
                   or fold["validation_rows"] != horizon * count
                   for fold, origin in zip(backtest["fold_summary"], origins, strict=True))):
        raise DatasetError("Backtest fold counts differ from the requested temporal contract.")
    for folder, artifact in (("prepared", dev), ("features", feature), ("backtest", folds)):
        disk = file_metadata(root / folder / artifact["path"])
        if any(disk[key] != artifact[key] for key in ("sha256", "size_bytes")):
            raise DatasetError(f"Stored {folder} artifact differs from its manifest.")


def run_pipeline(directory: Path = DEFAULT_RAW, output: Path | None = None, *, cohort: str = "lightweight",
                 series_count: int | None = None, seed: int = 0, acquired_on: date | None = None,
                 reference_inspection: Path | None = None, sales_chunk_rows: int = 128,
                 narrow_chunk_rows: int = 50_000, batch_series: int = 8, include_eda: bool = False,
                 feature_config: FeatureConfig = FeatureConfig(), origins: tuple[int, ...] = DEFAULT_ORIGINS,
                 horizon: int = DEFAULT_HORIZON) -> dict:
    if cohort not in ("lightweight", "diverse"):
        raise DatasetError("Cohort must be lightweight or diverse.")
    count = (20 if cohort == "lightweight" else 100) if series_count is None else series_count
    if type(count) is not int or count < 1 or type(seed) is not int:
        raise DatasetError("Cohort count must be positive and seed must be an integer.")
    directory = directory.resolve()
    output = (output or Path(f"data/processed/m5-pipeline-{cohort}")).resolve()
    repo = Path(__file__).resolve().parents[2]
    protected = (directory, repo / "data/raw", repo / "data/processed/m5-prepared",
                 repo / "data/processed/m5-features", repo / "data/processed/m5-backtest", repo / "data/reports/m5-eda")
    if any(output.is_relative_to(root.resolve()) or root.resolve().is_relative_to(output) for root in protected):
        raise DatasetError("Pipeline output must be separate from source and original artifact directories.")
    if reference_inspection is not None and reference_inspection.resolve().is_relative_to(output):
        raise DatasetError("Reference inspection must be outside the pipeline output.")
    reference, reference_hash, acquired_on = read_reference(reference_inspection, acquired_on)
    settings = {"cohort": cohort, "series_count": count, "seed": seed,
                "selection_version": "strata-round-robin-sha256-v1" if cohort == "diverse" else "lexicographic-v1",
                "sales_chunk_rows": sales_chunk_rows, "narrow_chunk_rows": narrow_chunk_rows, "batch_series": batch_series,
                "lags": list(feature_config.lags), "windows": list(feature_config.windows),
                "origin_days": list(origins), "forecast_horizon_days": horizon, "include_eda": include_eda,
                "reference_inspection_sha256": reference_hash, "acquired_on": acquired_on.isoformat() if acquired_on else None}
    if output.exists():
        manifest_path = output / "manifest.json"
        if not output.is_dir() or not manifest_path.is_file() or manifest_path.is_symlink():
            raise DatasetError("Incomplete pipeline output exists; choose a new directory.")
        tree_files(output)
        try:
            existing = json.loads(manifest_path.read_bytes())
        except (OSError, ValueError) as exc:
            raise DatasetError("Existing pipeline manifest is invalid.") from exc
        if existing.get("schema_version") != PIPELINE_VERSION or existing.get("configuration") != settings:
            raise DatasetError("Existing pipeline configuration or version differs; choose a new output directory.")
    files = development_files(directory)
    initial = {name: file_metadata(path) for name, path in files.items()}
    if reference is not None:
        try:
            if any(any(initial[name][key] != reference["files"][name][key] for key in ("size_bytes", "sha256")) for name in files):
                raise DatasetError("Development source fingerprint differs from the reference inspection.")
        except (KeyError, TypeError) as exc:
            raise DatasetError("Reference inspection lacks development source fingerprints.") from exc
    stratified_size = count if cohort == "diverse" else None
    per_store = count if cohort == "lightweight" else 20
    selection = {"max_stores": 1, "max_items_per_store": per_store,
                 "stratified_size": stratified_size, "selection_seed": seed, "development_only": True}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".m5-pipeline-", dir=output.parent) as temporary:
        staged = Path(temporary) / "pipeline"
        staged.mkdir()
        source = (reference["source"]["description"] if reference is not None else
                  "Local files declared to be from the official Kaggle M5 Accuracy competition")
        inspection = inspect_dataset(directory, acquired_on=acquired_on, source=source,
                                     sales_chunk_rows=sales_chunk_rows, narrow_chunk_rows=narrow_chunk_rows, **selection)
        if inspection["subset"]["series_count"] != count:
            raise DatasetError("Observed cohort size differs from the requested series count.")
        write_report(inspection, staged / "inspection.json", directory)
        prepared = preprocess(directory, staged / "inspection.json", staged / "prepared", batch_series=batch_series, **selection)
        features = run_features(staged / "prepared", staged / "features", feature_config)
        backtest = run_backtest(staged / "prepared", staged / "features", staged / "backtest", origins, horizon)
        verify_lineage(staged, inspection, prepared, features, backtest, feature_config, origins, horizon)
        if include_eda:
            # The reporting utility intentionally keeps reports outside processed-source directories.
            with tempfile.TemporaryDirectory(prefix=".m5-pipeline-eda-") as reports:
                report_dir = Path(reports) / "eda"
                run_eda(staged / "prepared", report_dir)
                shutil.copytree(report_dir, staged / "eda")
        if any(file_metadata(path) != initial[name] for name, path in files.items()):
            raise DatasetError("Raw development source changed during the pipeline.")
        if reference_inspection is not None and file_metadata(reference_inspection)["sha256"] != reference_hash:
            raise DatasetError("Reference inspection changed during the pipeline.")
        artifacts = {path: {"path": path, **file_metadata(staged / path)} for path in sorted(tree_files(staged))}
        development = prepared["artifacts"]["development"]
        manifest = {
            "schema_version": PIPELINE_VERSION, "processing_version": "m5-development-pipeline-v1", "scope": "development_only",
            "configuration": settings, "versions": {"python": python_version(), "pyarrow": pa.__version__},
            "source": inspection["source"], "development_inputs": initial,
            "cohort": prepared["subset"], "development": {key: development[key] for key in (
                "row_count", "date_coverage", "unique_series_date_count", "units_sold_total", "zero_sales_rows", "missing_values_by_column")},
            "feature_count": features["artifacts"]["features"]["generated_feature_count"],
            "folds": backtest["fold_summary"], "evaluation_holdout": "excluded; no evaluation sales file opened",
            "artifacts": artifacts,
        }
        (staged / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if output.exists() and tree_files(output) != tree_files(staged):
            raise DatasetError("Existing pipeline artifacts are incomplete or unexpected; choose a new output directory.")
        publish_result(staged, output, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--cohort", choices=("lightweight", "diverse"), default="lightweight")
    parser.add_argument("--series-count", type=int)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--acquired-on", type=date.fromisoformat)
    parser.add_argument("--reference-inspection", type=Path)
    parser.add_argument("--sales-chunk-rows", type=int, default=128)
    parser.add_argument("--narrow-chunk-rows", type=int, default=50_000)
    parser.add_argument("--batch-series", type=int, default=8)
    parser.add_argument("--eda", action="store_true")
    args = parser.parse_args()
    try:
        manifest = run_pipeline(args.data_dir, args.output_dir, cohort=args.cohort, series_count=args.series_count,
                                seed=args.seed, acquired_on=args.acquired_on, reference_inspection=args.reference_inspection,
                                sales_chunk_rows=args.sales_chunk_rows, narrow_chunk_rows=args.narrow_chunk_rows,
                                batch_series=args.batch_series, include_eda=args.eda)
    except (DatasetError, OSError, pa.ArrowException) as exc:
        parser.exit(2, f"M5 pipeline rejected: {exc}\n")
    print(f"{args.cohort}: {manifest['cohort']['characteristics']['series_count']} series, "
          f"{manifest['development']['row_count']:,} observations, {manifest['feature_count']} features")
    print(f"Validated {len(manifest['folds'])} fixed-origin folds. Manifest: "
          f"{args.output_dir or Path(f'data/processed/m5-pipeline-{args.cohort}')}/manifest.json")


if __name__ == "__main__":
    main()
