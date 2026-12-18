"""Reproduce development-only M5 exploratory analysis and chart artifacts."""

import argparse
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5.dataset import VALIDATION, DatasetError, file_metadata
from ml.m5.eda_stats import analyze
from ml.m5.preprocess import OUTPUT_SCHEMA, SCHEMA_VERSION


DEFAULT_PREPARED = Path("data/processed/m5-prepared")
DEFAULT_REPORTS = Path("data/reports/m5-eda")
DEVELOPMENT_PATH = "development/sales.parquet"


def load_development(prepared: Path = DEFAULT_PREPARED) -> tuple[pd.DataFrame, dict]:
    """Read one verified development artifact; never discover Parquet files recursively."""
    prepared = prepared.resolve()
    try:
        manifest_path = prepared / "manifest.json"
        if manifest_path.resolve() != manifest_path:
            raise DatasetError("Development manifest must use its declared path.")
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
        if (manifest["schema_version"] != SCHEMA_VERSION or manifest["schema"] != [
            {"name": field.name, "type": str(field.type), "nullable": field.nullable} for field in OUTPUT_SCHEMA
        ]):
            raise DatasetError("Unsupported preprocessing manifest schema.")
        development = manifest["artifacts"]["development"]
        if (development["path"] != DEVELOPMENT_PATH or development["source_file"] != VALIDATION
                or development["role"] != "initial development history"):
            raise DatasetError("EDA requires the declared validation-history development artifact.")
        cutoff = manifest["parameters"]["development_cutoff"]
        day_range = development["day_range"]
        if (day_range["first"] != "d_1" or cutoff != day_range["last"]
                or cutoff != f"d_{day_range['days_per_series']}"
                or not 1 <= day_range["days_per_series"] <= 1913):
            raise DatasetError("Invalid development history boundary in preprocessing manifest.")
        path = prepared / DEVELOPMENT_PATH
        # Reject aliases outside the declared development path before opening any sales bytes.
        if path.resolve() != path or path.stat().st_size != development["size_bytes"]:
            raise DatasetError("Development artifact path or byte length differs from the manifest.")
        actual = file_metadata(path)
        if actual["sha256"] != development["sha256"]:
            raise DatasetError("Development artifact checksum differs from the manifest.")
        with pq.ParquetFile(path) as parquet:
            if not parquet.schema_arrow.equals(OUTPUT_SCHEMA):
                raise DatasetError("Unexpected development artifact schema.")
            frame = parquet.read().to_pandas()
        frame["date"] = pd.to_datetime(frame["date"], errors="raise")
        frame = frame.sort_values(["series_id", "date"], ignore_index=True)
        pairs = set(zip(frame["store_id"], frame["item_id"], strict=True))
        expected_pairs = {(row["store_id"], row["item_id"]) for row in manifest["subset"]["series"]}
        if (frame.empty or pairs != expected_pairs or len(frame) != development["row_count"]
                or frame["series_id"].nunique() != development["series_count"]
                or frame.duplicated(["series_id", "date"]).any()):
            raise DatasetError("Development series or row coverage differs from the manifest.")
        if not (frame["series_id"].eq(frame["item_id"] + "_" + frame["store_id"])
                & frame["source_id"].eq(frame["series_id"] + "_validation")).all():
            raise DatasetError("Development contains a source ID outside validation history.")
        expected_dates = pd.date_range(development["date_coverage"]["start"], development["date_coverage"]["end"])
        expected_days = [f"d_{index}" for index in range(1, day_range["days_per_series"] + 1)]
        if len(expected_dates) != len(expected_days):
            raise DatasetError("Development date coverage differs from its source-day boundary.")
        for _, group in frame.groupby("series_id", sort=False):
            if not pd.DatetimeIndex(group["date"]).equals(expected_dates) or group["day_id"].tolist() != expected_days:
                raise DatasetError("Development contains incomplete or out-of-bound chronological observations.")
        if (frame["units_sold"].isna().any() or frame["units_sold"].lt(0).any()
                or int(frame["units_sold"].sum()) != development["units_sold_total"]
                or int(frame["units_sold"].eq(0).sum()) != development["zero_sales_rows"]
                or int(frame["sell_price"].isna().sum()) != development["missing_values_by_column"]["sell_price"]):
            raise DatasetError("Development sales/price observations differ from verified totals.")
    except (OSError, KeyError, TypeError, ValueError, pa.ArrowException) as exc:
        if isinstance(exc, DatasetError):
            raise
        raise DatasetError(f"Cannot load verified development data: {type(exc).__name__}.") from exc
    context = {"development_path": DEVELOPMENT_PATH, "source_file": VALIDATION,
               "development_sha256": actual["sha256"], "preprocessing_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
               "date_coverage": development["date_coverage"], "day_range": day_range,
               "subset": manifest["subset"], "series_count": development["series_count"],
               "stores": sorted(frame["store_id"].unique().tolist()), "categories": sorted(frame["category_id"].unique().tolist())}
    return frame, context


def publish(staged: Path, output: Path) -> None:
    if output.exists():
        # Deterministic repetition validates existing outputs without overwriting user files.
        expected = {path.name for path in staged.iterdir()}
        existing = {path.name for path in output.iterdir()}
        if expected != existing or any((output / name).is_symlink() or not (output / name).is_file()
                                       for name in existing) or any(
                file_metadata(staged / name)["sha256"] != file_metadata(output / name)["sha256"] for name in expected):
            raise DatasetError(f"EDA output exists with different contents: {output}. Choose a new output directory.")
    else:
        staged.rename(output)


def run_eda(prepared: Path = DEFAULT_PREPARED, output: Path = DEFAULT_REPORTS) -> dict:
    from ml.m5.eda_charts import make_charts, matplotlib_version

    output = output.resolve()
    repository_data = Path(__file__).resolve().parents[2] / "data"
    if any(output.is_relative_to(root.resolve()) or root.resolve().is_relative_to(output)
           for root in (prepared, repository_data / "raw", repository_data / "processed")):
        raise DatasetError("EDA reports must be outside raw and processed source directories.")
    frame, context = load_development(prepared)
    summary, tables = analyze(frame)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".m5-eda-", dir=output.parent) as temporary:
        staged = Path(temporary) / "report"
        staged.mkdir()
        for name, table in tables.items():
            table.to_csv(staged / f"{name}.csv", index=False, float_format="%.10g", lineterminator="\n")
        make_charts(frame, summary, tables, context, staged)
        report = {"schema_version": 1, "scope": "development subset only", "input": context,
                  "versions": {"numpy": np.__version__, "pandas": pd.__version__, "pyarrow": pa.__version__,
                               "matplotlib": matplotlib_version},
                  "statistics": summary,
                  "artifacts": {path.name: file_metadata(path) for path in sorted(staged.iterdir()) if path.is_file()}}
        (staged / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        if (file_metadata(prepared / DEVELOPMENT_PATH)["sha256"] != context["development_sha256"]
                or file_metadata(prepared / "manifest.json")["sha256"] != context["preprocessing_manifest_sha256"]):
            raise DatasetError("Development source changed during EDA.")
        publish(staged, output)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-dir", type=Path, default=DEFAULT_PREPARED)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_REPORTS)
    args = parser.parse_args()
    try:
        report = run_eda(args.prepared_dir, args.output_dir)
    except (DatasetError, OSError) as exc:
        parser.exit(2, f"M5 EDA rejected: {exc}\n")
    stats = report["statistics"]
    print(f"Analyzed {stats['observations']:,} development observations across {stats['series_count']} series.")
    print(f"Reports and charts: {args.output_dir}")


if __name__ == "__main__":
    main()
