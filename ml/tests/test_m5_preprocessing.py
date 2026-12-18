"""Preprocessing tests use only explicitly synthetic M5-shaped CSVs."""

import csv
import json
from datetime import date, timedelta
from decimal import Decimal

import pyarrow.parquet as pq
import pytest

from ml.m5.dataset import CALENDAR, CALENDAR_COLUMNS, EVALUATION, PRICE_COLUMNS, PRICES, SALES_IDS, VALIDATION, DatasetError, file_metadata
from ml.m5.inspect import inspect_dataset, write_report
from ml.m5.preprocess import OUTPUT_SCHEMA, preprocess


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        return next(reader), list(reader)


def change_cell(path, row, column, replacement):
    columns, values = read_csv(path)
    values[row][columns.index(column)] = replacement
    write_csv(path, columns, values)


def duplicate_first_row(path):
    columns, rows = read_csv(path)
    write_csv(path, columns, [*rows, rows[0]])


@pytest.fixture
def synthetic(tmp_path):
    root = tmp_path / "synthetic-m5"
    root.mkdir()
    calendar = []
    for index in range(10):
        when = date(2020, 1, 3) + timedelta(days=index)
        week = 1 if index == 0 else 2 if index < 8 else 3
        events = ("Festival", "Cultural", "", "") if index == 1 else ("Partial", "", "", "") if index == 2 else ("", "", "", "")
        calendar.append((when.isoformat(), week, when.strftime("%A"), (when.weekday() + 2) % 7 + 1,
                         when.month, when.year, f"d_{index + 1}", *events, 1, 0, 0))
    write_csv(root / CALENDAR, CALENDAR_COLUMNS, calendar)
    series = [("STORE_B", "ITEM_B", (2, 0, 4)), ("STORE_A", "ITEM_B", (7, 0, 900000)), ("STORE_A", "ITEM_A", (0, 5, 2))]
    def row(store, item, split, values):
        return (f"{item}_{store}_{split}", item, "SYNTH_DEPT", "SYNTH_CAT", store, "SYNTH_STATE", *values)
    write_csv(root / VALIDATION, (*SALES_IDS, "d_1", "d_2", "d_3"),
              [row(store, item, "validation", values) for store, item, values in series])
    write_csv(root / EVALUATION, (*SALES_IDS, "d_1", "d_2", "d_3", "d_4", "d_5"),
              [row(store, item, "evaluation", (*values, 99, 0)) for store, item, values in reversed(series)])
    write_csv(root / PRICES, PRICE_COLUMNS, [
        ("STORE_A", "ITEM_A", 1, "1.25"), ("STORE_A", "ITEM_B", 2, ""),
        ("STORE_A", "ITEM_A", 3, "9.99"), ("STORE_B", "ITEM_B", 2, "2.125"),
    ])
    return root


def inspection(root, tmp_path):
    report_path = tmp_path / "verified.json"
    report = inspect_dataset(root, source="Explicitly synthetic test fixture", sales_chunk_rows=1, narrow_chunk_rows=2)
    write_report(report, report_path, root)
    return report_path


def run(root, tmp_path, output_name="prepared", **options):
    report = inspection(root, tmp_path)
    output = tmp_path / output_name
    manifest = preprocess(root, report, output, batch_series=1, **options)
    return output, manifest


def test_exact_reshape_joins_and_temporal_separation(synthetic, tmp_path):
    output, manifest = run(synthetic, tmp_path)
    development = pq.read_table(output / "development/sales.parquet")
    holdout = pq.read_table(output / "holdout/sales.parquet")
    assert development.schema == holdout.schema == OUTPUT_SCHEMA
    assert development.num_rows == 6 and holdout.num_rows == 4
    assert set(development["series_id"].to_pylist()) == {"ITEM_A_STORE_A", "ITEM_B_STORE_A"}
    assert set(holdout["series_id"].to_pylist()) == set(development["series_id"].to_pylist())
    rows = {(r["item_id"], r["day_id"]): r for r in development.to_pylist()}
    assert rows[("ITEM_A", "d_1")]["units_sold"] == 0
    assert rows[("ITEM_A", "d_1")]["sell_price"] == Decimal("1.2500")
    assert rows[("ITEM_A", "d_1")]["price_record_present"] is True
    assert rows[("ITEM_A", "d_2")]["units_sold"] == 5
    assert rows[("ITEM_A", "d_2")]["sell_price"] is None
    assert rows[("ITEM_A", "d_2")]["price_record_present"] is False
    assert rows[("ITEM_B", "d_2")]["units_sold"] == 0
    assert rows[("ITEM_B", "d_2")]["sell_price"] is None
    assert rows[("ITEM_B", "d_2")]["price_record_present"] is True
    assert rows[("ITEM_B", "d_3")]["units_sold"] == 900000
    assert rows[("ITEM_A", "d_1")]["date"] == date(2020, 1, 3)
    assert rows[("ITEM_A", "d_1")]["event_status_1"] == "absent"
    assert rows[("ITEM_A", "d_2")]["event_status_1"] == "present"
    assert rows[("ITEM_A", "d_3")]["event_status_1"] == "unknown"
    assert rows[("ITEM_A", "d_3")]["event_name_1"] == "Partial"
    assert rows[("ITEM_A", "d_3")]["event_type_1"] is None
    assert rows[("ITEM_A", "d_1")]["snap_CA"] is True and rows[("ITEM_A", "d_1")]["snap_TX"] is False
    assert min(holdout["date"].to_pylist()) > max(development["date"].to_pylist())
    assert set(holdout["day_id"].to_pylist()) == {"d_4", "d_5"}
    assert set(holdout["units_sold"].to_pylist()) == {99, 0}
    assert all(value.endswith("_validation") for value in development["source_id"].to_pylist())
    assert all(value.endswith("_evaluation") for value in holdout["source_id"].to_pylist())
    assert manifest["price_index"]["selected_relevant_rows"] == 2  # future week excluded
    dev = manifest["artifacts"]["development"]
    assert dev["row_count"] == dev["expected_output_rows"] == dev["unique_series_date_count"] == 6
    assert dev["units_sold_total"] == 900014 and dev["zero_sales_rows"] == 2
    assert dev["missing_price_key_rows"] == 3 and dev["price_record_missing_value_rows"] == 2
    assert dev["missing_values_by_column"]["sell_price"] == 5
    assert manifest["artifacts"]["holdout"]["excluded_overlap_cells"] == 6
    for artifact in manifest["artifacts"].values():
        assert artifact["sha256"] == file_metadata(output / artifact["path"])["sha256"]
    assert json.loads((output / "manifest.json").read_text()) == manifest


def test_reproducibility_and_configurable_subset(synthetic, tmp_path):
    report = inspection(synthetic, tmp_path)
    a, b = tmp_path / "a", tmp_path / "b"
    first = preprocess(synthetic, report, a, batch_series=2, max_stores=2)
    second = preprocess(synthetic, report, b, batch_series=2, max_stores=2)
    assert first == second
    assert first["artifacts"]["development"]["row_count"] == 9
    assert first["artifacts"]["holdout"]["row_count"] == 6
    assert preprocess(synthetic, report, a, batch_series=2, max_stores=2) == first
    original = (a / "manifest.json").read_bytes()
    with pytest.raises(DatasetError, match="Output already exists with different contents"):
        preprocess(synthetic, report, a, batch_series=2, max_stores=1)
    assert (a / "manifest.json").read_bytes() == original


def test_conflicting_artifact_is_detected_without_replacement(synthetic, tmp_path):
    report = inspection(synthetic, tmp_path)
    output = tmp_path / "prepared"
    preprocess(synthetic, report, output)
    artifact = output / "development/sales.parquet"
    artifact.write_bytes(b"synthetic damaged output")
    with pytest.raises(DatasetError, match="Existing artifact checksum mismatch"):
        preprocess(synthetic, report, output)
    assert artifact.read_bytes() == b"synthetic damaged output"


@pytest.mark.parametrize("value", ["-1", "", "1.5", "bad", "1.0", "9007199254740992"])
def test_invalid_sales_rejected(synthetic, tmp_path, value):
    change_cell(synthetic / VALIDATION, 2, "d_1", value)
    report = inspection(synthetic, tmp_path)
    output = tmp_path / "prepared"
    with pytest.raises(DatasetError):
        preprocess(synthetic, report, output)
    assert not output.exists()


@pytest.mark.parametrize("filename", [VALIDATION, EVALUATION, PRICES, CALENDAR])
def test_duplicate_keys_rejected(synthetic, tmp_path, filename):
    duplicate_first_row(synthetic / filename)
    report = inspection(synthetic, tmp_path)
    with pytest.raises(DatasetError, match="[Dd]uplicate"):
        preprocess(synthetic, report, tmp_path / "prepared")
    assert not (tmp_path / "prepared").exists()


@pytest.mark.parametrize("column, value", [("snap_CA", "2"), ("month", "2"), ("date", "2020-02-30")])
def test_calendar_validation(synthetic, tmp_path, column, value):
    change_cell(synthetic / CALENDAR, 2, column, value)
    report = inspection(synthetic, tmp_path)
    with pytest.raises(DatasetError, match="[Cc]alendar|range|date"):
        preprocess(synthetic, report, tmp_path / "prepared")


def test_exact_price_scale_validation(synthetic, tmp_path):
    change_cell(synthetic / PRICES, 0, "sell_price", "1.23456")
    report = inspection(synthetic, tmp_path)
    with pytest.raises(DatasetError, match="decimal price"):
        preprocess(synthetic, report, tmp_path / "prepared")


def test_evaluation_overlap_mismatch_does_not_publish(synthetic, tmp_path):
    change_cell(synthetic / EVALUATION, 0, "d_1", "1")
    report = inspection(synthetic, tmp_path)
    output = tmp_path / "prepared"
    with pytest.raises(DatasetError, match="Evaluation overlap differs"):
        preprocess(synthetic, report, output)
    assert not output.exists()
    assert not list(tmp_path.glob(".m5-preprocess-*"))


def test_evaluation_requires_strictly_later_days(synthetic, tmp_path):
    columns, rows = read_csv(synthetic / EVALUATION)
    write_csv(synthetic / EVALUATION, columns[:-2], [row[:-2] for row in rows])
    report = inspection(synthetic, tmp_path)
    with pytest.raises(DatasetError, match="strictly later observations"):
        preprocess(synthetic, report, tmp_path / "prepared")


def test_missing_calendar_day_rejected(synthetic, tmp_path):
    columns, rows = read_csv(synthetic / CALENDAR)
    write_csv(synthetic / CALENDAR, columns, [row for row in rows if row[columns.index("d")] != "d_3"])
    report = inspection(synthetic, tmp_path)
    with pytest.raises(DatasetError, match="not consecutive"):
        preprocess(synthetic, report, tmp_path / "prepared")


def test_raw_fingerprint_and_output_safeguards(synthetic, tmp_path):
    report = inspection(synthetic, tmp_path)
    with pytest.raises(DatasetError, match="outside raw storage"):
        preprocess(synthetic, report, synthetic / "output")
    change_cell(synthetic / VALIDATION, 2, "d_1", "20")
    with pytest.raises(DatasetError, match="Source fingerprint differs"):
        preprocess(synthetic, report, tmp_path / "prepared")
