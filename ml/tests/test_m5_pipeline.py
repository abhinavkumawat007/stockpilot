"""End-to-end development-only orchestration tests using synthetic M5-shaped CSVs."""

import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.m5 import pipeline
from ml.m5.backtest import generate_folds, load_verified_features, prepare_forecast_inputs, prepare_validation_targets
from ml.m5.dataset import (CALENDAR, CALENDAR_COLUMNS, EVALUATION, PRICE_COLUMNS, PRICES, SALES_IDS,
                           SUBMISSION, VALIDATION, DatasetError, development_files, file_metadata, select_stratified_series)
from ml.m5.features import feature_schema
from ml.m5.inspect import inspect_dataset, write_report
from ml.m5.preprocess import preprocess
from test_m5_preprocessing import write_csv


@pytest.fixture
def diverse_source(tmp_path):
    root = tmp_path / "synthetic-development"
    root.mkdir()
    days = 90
    calendar = []
    for index in range(days):
        when = date(2020, 1, 4) + timedelta(days=index)
        calendar.append((when.isoformat(), index // 7 + 1, when.strftime("%A"), (when.weekday() + 2) % 7 + 1,
                         when.month, when.year, f"d_{index + 1}", "", "", "", "", 1, 0, 0))
    write_csv(root / CALENDAR, CALENDAR_COLUMNS, calendar)
    sales, prices = [], []
    for state in ("CA", "TX", "WI"):
        store = f"{state}_SYNTH"
        for category in ("SYNTH_A", "SYNTH_B", "SYNTH_C"):
            for dept in (0, 1):
                department = f"{category}_{dept}"
                for number in (0, 1):
                    item = f"{department}_{number}"
                    values = [0 if day < 7 else (day + dept + number) % 6 for day in range(days)]
                    sales.append((f"{item}_{store}_validation", item, department, category, store, state, *values))
                    prices.extend((store, item, week, "2.2500") for week in range(2, 14))
    write_csv(root / VALIDATION, (*SALES_IDS, *(f"d_{i+1}" for i in range(days))), sales)
    write_csv(root / PRICES, PRICE_COLUMNS, prices)
    # These are deliberately invalid CSV files. Neither may be opened in this workflow.
    (root / EVALUATION).write_bytes(b"SEALED SYNTHETIC TEST SENTINEL")
    (root / SUBMISSION).write_bytes(b"UNUSED SYNTHETIC SUBMISSION")
    return root


def execute(root, output, **kwargs):
    return pipeline.run_pipeline(root, output, origins=(6, 34, 62), horizon=28,
                                 sales_chunk_rows=8, narrow_chunk_rows=50, batch_series=4, **kwargs)


def fingerprint(root):
    return {str(p.relative_to(root)): file_metadata(p) for p in root.rglob("*") if p.is_file()}


def test_stratified_allocation_is_stable_and_covers_metadata():
    metadata = {(f"STORE_{s}", f"ITEM_{c}_{d}_{i}"): (f"CAT_{c}", f"DEPT_{c}_{d}")
                for s in range(3) for c in range(3) for d in range(2) for i in range(3)}
    a = select_stratified_series(metadata, size=20, seed=42)
    assert a == select_stratified_series(dict(reversed(list(metadata.items()))), size=20, seed=42)
    assert a != select_stratified_series(metadata, size=20, seed=43)
    assert len(a) == len(set(a)) == 20
    assert len({key[0] for key in a}) == 3
    assert len({metadata[key][0] for key in a}) == 3
    assert len({metadata[key][1] for key in a}) == 6
    with pytest.raises(DatasetError):
        select_stratified_series(metadata, size=55)


def test_end_to_end_cohorts_holdout_safety_idempotence_and_schema(diverse_source, tmp_path, monkeypatch):
    raw_before = {p.name: (p.stat().st_ino, p.stat().st_size, p.stat().st_mtime_ns) for p in diverse_source.iterdir()}
    original_open, original_read_csv, original_parquet = Path.open, pd.read_csv, pq.ParquetFile

    def check_path(path):
        parts = Path(path).parts
        assert EVALUATION not in parts and SUBMISSION not in parts and "holdout" not in parts

    def open_path(path, *args, **kwargs):
        check_path(path)
        return original_open(path, *args, **kwargs)

    def read_csv(path, *args, **kwargs):
        check_path(path)
        return original_read_csv(path, *args, **kwargs)

    def parquet(path, *args, **kwargs):
        check_path(path)
        return original_parquet(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_path)
    monkeypatch.setattr(pd, "read_csv", read_csv)
    monkeypatch.setattr(pq, "ParquetFile", parquet)
    light, diverse = tmp_path / "light", tmp_path / "diverse"
    lm = execute(diverse_source, light, cohort="lightweight", series_count=3)
    dm = execute(diverse_source, diverse, cohort="diverse", series_count=20)
    assert lm["development"]["row_count"] == 270 and dm["development"]["row_count"] == 1800
    assert len(lm["cohort"]["characteristics"]["stores"]) == 1
    assert len(dm["cohort"]["characteristics"]["stores"]) == 3
    assert len(dm["cohort"]["characteristics"]["categories"]) == 3
    assert len(dm["cohort"]["characteristics"]["departments"]) == 6
    assert dm["development"]["missing_values_by_column"]["sell_price"] == 140
    assert [f["validation_rows"] for f in dm["folds"]] == [560] * 3
    assert dm["feature_count"] == lm["feature_count"] == 38
    assert not (diverse / "prepared/holdout").exists() and not (diverse / "eda").exists()
    previous = fingerprint(diverse)
    assert execute(diverse_source, diverse, cohort="diverse", series_count=20) == dm
    assert fingerprint(diverse) == previous
    light_table, light_config, _ = load_verified_features(light / "prepared", light / "features")
    table, config, _ = load_verified_features(diverse / "prepared", diverse / "features")
    assert light_table.schema.equals(table.schema) and table.schema.equals(feature_schema(config))
    assert config == light_config
    for fold in generate_folds(table, (6, 34, 62), 28):
        inputs = prepare_forecast_inputs(table, fold, config)
        targets = prepare_validation_targets(table, fold)
        assert inputs.prediction_inputs.num_rows == targets.num_rows == 560
        assert "lag_1" not in inputs.prediction_inputs.column_names
        # Perturb every future feature/target without changing the legal origin context.
        future_indices = {i for rows in fold.series_rows for i in range(rows.validation_start, rows.validation_stop)}
        for name, replacement in (("units_sold", 99999), ("lag_1", 123456)):
            index = table.schema.get_field_index(name)
            values = [replacement if i in future_indices else value for i, value in enumerate(table[name].to_pylist())]
            changed = table.set_column(index, table.schema.field(name), pa.array(values, type=table.schema.field(name).type))
            after = prepare_forecast_inputs(changed, fold, config)
            assert inputs.history_inputs.equals(after.history_inputs)
            assert inputs.history_targets.equals(after.history_targets)
            assert inputs.prediction_inputs.equals(after.prediction_inputs)
    assert raw_before == {p.name: (p.stat().st_ino, p.stat().st_size, p.stat().st_mtime_ns) for p in diverse_source.iterdir()}


def test_existing_configuration_corruption_and_missing_artifacts_rejected(diverse_source, tmp_path):
    output = tmp_path / "pipeline"
    manifest = execute(diverse_source, output, series_count=2)
    with pytest.raises(DatasetError, match="configuration"):
        execute(diverse_source, output, series_count=3)
    assert json.loads((output / "manifest.json").read_text()) == manifest
    artifact = output / "features/features.parquet"
    original = artifact.read_bytes()
    artifact.write_bytes(b"x" + original[1:])
    with pytest.raises(DatasetError, match="checksum mismatch"):
        execute(diverse_source, output, series_count=2)
    assert artifact.read_bytes()[0:1] == b"x"
    artifact.write_bytes(original)
    (output / "backtest/folds.json").unlink()
    with pytest.raises(DatasetError, match="incomplete or unexpected"):
        execute(diverse_source, output, series_count=2)
    assert not (output / "backtest/folds.json").exists()


def test_reference_and_stratification_configuration_mismatches(diverse_source, tmp_path):
    report = inspect_dataset(diverse_source, development_only=True, stratified_size=20,
                             sales_chunk_rows=8, narrow_chunk_rows=50)
    reference = tmp_path / "inspection.json"
    write_report(report, reference, diverse_source)
    with pytest.raises(DatasetError, match="selection differs"):
        preprocess(diverse_source, reference, tmp_path / "invalid", development_only=True)
    with pytest.raises(DatasetError, match="fingerprint differs"):
        # Change synthetic development bytes, never the actual source data.
        with (diverse_source / VALIDATION).open("a") as stream:
            stream.write("\n")
        execute(diverse_source, tmp_path / "stale", series_count=2, reference_inspection=reference)
    assert not (tmp_path / "invalid").exists() and not (tmp_path / "stale").exists()


def test_partial_stage_failure_is_not_published(diverse_source, tmp_path, monkeypatch):
    output = tmp_path / "pipeline"
    def fail(*args, **kwargs):
        raise DatasetError("Synthetic stage failure")
    monkeypatch.setattr(pipeline, "run_backtest", fail)
    with pytest.raises(DatasetError, match="Synthetic stage failure"):
        execute(diverse_source, output, series_count=2)
    assert not output.exists()
    assert not list(tmp_path.glob(".m5-pipeline-*"))


def test_development_input_alias_is_rejected_without_opening_holdout(diverse_source):
    path = diverse_source / VALIDATION
    path.unlink()
    path.symlink_to(diverse_source / EVALUATION)
    with pytest.raises(DatasetError, match="aliased development"):
        development_files(diverse_source)


def test_optional_eda_produces_report_without_copying_holdout(diverse_source, tmp_path):
    output = tmp_path / "reported"
    manifest = execute(diverse_source, output, series_count=2, include_eda=True)
    assert (output / "eda/summary.json").is_file()
    assert len(list((output / "eda").glob("*.png"))) == 9
    assert "eda/summary.json" in manifest["artifacts"]
    assert not (output / "prepared/holdout").exists()


def test_unsupported_preprocessing_manifest_rejected(diverse_source, tmp_path):
    output = tmp_path / "pipeline"
    execute(diverse_source, output, series_count=2)
    path = output / "prepared/manifest.json"
    manifest = json.loads(path.read_text())
    manifest["schema_version"] = 99
    path.write_text(json.dumps(manifest))
    # The original feature manifest remains bound to the old schema; no invalid
    # upstream version may be accepted for future model input generation.
    with pytest.raises(DatasetError, match="preprocessing manifest schema"):
        load_verified_features(output / "prepared", output / "features")
