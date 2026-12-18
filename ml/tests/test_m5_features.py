"""Causal feature regressions use explicitly synthetic daily observations."""

import json
from decimal import Decimal

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.m5 import eda, features, preprocess
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.features import FeatureConfig, build_series_features, contracts, feature_schema, run_features
from test_m5_preprocessing import run, synthetic  # shared synthetic CSV fixture


def series(values, *, item="SYNTH_ITEM", state="CA", prices=None, start="2020-02-01"):
    dates = pd.date_range(start, periods=len(values))
    store = f"{state}_SYNTH"
    if prices is None:
        prices = [Decimal("2.5000")] * len(values)
    return pd.DataFrame({
        "series_id": f"{item}_{store}", "source_id": f"{item}_{store}_validation",
        "item_id": item, "store_id": store, "category_id": "SYNTH_CATEGORY", "department_id": "SYNTH_DEPT",
        "state_id": state, "day_id": [f"d_{index + 1}" for index in range(len(values))],
        "date": dates, "units_sold": pd.array(values, dtype="Int64"),
        "weekday": dates.day_name(), "wday": (dates.dayofweek + 2) % 7 + 1,
        "month": dates.month, "year": dates.year, "event_status_1": "absent", "event_status_2": "absent",
        "snap_CA": True, "snap_TX": False, "snap_WI": True,
        "sell_price": prices, "price_record_present": [price is not None for price in prices],
    })


def records(frame, config=FeatureConfig()):
    return build_series_features(frame, config).to_pylist()


def test_exact_default_lags_first_valid_dates_and_unchanged_targets():
    values = [index % 5 for index in range(45)]
    frame = series(values)
    original = frame.copy(deep=True)
    rows = records(frame.sample(frac=1, random_state=4))
    assert [row["units_sold"] for row in rows] == values
    for lag in (1, 7, 14, 28):
        assert [row[f"lag_{lag}"] for row in rows] == [None] * lag + values[:-lag]
    assert len(rows) == len(values)
    assert len({(row["series_id"], row["date"]) for row in rows}) == len(values)
    pd.testing.assert_frame_equal(frame, original)


def test_rolling_statistics_use_only_prior_complete_days():
    values = [0, 4, 0, 2, 8, 0, 6] * 5
    rows = records(series(values))
    for window in (7, 14, 28):
        for i, row in enumerate(rows):
            if i < window:
                assert all(row[f"rolling_{stat}_{window}"] is None for stat in ("mean", "std", "min", "max", "zero_ratio", "nonzero_days"))
            else:
                prior = np.array(values[i-window:i])
                assert row[f"rolling_mean_{window}"] == pytest.approx(prior.mean())
                assert row[f"rolling_std_{window}"] == pytest.approx(prior.std(ddof=1))
                assert row[f"rolling_min_{window}"] == prior.min()
                assert row[f"rolling_max_{window}"] == prior.max()
                assert row[f"rolling_zero_ratio_{window}"] == pytest.approx((prior == 0).mean())
                assert row[f"rolling_nonzero_days_{window}"] == (prior > 0).sum()


def test_missing_dates_and_missing_target_remain_unknown():
    config = FeatureConfig((1, 2, 3), (2, 3))
    frame = series([0, 4, 8, 0, 5, 3]).drop(index=2)
    rows = records(frame, config)
    day4 = rows[2]
    assert day4["day_id"] == "d_4"
    assert day4["lag_1"] is None and day4["lag_2"] == 4 and day4["lag_3"] == 0
    assert day4["rolling_mean_2"] is None and day4["rolling_zero_ratio_2"] is None
    assert rows[3]["rolling_mean_2"] is None
    assert rows[4]["rolling_mean_2"] == 2.5 and rows[4]["rolling_zero_ratio_2"] == .5
    assert day4["historical_observed_days"] == 2
    assert day4["historical_zero_ratio"] == .5 and day4["days_since_last_positive"] == 2
    assert len(rows) == 5
    with_null = records(series([0, None, 3, 0]), config)
    assert with_null[1]["units_sold"] is None
    assert with_null[2]["lag_1"] is None and with_null[2]["rolling_mean_2"] is None
    assert with_null[2]["historical_observed_days"] == 1 and with_null[2]["historical_zero_ratio"] == 1


def test_all_zero_and_intermittent_series_boundaries():
    config = FeatureConfig((1,), (1, 2))
    zero = records(series([0, 0, 0, 0]), config)
    assert zero[0]["historical_zero_ratio"] is None and zero[0]["historical_observed_days"] == 0
    assert zero[1]["rolling_mean_1"] == 0 and zero[1]["rolling_std_1"] is None
    assert zero[2]["rolling_std_2"] == 0 and zero[2]["rolling_zero_ratio_2"] == 1
    assert all(row["days_since_last_positive"] is None and row["historical_nonzero_mean"] is None for row in zero)
    intermittent = records(series([0, 3, 0, 6, 0]), config)
    assert [row["days_since_last_positive"] for row in intermittent] == [None, None, 1, 2, 1]
    assert [row["historical_nonzero_mean"] for row in intermittent] == [None, None, 3, 3, 4.5]
    assert intermittent[-1]["historical_zero_ratio"] == .5
    assert intermittent[-1]["rolling_nonzero_days_2"] == 1


def test_prices_are_strictly_historical_exact_and_do_not_fill_gaps():
    prices = list(map(Decimal, ["0", "2.1000", "3.2500"])) + [None, Decimal("5"), Decimal("4")]
    rows = records(series([0, 1, 2, 3, 4, 5], prices=prices))
    assert [row["price_lag_1"] for row in rows] == [None, *prices[:-1]]
    assert [row["price_lag_1_missing"] for row in rows] == [True, False, False, False, True, False]
    assert rows[2]["price_change_1d"] == Decimal("2.1000") and rows[2]["price_relative_change_1d"] is None
    assert rows[3]["price_change_1d"] == Decimal("1.1500")
    assert rows[3]["price_relative_change_1d"] == pytest.approx(1.15 / 2.10)
    assert rows[4]["price_change_1d"] is None and rows[5]["price_change_1d"] is None
    assert "sell_price" not in rows[0]
    gap = records(series([0, 1, 2, 3], prices=prices[:4]).drop(index=1))
    assert gap[1]["price_lag_1_missing"] and gap[1]["price_change_1d"] is None


def test_calendar_alignment_iso_week_and_state_specific_flags():
    ca = series([0, 1, 0], start="2020-12-31")
    ca["event_status_1"] = ["present", "unknown", "absent"]
    ca["event_status_2"] = ["absent", "present", "unknown"]
    rows = records(ca)
    assert [row["week_of_year"] for row in rows] == [53, 53, 53]
    assert [row["day_of_week"] for row in rows] == [4, 5, 6]
    assert [row["month"] for row in rows] == [12, 1, 1]
    assert [row["day_of_month"] for row in rows] == [31, 1, 2]
    assert [row["is_weekend"] for row in rows] == [False, False, True]
    assert [row["event_1"] for row in rows] == [True, None, False]
    assert [row["event_2"] for row in rows] == [False, True, None]
    assert all(row["snap_active"] for row in rows)
    assert records(series([0], state="TX"))[0]["snap_active"] is False
    assert records(series([0], state="WI"))[0]["snap_active"] is True
    assert records(series([0], state="SYNTH_UNKNOWN"))[0]["snap_active"] is None


def test_duplicate_and_cross_series_inputs_are_rejected():
    frame = series([1, 0, 4])
    with pytest.raises(DatasetError, match="Duplicate series/date"):
        build_series_features(pd.concat([frame, frame.iloc[:1]]))
    with pytest.raises(DatasetError, match="one consistent product/store"):
        build_series_features(pd.concat([frame, series([40], item="SYNTH_OTHER")]))
    other = records(series([999, 0], item="SYNTH_OTHER"))
    assert other[0]["lag_1"] is None and other[0]["historical_observed_days"] == 0
    assert other[1]["lag_1"] == 999


@pytest.mark.parametrize("column,value,message", [
    ("wday", 2, "calendar fields"), ("day_id", "d_9", "identifiers and dates"),
    ("units_sold", -1, "quantity"), ("event_status_1", "invalid", "event status"),
])
def test_malformed_source_data_is_rejected(column, value, message):
    frame = series([0, 1])
    frame.loc[0, column] = value
    with pytest.raises(DatasetError, match=message):
        build_series_features(frame)


def test_timezone_aware_dates_are_rejected():
    frame = series([0, 1])
    frame["date"] = frame["date"].dt.tz_localize("UTC")
    with pytest.raises(DatasetError, match="timezone-free"):
        build_series_features(frame)


def test_leakage_current_target_and_price_do_not_change_same_date_features():
    frame = series([0, 2, 1, 0, 3, 4, 0] * 7)
    before = build_series_features(frame)
    at = 32
    changed = frame.copy()
    changed.loc[at, "units_sold"] = 98765
    changed.loc[at, "sell_price"] = Decimal("99.9999")
    after = build_series_features(changed)
    # Exclude the changed label, compare every other field at and before t.
    names = [name for name in before.column_names if name != "units_sold"]
    assert before.select(names).slice(0, at + 1).equals(after.select(names).slice(0, at + 1))
    assert before["lag_1"][at + 1].as_py() != after["lag_1"][at + 1].as_py()
    assert before["price_lag_1"][at + 1].as_py() != after["price_lag_1"][at + 1].as_py()


def test_leakage_future_targets_and_prices_leave_earlier_rows_identical():
    frame = series([0, 2, 1, 0, 3, 4, 0] * 7)
    before = build_series_features(frame)
    changed = frame.copy()
    changed.loc[33:, "units_sold"] = 4567
    changed.loc[33:, "sell_price"] = Decimal("9.0000")
    after = build_series_features(changed)
    assert before.slice(0, 33).equals(after.slice(0, 33))


def test_leakage_prefix_generation_matches_full_history_without_exceptions():
    frame = series([0, 2, 1, 0, 3, 4, 0] * 7, prices=[Decimal("2")] * 31 + [None] * 18)
    frame = frame.drop(index=6)
    full = build_series_features(frame)
    for length in (1, 7, 15, 31, 47):
        prefix = build_series_features(frame.iloc[:length])
        assert full.slice(0, length).equals(prefix)


def test_config_and_typed_contract_stable():
    config = FeatureConfig((28, 1, 7, 14), (28, 7, 14))
    schema = feature_schema(config)
    assert schema.equals(feature_schema())
    assert len(schema) == 48 and len(set(schema.names)) == len(schema)
    assert schema.field("date").type == pa.date32()
    assert schema.field("lag_1").type == pa.int64()
    assert schema.field("price_lag_1").type == pa.decimal128(18, 4)
    fields = {col.field.name: col for col in contracts(config)}
    assert fields["units_sold"].availability == "target_only"
    assert fields["source_id"].availability == "provenance_only"
    assert fields["event_1"].availability == "known_in_advance"
    assert fields["price_lag_1"].availability == "previously_observed_price"
    assert fields["rolling_mean_28"].lookback_days == 28
    assert build_series_features(series([1, 0])).schema.equals(schema)
    for lags in ((), (0,), (-1,), (1, 1), (1914,), (1.5,)):
        with pytest.raises(DatasetError):
            FeatureConfig(lags, (7,))


def test_pipeline_preserves_rows_isolates_series_and_reproduces_bytes(synthetic, tmp_path, monkeypatch):
    prepared, _ = run(synthetic, tmp_path)
    paths = []
    hashed_paths = []
    original_open = pq.ParquetFile

    def open_parquet(path, *args, **kwargs):
        paths.append(path)
        return original_open(path, *args, **kwargs)

    def hash_artifact(path):
        hashed_paths.append(path)
        return file_metadata(path)

    monkeypatch.setattr(pq, "ParquetFile", open_parquet)
    for module in (eda, features, preprocess):
        monkeypatch.setattr(module, "file_metadata", hash_artifact)
    output = tmp_path / "features"
    manifest = run_features(prepared, output)
    assert manifest == run_features(prepared, output)
    assert json.loads((output / "manifest.json").read_text()) == manifest
    artifact = manifest["artifacts"]["features"]
    assert artifact["row_count"] == artifact["unique_series_date_count"] == 6
    assert artifact["series_count"] == 2 and artifact["generated_feature_count"] == 38
    assert artifact["units_sold_total"] == 900014
    assert artifact["missing_values_by_column"]["lag_1"] == 2
    assert artifact["missing_values_by_column"]["rolling_mean_7"] == 6
    assert all(path == prepared / eda.DEVELOPMENT_PATH or path.name == features.ARTIFACT_NAME for path in paths)
    assert all(path in (prepared / eda.DEVELOPMENT_PATH, prepared / "manifest.json")
               or path.name == features.ARTIFACT_NAME for path in hashed_paths)
    with original_open(output / features.ARTIFACT_NAME) as parquet:
        assert parquet.num_row_groups == 2
        rows = parquet.read().to_pylist()
    assert [row["units_sold"] for row in rows] == [0, 5, 2, 7, 0, 900000]
    assert [row["lag_1"] for row in rows] == [None, 0, 5, None, 7, 0]
    assert rows[3]["historical_observed_days"] == 0
    with pytest.raises(DatasetError, match="different contents"):
        run_features(prepared, output, FeatureConfig((1,), (2,)))
    assert json.loads((output / "manifest.json").read_text()) == manifest


def test_pipeline_rejects_holdout_alias_and_unsafe_output(synthetic, tmp_path, monkeypatch):
    prepared, manifest = run(synthetic, tmp_path)
    output = tmp_path / "features"
    manifest["artifacts"]["development"]["path"] = "holdout/sales.parquet"
    (prepared / "manifest.json").write_text(json.dumps(manifest))
    monkeypatch.setattr(pq, "ParquetFile", lambda *_: pytest.fail("Must reject before opening any Parquet sales"))
    with pytest.raises(DatasetError, match="declared validation-history"):
        run_features(prepared, output)
    assert not output.exists()
    with pytest.raises(DatasetError, match="separate from prepared"):
        run_features(prepared, prepared / "features")
