"""EDA tests operate on explicitly synthetic observations and prepared fixtures."""

import json
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from ml.m5 import eda
from ml.m5.dataset import DatasetError
from ml.m5.eda_stats import (analyze, calendar_analysis, daily_totals, distribution,
                             longest_zero_run, period_totals, price_analysis,
                             seasonality, series_statistics)
from test_m5_preprocessing import run, synthetic  # shared synthetic CSV fixture


def observations(values, *, name="SYNTH_A", state="CA", start="2020-02-01", prices=None):
    return pd.DataFrame({
        "series_id": name, "item_id": name, "store_id": f"{state}_SYNTH", "state_id": state,
        "date": pd.date_range(start, periods=len(values)), "units_sold": values,
        "sell_price": prices if prices is not None else [None] * len(values),
        "price_record_present": [price is not None for price in prices] if prices is not None else False,
        "event_status_1": "absent", "event_status_2": "absent",
        "snap_CA": True, "snap_TX": False, "snap_WI": False,
    })


def test_daily_aggregation_and_descriptive_means():
    frame = pd.concat([observations([0] * 28), observations(list(range(28)), name="SYNTH_B")])
    daily = daily_totals(frame)
    assert daily["units_sold"].tolist() == list(range(28))
    assert daily["complete_day"].all()
    assert daily["descriptive_mean_7d"].iloc[:6].isna().all()
    assert daily["descriptive_mean_7d"].iloc[6] == 3
    assert daily["descriptive_mean_28d"].iloc[-1] == 13.5
    assert daily["descriptive_mean_28d"].iloc[:-1].isna().all()


def test_periods_and_seasonality_use_complete_observations():
    daily = daily_totals(observations([2] * 36))  # leap-year February and partial March
    weekly, monthly = period_totals(daily, "W-FRI"), period_totals(daily, "M")
    assert weekly["complete_period"].tolist() == [True] * 5 + [False]
    assert weekly["units_sold"].tolist() == [14] * 5 + [2]
    assert monthly["complete_period"].tolist() == [True, False]
    assert monthly["units_sold"].tolist() == [58, 14]
    weekday, month = seasonality(daily, monthly)
    assert weekday["sample_days"].sum() == 36
    assert weekday["mean_daily_units"].eq(2).all()
    february = month.loc[month["month"].eq(2)].iloc[0]
    assert february["complete_months"] == 1 and february["sample_days"] == 29
    assert february["mean_daily_units"] == 2 and february["mean_monthly_units"] == 58
    assert month.loc[month["month"].eq(3), "mean_daily_units"].isna().all()


def test_missing_sales_interrupt_complete_periods_and_moving_averages():
    frame = pd.concat([observations([0, 2, 2, 2, 2, 2, 2, 2]),
                       observations([0, np.nan, 2, 2, 2, 2, 2, 2], name="SYNTH_B")])
    daily = daily_totals(frame)
    assert daily["units_sold"].iloc[0] == 0
    assert daily["units_sold"].iloc[1] == 2 and not daily["complete_day"].iloc[1]
    assert daily["descriptive_mean_7d"].isna().all()
    weekly = period_totals(daily, "W-FRI")
    assert not weekly["complete_period"].any()
    assert pd.isna(weekly["mean_daily_units"].iloc[0])
    assert seasonality(daily, period_totals(daily, "M"))[0]["sample_days"].sum() == 7


def test_intermittency_and_insufficient_data():
    frame = pd.concat([observations([0, 0, 3, 0, 6, 0]),
                       observations([0, 0, 0, 0, 0, 0], name="SYNTH_ZERO"),
                       observations([1], name="SYNTH_ONE"),
                       observations([np.nan], name="SYNTH_MISSING")])
    result, spikes = series_statistics(frame)
    series = result.set_index("series_id")
    a = series.loc["SYNTH_A"]
    assert a["zero_sales_pct"] == pytest.approx(100 * 4 / 6)
    assert a["nonzero_sales_days"] == 2 and a["longest_zero_run_days"] == 2
    assert a["adi_observed_days_per_nonzero"] == 3
    assert a["nonzero_cv_squared"] == pytest.approx(2 / 9)
    assert series.loc["SYNTH_ZERO", "zero_sales_pct"] == 100
    assert series.loc["SYNTH_ZERO", "longest_zero_run_days"] == 6
    assert pd.isna(series.loc["SYNTH_ZERO", "adi_observed_days_per_nonzero"])
    assert pd.isna(series.loc["SYNTH_ONE", "nonzero_cv_squared"])
    assert pd.isna(series.loc["SYNTH_MISSING", "zero_sales_pct"])
    assert spikes.empty
    assert longest_zero_run(pd.to_datetime(["2020-01-01", "2020-01-03", "2020-01-04", "2020-01-05"]), [0, 0, np.nan, 0]) == 1
    assert distribution([])["mean"] is None
    assert distribution([0])["std"] is None
    assert distribution(pd.Series([pd.NA], dtype="Int64"))["n"] == 0


def test_all_zero_series_has_undefined_concentration_and_adi():
    summary, tables = analyze(observations([0, 0, 0]))
    assert summary["total_units"] == 0
    assert summary["all_zero_series"] == 1
    assert summary["series_with_adi"] == 0
    assert summary["series_with_nonzero_cv_squared"] == 0
    assert summary["sales_concentration_pct"]["top_1_series"] is None
    assert tables["price_bands"].empty
    assert tables["month_seasonality"]["mean_daily_units"].isna().all()


def test_price_missingness_and_within_series_association():
    frame = observations([0, 0, 1, 2, 3, 5], prices=[None, None, Decimal("1"), Decimal("2"), Decimal("2"), Decimal("3")])
    prices = price_analysis(frame)
    presence = prices["price_presence"].set_index("price_status")
    assert presence.loc["missing", "observations"] == 2
    assert presence.loc["missing", "zero_sales_pct"] == 100
    assert prices["price_levels"]["observations"].sum() == 4
    assert prices["price_bands"]["observations"].sum() == 4
    assert frame["sell_price"].isna().sum() == 2
    series, _ = series_statistics(frame)
    assert series["price_sales_pairs"].iloc[0] == 4
    assert series["price_sales_spearman"].iloc[0] > .9
    no_price = price_analysis(observations([0, 1]))
    assert no_price["price_levels"].empty and no_price["price_bands"].empty


def test_calendar_classifies_unknown_and_uses_relevant_state():
    ca = observations([1, 2, 3])
    tx = observations([4, 5, 6], name="SYNTH_TX", state="TX")
    for frame in (ca, tx):
        frame["event_status_1"] = ["absent", "present", "unknown"]
    combined = pd.concat([ca, tx], ignore_index=True)
    events, snap = calendar_analysis(combined, daily_totals(combined))
    assert events["sample_days"].tolist() == [1, 1, 1]
    assert events["mean_daily_units"].tolist() == [5, 7, 9]
    assert snap.query("state_id == 'CA' and snap_status == 'active'")["mean_daily_units"].iloc[0] == 2
    assert snap.query("state_id == 'TX' and snap_status == 'inactive'")["mean_daily_units"].iloc[0] == 5


def test_spikes_retained_and_statistics_reproducible():
    frame = observations([0, 1, 1, 1, 1, 1, 100])
    original = frame.copy(deep=True)
    first, tables = analyze(frame)
    second, repeated = analyze(frame)
    assert first == second
    assert first["total_units"] == 105 and first["flagged_spike_rows"] == 1
    assert tables["spikes"]["units_sold"].tolist() == [100]
    assert first["sales_concentration_pct"]["top_1_series"] == 100
    for key in tables:
        pd.testing.assert_frame_equal(tables[key], repeated[key])
    pd.testing.assert_frame_equal(frame, original)


def test_loader_reads_only_declared_development_file(synthetic, tmp_path, monkeypatch):
    prepared, manifest = run(synthetic, tmp_path)
    accessed = []
    original_hash, original_open = eda.file_metadata, eda.pq.ParquetFile

    def hash_dev(path):
        accessed.append(path)
        return original_hash(path)

    def open_dev(path, *args, **kwargs):
        accessed.append(path)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(eda, "file_metadata", hash_dev)
    monkeypatch.setattr(eda.pq, "ParquetFile", open_dev)
    frame, _ = eda.load_development(prepared)
    assert len(frame) == manifest["artifacts"]["development"]["row_count"]
    assert accessed == [prepared / eda.DEVELOPMENT_PATH] * 2
    manifest["artifacts"]["development"]["path"] = "holdout/sales.parquet"
    (prepared / "manifest.json").write_text(json.dumps(manifest))
    accessed.clear()
    with pytest.raises(DatasetError, match="declared validation-history"):
        eda.load_development(prepared)
    assert accessed == []


def test_reject_out_of_boundary_manifest_and_corrupt_development(synthetic, tmp_path, monkeypatch):
    prepared, manifest = run(synthetic, tmp_path)
    manifest_path = prepared / "manifest.json"
    development = manifest["artifacts"]["development"]
    original = manifest_path.read_text()
    development["day_range"].update(last="d_1914", days_per_series=1914)
    manifest["parameters"]["development_cutoff"] = "d_1914"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(DatasetError, match="history boundary"):
        eda.load_development(prepared)
    manifest_path.write_text(original)
    development_path = prepared / eda.DEVELOPMENT_PATH
    content = development_path.read_bytes()
    development_path.write_bytes(b"x" + content[1:])
    monkeypatch.setattr(eda.pq, "ParquetFile", lambda _: pytest.fail("Must reject corrupted artifact before reading sales"))
    with pytest.raises(DatasetError, match="checksum"):
        eda.load_development(prepared)


def test_reject_source_alias_and_unsafe_output(synthetic, tmp_path, monkeypatch):
    prepared, _ = run(synthetic, tmp_path)
    development = prepared / eda.DEVELOPMENT_PATH
    development.unlink()
    development.symlink_to(prepared / "holdout/sales.parquet")
    monkeypatch.setattr(eda, "file_metadata", lambda _: pytest.fail("Must reject before opening artifact"))
    with pytest.raises(DatasetError, match="path or byte length"):
        eda.load_development(prepared)
    with pytest.raises(DatasetError, match="outside raw and processed"):
        eda.run_eda(prepared, prepared.parent)


def test_cli_report_artifacts_repeat_identically(synthetic, tmp_path):
    prepared, _ = run(synthetic, tmp_path)
    output = tmp_path / "reports"
    first = eda.run_eda(prepared, output)
    second = eda.run_eda(prepared, output)
    assert first == second
    assert len(list(output.glob("*.png"))) == 9
    assert first["statistics"]["observations"] == 6
    assert first["statistics"]["total_units"] == 900014
    assert json.loads((output / "summary.json").read_text()) == first
