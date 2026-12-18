"""Temporal validation and origin-boundary tests use explicitly synthetic data."""

import json
from datetime import date, timedelta
from decimal import Decimal

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.m5 import backtest, eda, preprocess
from ml.m5.backtest import (
    CALENDAR_SCHEMA, DEFAULT_ORIGINS, EVALUATION_SCHEMA, FORECAST_KEYS, PREDICTION_SCHEMA,
    FoldPreprocessor, availability_contract, calendar_inputs, generate_folds, history_schema,
    load_verified_features, prepare_forecast_inputs, prepare_validation_targets, run_backtest,
)
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.features import FeatureConfig, build_series_features, run_features
from test_m5_features import series
from test_m5_preprocessing import run, synthetic  # shared synthetic preparation fixture


def feature_table(days=90):
    values = [i % 4 for i in range(days)]
    return pa.concat_tables([
        build_series_features(series(values, item="SYNTH_A", start="2011-01-29")),
        build_series_features(series([i * 3 % 5 for i in range(days)], item="SYNTH_B", start="2011-01-29")),
    ])


def test_default_expanding_folds_exact_calendar_and_row_ranges():
    table = feature_table(1913)
    folds = generate_folds(table)
    assert [fold.origin_day for fold in folds] == list(DEFAULT_ORIGINS)
    assert [fold.origin for fold in folds] == [date(2016, 1, 31), date(2016, 2, 28), date(2016, 3, 27)]
    assert [fold.validation_start for fold in folds] == [date(2016, 2, 1), date(2016, 2, 29), date(2016, 3, 28)]
    assert [fold.validation_end for fold in folds] == [date(2016, 2, 28), date(2016, 3, 27), date(2016, 4, 24)]
    assert [fold.train_count for fold in folds] == [3658, 3714, 3770]
    assert [fold.validation_count for fold in folds] == [56, 56, 56]
    seen = set()
    for fold in folds:
        assert fold.horizon == 28 and len(fold.series_rows) == 2
        for i, rows in enumerate(fold.series_rows):
            assert rows.train_start == i * 1913
            assert rows.train_stop == rows.validation_start == rows.train_start + fold.origin_day
            assert rows.validation_stop == rows.validation_start + 28
            train = set(range(rows.train_start, rows.train_stop))
            validation = set(range(rows.validation_start, rows.validation_stop))
            assert train.isdisjoint(validation) and seen.isdisjoint(validation)
            seen.update(validation)
    assert len(seen) == 168
    assert folds == generate_folds(table)


def test_prediction_inputs_separate_from_exact_integer_labels_and_history():
    table = feature_table(90)
    for fold in generate_folds(table, (6, 34, 62)):
        inputs = prepare_forecast_inputs(table, fold)
        labels = prepare_validation_targets(table, fold)
        assert inputs.history_inputs.num_rows == inputs.history_targets.num_rows == fold.train_count
        assert inputs.prediction_inputs.num_rows == labels.num_rows == fold.validation_count
        assert max(inputs.history_inputs["date"].to_pylist()) == fold.origin
        assert max(inputs.history_targets["date"].to_pylist()) == fold.origin
        assert inputs.prediction_inputs.schema.equals(PREDICTION_SCHEMA)
        assert labels.schema.equals(EVALUATION_SCHEMA)
        assert inputs.prediction_inputs.select(FORECAST_KEYS).equals(labels.select(FORECAST_KEYS))
        assert labels["units_sold"].type == pa.int64()
        assert labels["units_sold"].to_pylist() == [table["units_sold"][i].as_py()
            for rows in fold.series_rows for i in range(rows.validation_start, rows.validation_stop)]
        assert inputs.history_targets["units_sold"].to_pylist() == [table["units_sold"][i].as_py()
            for rows in fold.series_rows for i in range(rows.train_start, rows.train_stop)]
        assert "units_sold" not in inputs.history_inputs.column_names
        assert "units_sold" not in inputs.prediction_inputs.column_names
        assert "lag_1" in inputs.history_inputs.column_names and "lag_1" not in inputs.prediction_inputs.column_names
        assert not {"price_lag_1", "sell_price", "event_1", "event_2", "snap_active"}.intersection(inputs.prediction_inputs.column_names)
        assert inputs.prediction_inputs["horizon_step"].to_pylist() == list(range(1, 29)) * 2
        assert inputs.prediction_inputs["forecast_origin"].to_pylist() == [fold.origin] * 56
        assert inputs.feature_schema_version == 1


def test_future_calendar_derives_from_origin_dates_and_static_from_training():
    table = feature_table()
    fold = generate_folds(table, (6,))[0]
    inputs = prepare_forecast_inputs(table, fold)
    for row in inputs.prediction_inputs.to_pylist():
        day = row["date"]
        assert day == fold.origin + timedelta(days=row["horizon_step"])
        assert row["day_of_week"] == day.isoweekday() and row["day_of_month"] == day.day
        assert row["month"] == day.month and row["week_of_year"] == day.isocalendar().week
        assert row["is_weekend"] == (day.weekday() >= 5)
        assert row["store_id"] == "CA_SYNTH" and row["state_id"] == "CA"
    assert calendar_inputs(fold).schema.equals(CALENDAR_SCHEMA)
    assert inputs.preprocessing.manifest_entry()["fit_through"] == fold.origin.isoformat()
    assert inputs.preprocessing.manifest_entry()["fit_row_count"] == fold.train_count
    assert inputs.preprocessing.manifest_entry()["identity_series_count"] == 2


@pytest.mark.parametrize("name", ["units_sold", "lag_1", "rolling_mean_7", "historical_nonzero_mean",
                                  "price_lag_1", "price_change_1d", "sell_price", "event_1", "snap_active"])
def test_prediction_boundary_rejects_realized_features_and_unproven_covariates(name):
    table = feature_table()
    fold = generate_folds(table, (6,))[0]
    inputs = prepare_forecast_inputs(table, fold)
    raw_calendar = calendar_inputs(fold).append_column(name, pa.array([1] * fold.validation_count))
    with pytest.raises(DatasetError, match="Unavailable or unexpected"):
        inputs.preprocessing.transform_prediction(raw_calendar)
    invalid = inputs.prediction_inputs.append_column(name, pa.array([1] * fold.validation_count))
    with pytest.raises(DatasetError, match="Unavailable or unexpected"):
        inputs.preprocessing.assert_prediction_inputs(invalid)


def test_fit_rejects_future_rows_or_inconsistent_identity_and_tampered_calendar():
    table = feature_table()
    fold = generate_folds(table, (6,))[0]
    inputs = prepare_forecast_inputs(table, fold)
    with pytest.raises(DatasetError, match="information boundary"):
        FoldPreprocessor.fit(table.select(history_schema(FeatureConfig()).names), fold, FeatureConfig())
    bad = inputs.history_inputs.set_column(inputs.history_inputs.schema.get_field_index("store_id"),
          inputs.history_inputs.schema.field("store_id"), pa.array(["wrong"] + inputs.history_inputs["store_id"].to_pylist()[1:]))
    with pytest.raises(DatasetError, match="inconsistent"):
        FoldPreprocessor.fit(bad, fold, FeatureConfig())
    calendar = calendar_inputs(fold)
    column = calendar.schema.get_field_index("day_of_week")
    tampered = calendar.set_column(column, calendar.schema.field(column), pa.array([1] * calendar.num_rows, type=pa.int8()))
    with pytest.raises(DatasetError, match="origin-derived"):
        inputs.preprocessing.transform_prediction(tampered)


def test_zero_and_missing_observations_indicators_preserved():
    frame = series([0, None, 3, 0, None, 0], prices=[None, Decimal("2"), None, Decimal("3"), None, Decimal("4")])
    table = build_series_features(frame)
    fold = generate_folds(table, (3,), 3)[0]
    inputs = prepare_forecast_inputs(table, fold)
    labels = prepare_validation_targets(table, fold)
    assert inputs.history_targets["units_sold"].to_pylist() == [0, None, 3]
    assert inputs.history_inputs["price_lag_1"].to_pylist() == [None, None, Decimal("2")]
    assert inputs.history_inputs["price_lag_1_missing"].to_pylist() == [True, True, False]
    assert inputs.history_inputs["lag_1"].to_pylist() == [None, 0, None]
    assert labels["units_sold"].to_pylist() == [0, None, 0]
    assert inputs.preprocessing.training_missing_counts["lag_1"] == 2


def test_adversarial_recomputed_validation_sales_prices_and_schedules_never_change_model_inputs():
    frames = [series([i % 5 for i in range(90)], item=item) for item in ("SYNTH_A", "SYNTH_B")]
    original = pa.concat_tables([build_series_features(frame) for frame in frames])
    for fold in generate_folds(original, (6, 34, 62)):
        before = prepare_forecast_inputs(original, fold)
        changed_frames = []
        for frame in frames:
            changed = frame.copy()
            # Changing all post-origin observations alters precomputed validation lags,
            # prices and event flags, which must be unavailable to the model at the origin.
            changed.loc[fold.origin_day:, "units_sold"] = 987654
            changed.loc[fold.origin_day:, "sell_price"] = Decimal("99.9999")
            changed.loc[fold.origin_day:, "event_status_1"] = "present"
            changed.loc[fold.origin_day:, "snap_CA"] = False
            changed_frames.append(changed)
        recomputed = pa.concat_tables([build_series_features(frame) for frame in changed_frames])
        after = prepare_forecast_inputs(recomputed, fold)
        assert before.history_inputs.equals(after.history_inputs)
        assert before.history_targets.equals(after.history_targets)
        assert before.prediction_inputs.equals(after.prediction_inputs)
        assert before.preprocessing == after.preprocessing
        assert not prepare_validation_targets(original, fold).equals(prepare_validation_targets(recomputed, fold))
        seventh = fold.series_rows[0].validation_start + 6
        assert original["lag_1"][seventh].as_py() != recomputed["lag_1"][seventh].as_py()
        assert original["price_lag_1"][seventh].as_py() != recomputed["price_lag_1"][seventh].as_py()


def test_missing_dates_unaligned_series_duplicates_and_evaluation_source_rejected():
    table = feature_table()
    for invalid in (table.slice(1), table.take(pa.array([*range(5), 4, *range(5, 180)])),
                    table.take(pa.array([*range(90, 180), *range(90)]))):
        with pytest.raises(DatasetError):
            generate_folds(invalid, (6,))
    field = table.schema.field("source_id")
    evaluation = table.set_column(table.schema.get_field_index("source_id"), field,
                                  pa.array(["SYNTH_evaluation"] * table.num_rows))
    with pytest.raises(DatasetError, match="validation-history"):
        generate_folds(evaluation, (6,))
    with pytest.raises(DatasetError, match="validation-history"):
        generate_folds(feature_table(1914))


@pytest.mark.parametrize("origins,horizon", [((1, 2), 28), ((50, 10), 28), ((80,), 28), ((0,), 28),
                                           ((1886,), 28), ((1,), 0), ((1,), 29), ((), 28)])
def test_invalid_origins_horizons_rejected(origins, horizon):
    with pytest.raises(DatasetError):
        generate_folds(feature_table(), origins, horizon)


def test_feature_availability_and_evaluation_policy_contract():
    policy = {entry["name"]: entry["fixed_origin_use"] for entry in availability_contract(FeatureConfig())}
    assert policy["units_sold"] == "history_label_or_separate_scoring_label"
    assert policy["lag_1"] == policy["rolling_zero_ratio_7"] == policy["price_lag_1"] == "history_only_at_fixed_origin"
    assert policy["day_of_week"] == "derive_from_forecast_date"
    assert policy["event_1"] == policy["snap_active"] == "unavailable_future_without_origin_dated_schedule"
    assert policy["item_id"] == "training_identity_at_origin"
    assert set(backtest.EVALUATION_METRICS) == {"MAE", "RMSE", "WAPE", "bias", "MASE_optional"}
    assert "zero" in backtest.EVALUATION_METRICS["WAPE"]["undefined"]
    assert backtest.EVALUATION_METRICS["MASE_optional"]["seasonal_period_days"] == 7


def test_real_pipeline_contract_repeats_and_never_opens_synthetic_holdout(synthetic, tmp_path, monkeypatch):
    prepared, _ = run(synthetic, tmp_path)
    feature_dir, output = tmp_path / "features", tmp_path / "backtest"
    run_features(prepared, feature_dir)
    opened, hashed = [], []
    original_open = pq.ParquetFile

    def open_parquet(path, *args, **kwargs):
        opened.append(path)
        return original_open(path, *args, **kwargs)

    def hash_path(path):
        hashed.append(path)
        return file_metadata(path)

    monkeypatch.setattr(pq, "ParquetFile", open_parquet)
    for module in (backtest, eda, preprocess):
        monkeypatch.setattr(module, "file_metadata", hash_path)
    manifest = run_backtest(prepared, feature_dir, output, (1, 2), 1)
    assert run_backtest(prepared, feature_dir, output, (1, 2), 1) == manifest
    assert json.loads((output / "manifest.json").read_text()) == manifest
    folds = json.loads((output / "folds.json").read_text())["folds"]
    assert [fold["training"]["row_count"] for fold in folds] == [2, 4]
    assert [fold["validation_targets"]["row_count"] for fold in folds] == [2, 2]
    assert manifest["model_input_contract"]["optional_known_ahead_covariates"] == []
    assert set(opened) == {prepared / eda.DEVELOPMENT_PATH, feature_dir / "features.parquet"}
    assert all(path in (prepared / eda.DEVELOPMENT_PATH, prepared / "manifest.json", feature_dir / "features.parquet",
                        feature_dir / "manifest.json") or path.name == "folds.json" for path in hashed)
    with pytest.raises(DatasetError, match="different contents"):
        run_backtest(prepared, feature_dir, output, (1,), 2)
    assert json.loads((output / "manifest.json").read_text()) == manifest


def test_pipeline_rejects_feature_alias_checksum_and_unsafe_output(synthetic, tmp_path, monkeypatch):
    prepared, _ = run(synthetic, tmp_path)
    feature_dir, output = tmp_path / "features", tmp_path / "backtest"
    run_features(prepared, feature_dir)
    with pytest.raises(DatasetError, match="separate from source"):
        run_backtest(prepared, feature_dir, feature_dir / "folds", (1,), 1)
    path = feature_dir / "features.parquet"
    original = path.read_bytes()
    path.write_bytes(b"x" + original[1:])
    with pytest.raises(DatasetError, match="checksum"):
        load_verified_features(prepared, feature_dir)
    path.unlink()
    path.symlink_to(prepared / "holdout/sales.parquet")
    monkeypatch.setattr(backtest, "file_metadata", lambda _: pytest.fail("Reject holdout alias before hashing"))
    monkeypatch.setattr(pq, "ParquetFile", lambda *_: pytest.fail("Reject holdout alias before reading"))
    with pytest.raises(DatasetError, match="declared paths"):
        load_verified_features(prepared, feature_dir)
    assert not output.exists()
