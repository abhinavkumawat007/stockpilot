"""Origin-aware, paired diagnostics over verified observed-sales forecasts."""

from itertools import combinations

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from ml.m5.backtest import FORECAST_KEYS, TARGET_SCHEMA, format_validation_targets, require_schema
from ml.m5.baseline_evaluation import MODEL_VERSIONS as BASELINE_VERSIONS
from ml.m5.baselines import observed_history
from ml.m5.dataset import DatasetError
from ml.m5.evaluation import MODEL_COLUMNS, SCORED_SCHEMA, error_metrics, score_fold_predictions
from ml.m5.lightgbm_evaluation import MODEL as DIRECT, MODEL_VERSION as DIRECT_VERSION
from ml.m5.recursive_evaluation import MODEL as RECURSIVE, MODEL_VERSION as RECURSIVE_VERSION


MODELS = {**BASELINE_VERSIONS, DIRECT: DIRECT_VERSION, RECURSIVE: RECURSIVE_VERSION}
KEYS = ("cohort", "fold_id", *FORECAST_KEYS)
ERROR_METRICS = ("mae", "rmse", "wape", "bias")
GROUP_RULES = {
    "minimum_observed_days": 28,
    "insufficient": "fewer than 28 observed history days",
    "all_zero": "at least 28 observed days, no positive sales",
    "low_zero": "observed zero ratio < 0.25",
    "medium_zero": "0.25 <= observed zero ratio < 0.75",
    "high_zero": "0.75 <= observed zero ratio < 1",
    "history_cutoff": "inclusive forecast origin",
}
BOOTSTRAP_SEED = 42
BOOTSTRAP_REPLICATES = 2000
TIE_TOLERANCE = 1e-12


def read_source_labels(source, fold) -> pa.Table:
    """Independently read the normalized development targets for this exact fold."""
    table = pq.read_table(source.root / "prepared/development/sales.parquet", columns=TARGET_SCHEMA.names,
                          filters=[("date", ">=", fold.validation_start), ("date", "<=", fold.validation_end)])
    # Prepared sales are non-nullable; the shared evaluation contract permits null labels.
    expected = TARGET_SCHEMA.set(TARGET_SCHEMA.get_field_index("units_sold"),
                                 TARGET_SCHEMA.field("units_sold").with_nullable(False))
    require_schema(table, expected, "Prepared source target")
    return format_validation_targets(table.cast(TARGET_SCHEMA).sort_by([("series_id", "ascending"), ("date", "ascending")]), fold)


def aligned_predictions(table: pa.Table, folds, labels, cohort: str, versions: dict[str, str]) -> pa.Table:
    """Check coverage against independently dated source labels, accepting arbitrary row order."""
    require_schema(table, SCORED_SCHEMA, "Reference prediction")
    expected_count = sum(fold.validation_count for fold in folds) * len(versions)
    if (table.num_rows != expected_count or set(table["cohort"].to_pylist()) != {cohort}
            or set(table["fold_id"].to_pylist()) != {fold.fold_id for fold in folds}
            or set(table["model"].to_pylist()) != set(versions)):
        raise DatasetError("Reference model, cohort or fold coverage differs.")
    scored = []
    for fold in folds:
        parts = []
        expected = labels[fold.fold_id]
        if expected["units_sold"].null_count:
            raise DatasetError("Frozen comparison labels must be complete.")
        for name in versions:
            part = table.filter(pc.and_(pc.equal(table["fold_id"], fold.fold_id), pc.equal(table["model"], name)))
            part = part.sort_by([("series_id", "ascending"), ("date", "ascending")])
            if not part.select((*FORECAST_KEYS, "units_sold")).equals(expected):
                raise DatasetError("Reference target keys or recorded quantities differ from frozen labels.")
            parts.append(part.drop(["units_sold"]))
        scored.append(score_fold_predictions(pa.concat_tables(parts), expected, fold, cohort, versions))
    return pa.concat_tables(scored)


def history_statistics(values) -> dict:
    history = observed_history(values)
    observed = history[np.isfinite(history)]
    positive = observed[observed > 0]
    n = len(observed)
    zero_ratio = float(np.mean(observed == 0)) if n else None
    if n < GROUP_RULES["minimum_observed_days"]:
        group = "insufficient"
    elif not len(positive):
        group = "all_zero"
    elif zero_ratio < .25:
        group = "low_zero"
    elif zero_ratio < .75:
        group = "medium_zero"
    else:
        group = "high_zero"
    return {
        "history_days": len(history), "observed_days": n, "missing_days": len(history) - n,
        "positive_days": len(positive), "zero_ratio": zero_ratio,
        "positive_frequency": len(positive) / n if n else None,
        "average_demand_interval_observed_days": n / len(positive) if len(positive) else None,
        "mean_observed_units": float(observed.mean()) if n else None,
        "sample_std_observed_units": float(observed.std(ddof=1)) if n > 1 else None,
        "sample_std_positive_units": float(positive.std(ddof=1)) if len(positive) > 1 else None,
        "demand_group": group,
    }


def grouped_metrics(frame: pd.DataFrame, keys: tuple[str, ...]) -> pd.DataFrame:
    rows = []
    for key, group in frame.groupby([*MODEL_COLUMNS, *keys], sort=True, dropna=False):
        rows.append(dict(zip((*MODEL_COLUMNS, *keys), key, strict=True))
                    | {"series_count": group.series_id.nunique(),
                       "series_fold_count": group[["series_id", "fold_id"]].drop_duplicates().shape[0]}
                    | error_metrics(group.prediction, group.units_sold))
    return pd.DataFrame(rows)


def rankings(frame: pd.DataFrame, keys: tuple[str, ...] = ()) -> pd.DataFrame:
    """Rank error measures only; preserve signed bias and undefined WAPE."""
    result = frame.copy()
    group = result.groupby(["cohort", *keys], sort=False)
    for metric in ("mae", "rmse", "wape"):
        result[f"{metric}_rank"] = group[metric].rank(method="min", ascending=True).astype("Int64")
    return result.sort_values(["cohort", *keys, "mae_rank", "model"]).reset_index(drop=True)


def series_diagnostics(series_fold: pd.DataFrame, series_rank: pd.DataFrame) -> pd.DataFrame:
    """Keep the complete per-series population and flag recurring signed bias."""
    result = series_rank.copy()
    signs = series_fold.groupby(["cohort", "model", "model_version", "series_id"]).bias.agg(
        overpredicted_folds=lambda v: int((v > TIE_TOLERANCE).sum()),
        underpredicted_folds=lambda v: int((v < -TIE_TOLERANCE).sum()),
        folds="count",
    ).reset_index()
    result = result.merge(signs, on=[*MODEL_COLUMNS, "series_id"], validate="one_to_one")
    result["consistently_overpredicted"] = result.overpredicted_folds.eq(result.folds)
    result["consistently_underpredicted"] = result.underpredicted_folds.eq(result.folds)
    # Use each model's empirical 90th percentile as a descriptive flag, including ties.
    threshold = result.groupby(list(MODEL_COLUMNS)).mae.transform(lambda v: v.quantile(.9))
    result["high_mae_threshold"] = threshold
    result["high_mae"] = result.mae.ge(threshold)
    return result


def paired_diagnostics(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """All 15 pairs; resample whole product clusters with all store series and dates intact."""
    wide = frame.pivot(index=[*KEYS, "item_id", "units_sold"], columns="model", values="prediction").reset_index()
    if wide[list(MODELS)].isna().any().any():
        raise DatasetError("Paired forecast coverage is incomplete.")
    actual = wide.units_sold.to_numpy(dtype=float)
    errors = {name: np.abs(wide[name].to_numpy() - actual) for name in MODELS}
    clusters = sorted(wide.item_id.unique())
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    draws = rng.integers(0, len(clusters), size=(BOOTSTRAP_REPLICATES, len(clusters)))
    aggregate, folds, series = [], [], []
    for reference, candidate in combinations(MODELS, 2):
        ref, cand = errors[reference], errors[candidate]
        delta = cand - ref
        data = wide[["cohort", "fold_id", "series_id", "item_id"]].assign(reference_error=ref, candidate_error=cand, delta=delta)
        identifiers = {"cohort": wide.cohort.iloc[0], "reference": reference, "candidate": candidate}
        by_series = data.groupby("series_id", sort=True).agg(reference_mae=("reference_error", "mean"),
                    candidate_mae=("candidate_error", "mean"), mae_delta=("delta", "mean"), observations=("delta", "size"))
        by_series["outcome"] = np.select([by_series.mae_delta < -TIE_TOLERANCE, by_series.mae_delta > TIE_TOLERANCE],
                                         ["win", "loss"], default="tie")
        for identifier, values in by_series.iterrows():
            series.append(identifiers | {"series_id": identifier} | values.to_dict())
        for fold, group in data.groupby("fold_id", sort=True):
            base = float(group.reference_error.mean())
            change = float(group.delta.mean())
            folds.append(identifiers | {"fold_id": fold, "observations": len(group), "reference_mae": base,
                                        "candidate_mae": float(group.candidate_error.mean()), "mae_delta": change,
                                        "relative_mae_change": change / base if base else None})
        grouped = data.groupby("item_id", sort=True).delta.agg(["sum", "size"]).reindex(clusters)
        low, high = None, None
        if len(clusters) >= 2:
            samples = grouped["sum"].to_numpy()[draws].sum(axis=1) / grouped["size"].to_numpy()[draws].sum(axis=1)
            low, high = map(float, np.quantile(samples, [.025, .975]))
        quantiles = np.quantile(delta, [.05, .25, .5, .75, .95])
        base = float(ref.mean())
        change = float(delta.mean())
        aggregate.append(identifiers | {"observations": len(data), "series_count": len(by_series), "item_clusters": len(clusters),
            "reference_mae": base, "candidate_mae": float(cand.mean()), "mae_delta": change,
            "relative_mae_change": change / base if base else None,
            "series_wins": int(by_series.outcome.eq("win").sum()), "series_losses": int(by_series.outcome.eq("loss").sum()),
            "series_ties": int(by_series.outcome.eq("tie").sum()),
            "delta_p05": quantiles[0], "delta_p25": quantiles[1], "delta_median": quantiles[2],
            "delta_p75": quantiles[3], "delta_p95": quantiles[4], "cluster_bootstrap_p025": low,
            "cluster_bootstrap_p975": high})
    return {"paired_aggregate": pd.DataFrame(aggregate), "paired_fold": pd.DataFrame(folds),
            "paired_series": pd.DataFrame(series)}
