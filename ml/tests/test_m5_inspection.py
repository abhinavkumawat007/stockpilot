"""Synthetic fixtures only. These rows are unrelated to the M5 competition data."""

import csv
import hashlib
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from ml.m5.dataset import (
    CALENDAR, CALENDAR_COLUMNS, EVALUATION, FORECAST_COLUMNS, PRICE_COLUMNS, PRICES,
    SALES_IDS, SUBMISSION, VALIDATION, DatasetError, discover_files, file_metadata,
    iter_sales_subset, require_core_files, sales_days, select_series,
)
from ml.m5.inspect import inspect_dataset, number_quality, write_report


def write_csv(path: Path, columns, rows) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def append_csv(path: Path, rows) -> None:
    with path.open("a", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows(rows)


def calendar_row(day, value, week):
    return (value, week, "Wednesday", 5, 1, 2020, day, "", "", "", "", 0, 1, 0)


def sales_row(store, item, split, quantities):
    return (f"{item}_{store}_{split}", item, "SYNTH_DEPT", "SYNTH_CAT", store, "SYNTH_STATE", *quantities)


@pytest.fixture
def synthetic_data(tmp_path):
    directory = tmp_path / "synthetic-m5-layout"
    directory.mkdir()
    write_csv(directory / CALENDAR, CALENDAR_COLUMNS, [
        calendar_row("d_1", "2020-01-01", 1), calendar_row("d_2", "2020-01-02", 1),
        calendar_row("d_3", "2020-01-03", 2), calendar_row("d_4", "2020-01-04", 2),
        calendar_row("d_5", "2020-01-05", 3),
    ])
    series = [("STORE_B", "ITEM_B", (0, 2, 3)), ("STORE_A", "ITEM_B", (1, 0, 2)), ("STORE_A", "ITEM_A", (0, 0, 5))]
    write_csv(directory / VALIDATION, (*SALES_IDS, "d_1", "d_2", "d_3"),
              [sales_row(store, item, "validation", units) for store, item, units in series])
    write_csv(directory / EVALUATION, (*SALES_IDS, "d_1", "d_2", "d_3", "d_4"),
              [sales_row(store, item, "evaluation", (*units, 4)) for store, item, units in reversed(series)])
    write_csv(directory / PRICES, PRICE_COLUMNS, [
        ("STORE_A", "ITEM_A", 1, "2.50"), ("STORE_B", "ITEM_B", 2, "3.00"),
        ("STORE_A", "ITEM_A", 2, "2.75"), ("STORE_A", "ITEM_B", 1, "4.00"),
        ("STORE_A", "ITEM_A", 2, "2.75"), ("STORE_X", "ITEM_X", 9, "5.00"),
    ])
    write_csv(directory / SUBMISSION, ("id", *FORECAST_COLUMNS), [
        (f"{item}_{store}_{split}", *([0] * 28))
        for store, item, _ in series for split in ("validation", "evaluation")
    ])
    return directory


def test_discovery_and_required_files(synthetic_data, tmp_path):
    (synthetic_data / "unrelated.csv").write_text("ignored\n")
    assert set(discover_files(synthetic_data)) == {VALIDATION, EVALUATION, CALENDAR, PRICES, SUBMISSION}
    (synthetic_data / EVALUATION).unlink()
    (synthetic_data / SUBMISSION).unlink()
    require_core_files(discover_files(synthetic_data))
    (synthetic_data / VALIDATION).unlink()
    with pytest.raises(DatasetError, match="sales_train_validation.csv or sales_train_evaluation.csv"):
        require_core_files(discover_files(synthetic_data))
    with pytest.raises(DatasetError, match="Missing required M5 files"):
        inspect_dataset(tmp_path / "missing")


@pytest.mark.parametrize("columns, message", [
    ([*SALES_IDS, "d_1", "d_1"], "Duplicate column"),
    ([*SALES_IDS[:-1], "d_1"], "Missing columns"),
    ([*SALES_IDS, "d_1", "d_3"], "consecutive"),
    ([*SALES_IDS, "d_2", "d_1"], "chronological"),
    ([], "Empty or invalid header"),
])
def test_sales_header_validation(tmp_path, columns, message):
    file = tmp_path / VALIDATION
    write_csv(file, columns, [])
    with pytest.raises(DatasetError, match=message):
        sales_days(file)


def test_missing_calendar_columns(synthetic_data):
    write_csv(synthetic_data / CALENDAR, ["date", "d"], [("2020-01-01", "d_1")])
    with pytest.raises(DatasetError, match="Missing columns in calendar.csv"):
        inspect_dataset(synthetic_data)


def test_missing_data_rows_are_rejected(synthetic_data):
    write_csv(synthetic_data / PRICES, PRICE_COLUMNS, [])
    with pytest.raises(DatasetError, match="No data rows in sell_prices.csv"):
        inspect_dataset(synthetic_data)


def test_malformed_csv_is_rejected(synthetic_data):
    # Excess fields in the first row must not be silently truncated by pandas.
    write_csv(synthetic_data / PRICES, PRICE_COLUMNS, [("STORE_A", "ITEM_A", 1, "2.50", "extra")])
    with pytest.raises(DatasetError, match="Cannot parse sell_prices.csv"):
        inspect_dataset(synthetic_data)


def test_deterministic_subset_and_full_chronological_axis(synthetic_data):
    pairs = [("STORE_B", "ITEM_B"), ("STORE_A", "ITEM_B"), ("STORE_A", "ITEM_A")]
    expected = (("STORE_A", "ITEM_A"),)
    assert select_series(pairs, max_items_per_store=1) == expected
    assert select_series(reversed(pairs), max_items_per_store=1) == expected
    explicit = select_series(pairs, store_ids=("STORE_B", "STORE_A"), item_ids=("ITEM_B",))
    assert explicit == (("STORE_A", "ITEM_B"), ("STORE_B", "ITEM_B"))
    rows = pd.concat(iter_sales_subset(synthetic_data / VALIDATION, explicit, chunk_rows=1))
    assert list(rows.columns) == [*SALES_IDS, "d_1", "d_2", "d_3"]
    assert rows["id"].tolist() == ["ITEM_B_STORE_B_validation", "ITEM_B_STORE_A_validation"]
    with pytest.raises(DatasetError, match="Requested stores are absent"):
        select_series(pairs, store_ids=("ABSENT",))
    with pytest.raises(DatasetError, match="Requested items are absent"):
        select_series(pairs, item_ids=("ABSENT",))
    with pytest.raises(DatasetError, match="positive integers"):
        select_series(pairs, max_stores=0)


def test_real_calculations_on_synthetic_rows_and_metadata(synthetic_data, tmp_path):
    before = {name: file_metadata(path) for name, path in discover_files(synthetic_data).items()}
    report = inspect_dataset(synthetic_data, acquired_on=date(2020, 2, 1),
                             sales_chunk_rows=1, narrow_chunk_rows=2, max_items_per_store=1,
                             source="Explicitly synthetic test fixture")
    assert report["source"]["acquired_on"] == "2020-02-01"
    assert report["source"]["description"] == "Explicitly synthetic test fixture"
    assert report["subset"]["series"] == [{"store_id": "STORE_A", "item_id": "ITEM_A"}]
    assert report["subset"]["matching_source_rows"] == 1
    assert report["subset"]["sales_file"] == VALIDATION
    assert report["sales_file_overlap"]["shared_day_columns"] == 3
    assert report["sales_file_overlap"]["shared_product_store_pairs"] == 3
    files = report["files"]
    assert files[VALIDATION]["row_count"] == 3
    assert files[VALIDATION]["column_count"] == 9
    assert files[VALIDATION]["parsed_dtypes"]["d_1"] == ["int64"]
    assert files[VALIDATION]["observed_sales_quality"]["observed_zero_values"] == 4
    assert files[VALIDATION]["observed_sales_quality"]["invalid_values"] == 0
    assert files[VALIDATION]["unique_identifiers"]["item_id"] == 2
    assert files[VALIDATION]["unique_identifiers"]["cat_id"] == 1
    assert files[VALIDATION]["unique_identifiers"]["store_id"] == 2
    assert files[VALIDATION]["largest_chunk_rows"] == 1
    assert files[CALENDAR]["missing_values"]["total"] == 20
    assert files[CALENDAR]["date_coverage"] == {"start": "2020-01-01", "end": "2020-01-05"}
    assert files[PRICES]["duplicate_product_store_week_rows"] == 1
    assert files[PRICES]["week_ids_without_calendar"] == [9]
    assert files[PRICES]["largest_chunk_rows"] == 2
    relationships = files[VALIDATION]["relationships"]
    assert relationships["calendar_date_coverage"] == {"start": "2020-01-01", "end": "2020-01-03"}
    assert relationships["historical_series_week_keys"] == 6
    assert relationships["series_week_keys_with_price_record"] == 4
    assert relationships["series_week_keys_without_price_record"] == 2
    assert relationships["price_pairs_without_sales_series"] == 1
    assert relationships["sales_pairs_without_any_price_key"] == 0
    assert files[SUBMISSION]["submission_value_quality"]["observed_zero_values"] == 168
    assert files[SUBMISSION]["ids_not_in_inspected_sales_files"] == 0
    for name, path in discover_files(synthetic_data).items():
        assert files[name]["size_bytes"] == path.stat().st_size
        assert files[name]["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert file_metadata(path) == before[name]
    output = tmp_path / "reports" / "synthetic.json"
    write_report(report, output, synthetic_data)
    assert json.loads(output.read_text()) == report
    with pytest.raises(DatasetError, match="outside the raw dataset"):
        write_report(report, synthetic_data / "report.json", synthetic_data)
    with pytest.raises(DatasetError, match=".json filename"):
        write_report(report, tmp_path / "report.csv", synthetic_data)


def test_invalid_values_and_duplicate_keys_across_chunks(synthetic_data):
    append_csv(synthetic_data / VALIDATION, [
        sales_row("STORE_A", "ITEM_A", "validation", ("-1", "bad", "1.5")),
        sales_row("STORE_B", "ITEM_C", "validation", ("", "inf", "True")),
    ])
    append_csv(synthetic_data / CALENDAR, [
        calendar_row("d_2", "2020-01-02", 1), calendar_row("d_6", "2020-02-30", 3),
    ])
    append_csv(synthetic_data / PRICES, [("STORE_B", "ITEM_B", 1, "-2"), ("STORE_A", "ITEM_A", "bad", "")])
    report = inspect_dataset(synthetic_data, sales_chunk_rows=1, narrow_chunk_rows=1, source="Synthetic test fixture")
    files = report["files"]
    quality = files[VALIDATION]["observed_sales_quality"]
    assert quality["missing_values"] == 1
    assert quality["negative_values"] == 1
    assert quality["fractional_values"] == 1
    assert quality["non_numeric_or_non_finite"] == 3
    assert quality["invalid_values"] == 5
    assert quality["observed_zero_values"] == 4
    assert files[VALIDATION]["duplicate_id_rows"] == 1
    assert files[VALIDATION]["duplicate_product_store_rows"] == 1
    assert files[VALIDATION]["relationships"]["day_keys_without_unique_calendar_mapping"] == ["d_2"]
    assert files[VALIDATION]["relationships"]["sales_pairs_without_any_price_key"] == 1
    assert files[CALENDAR]["duplicate_day_key_rows"] == 1
    assert files[CALENDAR]["duplicate_date_rows"] == 1
    assert files[CALENDAR]["invalid_date_values"] == 1
    assert files[PRICES]["price_quality"]["negative_values"] == 1
    assert files[PRICES]["price_quality"]["missing_values"] == 1
    assert files[PRICES]["invalid_or_missing_key_rows"] == 1
    assert report["source"]["acquired_on"] is None


def test_evaluation_only_selection_keeps_its_own_axis(synthetic_data):
    (synthetic_data / VALIDATION).unlink()
    (synthetic_data / SUBMISSION).unlink()
    report = inspect_dataset(synthetic_data, source="Synthetic test fixture")
    assert report["optional_files_absent"] == [VALIDATION, SUBMISSION]
    assert report["subset"]["sales_file"] == EVALUATION
    assert report["subset"]["day_columns"]["last"] == "d_4"
    assert "sales_file_overlap" not in report
    with pytest.raises(DatasetError, match="Requested sales file is unavailable"):
        inspect_dataset(synthetic_data, sales_file=VALIDATION)


def test_boolean_numeric_columns_are_invalid_and_blank_is_missing():
    _, quality = number_quality(pd.DataFrame({"a": [True, False], "b": [None, 0]}), whole=True)
    assert quality["invalid_values"] == 2
    assert quality["missing_values"] == 1
    assert quality["observed_zero_values"] == 1
