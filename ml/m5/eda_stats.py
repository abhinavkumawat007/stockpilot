"""Descriptive EDA calculations. These tables are never model-fitting features."""

import numpy as np
import pandas as pd

from ml.m5.dataset import DatasetError


def distribution(values) -> dict:
    observed = pd.Series(values).dropna().astype("float64")
    result = {"n": int(len(observed)), "mean": None, "std": None, "min": None,
              "q05": None, "q25": None, "median": None, "q75": None, "q95": None, "q99": None, "max": None}
    if not observed.empty:
        quantiles = observed.quantile([.05, .25, .5, .75, .95, .99])
        result.update(mean=float(observed.mean()), min=float(observed.min()), max=float(observed.max()),
                      **dict(zip(("q05", "q25", "median", "q75", "q95", "q99"), map(float, quantiles), strict=True)))
        if len(observed) >= 2:
            result["std"] = float(observed.std(ddof=1))
    return result


def percent(numerator: int, denominator: int | None) -> float | None:
    return numerator * 100 / denominator if denominator else None


def longest_zero_run(dates, values) -> int:
    """Missing dates and observations interrupt a known consecutive zero run."""
    best = current = 0
    previous = None
    for day, value in zip(dates, values, strict=True):
        if previous is not None and day - previous != pd.Timedelta(days=1):
            current = 0
        current = current + 1 if pd.notna(value) and value == 0 else 0
        best = max(best, current)
        previous = day
    return best


def price_values(frame: pd.DataFrame) -> pd.Series:
    parsed = pd.to_numeric(frame["sell_price"], errors="coerce").astype("float64")
    if (frame["sell_price"].notna() & (~np.isfinite(parsed) | parsed.lt(0))).any():
        raise DatasetError("Non-finite or invalid recorded selling price in development data.")
    return parsed


def series_statistics(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, spikes = [], []
    for series_id, group in frame.groupby("series_id", sort=True):
        group = group.sort_values("date")
        units = group["units_sold"].dropna()
        positive = units[units > 0]
        zero_count = int(units.eq(0).sum())
        nonzero = distribution(positive)
        priced = price_values(group)
        paired = group.loc[priced.notna() & group["units_sold"].notna()].assign(price=priced)
        pearson = spearman = None
        if len(paired) >= 3 and paired["price"].nunique() > 1 and paired["units_sold"].nunique() > 1:
            pearson = float(paired["price"].corr(paired["units_sold"]))
            spearman = float(paired["price"].rank().corr(paired["units_sold"].rank()))
        fence = None
        spike_count = None
        if len(positive) >= 4:
            q1, q3 = positive.quantile([.25, .75])
            fence = float(q3 + 1.5 * (q3 - q1))
            selected = group.loc[group["units_sold"] > fence, ["series_id", "date", "units_sold"]].copy()
            selected["upper_fence"] = fence
            spikes.append(selected)
            spike_count = len(selected)
        priced_stats = distribution(priced)
        rows.append({
            "series_id": series_id, "item_id": group["item_id"].iloc[0], "store_id": group["store_id"].iloc[0],
            "observed_days": len(units), "missing_sales_days": int(group["units_sold"].isna().sum()),
            "total_units": sum(map(int, units)) if len(units) else None,
            **{f"daily_{key}": value for key, value in distribution(units).items() if key != "n"},
            "zero_sales_days": zero_count, "zero_sales_pct": percent(zero_count, len(units)),
            "nonzero_sales_days": len(positive), "longest_zero_run_days": longest_zero_run(group["date"], group["units_sold"]),
            "adi_observed_days_per_nonzero": len(units) / len(positive) if len(positive) else None,
            "nonzero_mean": nonzero["mean"], "nonzero_std": nonzero["std"],
            "nonzero_cv_squared": (nonzero["std"] / nonzero["mean"])**2 if nonzero["std"] is not None else None,
            "missing_price_days": int(priced.isna().sum()), "missing_price_pct": percent(int(priced.isna().sum()), len(group)),
            "priced_days": int(priced.notna().sum()), "distinct_prices": int(priced.nunique()),
            "price_min": priced_stats["min"], "price_max": priced_stats["max"], "price_std": priced_stats["std"],
            "price_sales_pairs": len(paired), "price_sales_pearson": pearson, "price_sales_spearman": spearman,
            "positive_sales_upper_fence": fence, "spike_days": spike_count,
        })
    statistics = pd.DataFrame(rows)
    total = statistics["total_units"].sum(min_count=1)
    statistics["sales_share_pct"] = statistics["total_units"] / total * 100 if pd.notna(total) and total > 0 else np.nan
    flagged = pd.concat(spikes, ignore_index=True) if spikes else pd.DataFrame(columns=["series_id", "date", "units_sold", "upper_fence"])
    return statistics, flagged


def daily_totals(frame: pd.DataFrame) -> pd.DataFrame:
    daily = frame.groupby("date", sort=True).agg(
        units_sold=("units_sold", lambda values: values.sum(min_count=1)),
        observed_series_days=("units_sold", "count"),
    )
    daily["complete_day"] = daily["observed_series_days"].eq(frame["series_id"].nunique())
    complete = daily["units_sold"].where(daily["complete_day"]).asfreq("D")
    for window in (7, 28):
        daily[f"descriptive_mean_{window}d"] = complete.rolling(window, min_periods=window).mean().reindex(daily.index)
    return daily.reset_index()


def period_totals(daily: pd.DataFrame, period: str) -> pd.DataFrame:
    """M5 calendar weeks start Saturday. Mark partial periods explicitly."""
    dates = daily["date"].dt.to_period(period)
    rows = []
    for key, group in daily.groupby(dates, sort=True):
        start, end = key.start_time.normalize(), key.end_time.normalize()
        expected = (end - start).days + 1
        complete_days = int(group["complete_day"].sum())
        total = group["units_sold"].sum(min_count=1)
        rows.append({"period_start": start, "period_end": end, "expected_days": expected,
                     "dates_present": len(group), "complete_days": complete_days,
                     "complete_period": complete_days == expected,
                     "units_sold": total,
                     "mean_daily_units": total / len(group) if complete_days == len(group) else None})
    return pd.DataFrame(rows)


def seasonality(daily: pd.DataFrame, monthly: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    complete = daily[daily["complete_day"]]
    weekdays = []
    for number, name in enumerate(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")):
        values = complete.loc[complete["date"].dt.dayofweek == number, "units_sold"]
        stats = distribution(values)
        weekdays.append({"weekday": name, "sample_days": len(values), "mean_daily_units": stats["mean"],
                         "median_daily_units": stats["median"]})
    months = []
    for number in range(1, 13):
        group = monthly[monthly["complete_period"] & monthly["period_start"].dt.month.eq(number)]
        days = int(group["complete_days"].sum())
        months.append({"month": number, "complete_months": len(group), "sample_days": days,
                       "mean_daily_units": float(group["units_sold"].sum() / days) if days else None,
                       "mean_monthly_units": float(group["units_sold"].mean()) if len(group) else None})
    return pd.DataFrame(weekdays), pd.DataFrame(months)


def sales_group(values: pd.Series) -> dict:
    stats = distribution(values)
    return {"observations": stats["n"], "missing_sales": int(values.isna().sum()),
            "zero_sales_pct": percent(int(values.eq(0).sum()), stats["n"]),
            **{key: value for key, value in stats.items() if key != "n"}}


def price_analysis(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    priced = frame.assign(price=price_values(frame))
    observed = priced[priced["price"].notna()]
    levels = [{"selling_price": float(price), **sales_group(group["units_sold"])}
              for price, group in observed.groupby("price", sort=True)]
    bands = []
    if not observed.empty:
        edges = np.unique(np.quantile(observed["price"], [0, .25, .5, .75, 1]))
        if len(edges) == 1:
            bands.append({"lower_price": float(edges[0]), "upper_price": float(edges[0]), **sales_group(observed["units_sold"])})
        else:
            categories = pd.cut(observed["price"], edges, include_lowest=True, labels=False)
            for index in range(len(edges) - 1):
                group = observed.loc[categories.eq(index)]
                bands.append({"lower_price": float(edges[index]), "upper_price": float(edges[index + 1]),
                              **sales_group(group["units_sold"])})
    presence = [{"price_status": status, **sales_group(group["units_sold"])}
                for status, group in (("recorded", observed), ("missing", priced[priced["price"].isna()]))]
    missing = []
    for key, group in priced.groupby(priced["date"].dt.to_period("M"), sort=True):
        count = int(group["price"].isna().sum())
        missing.append({"month_start": key.start_time.normalize(), "series_days": len(group),
                        "missing_price_rows": count, "missing_price_pct": percent(count, len(group))})
    group_columns = list(sales_group(pd.Series(dtype="float64")))
    return {"price_levels": pd.DataFrame(levels, columns=["selling_price", *group_columns]),
            "price_bands": pd.DataFrame(bands, columns=["lower_price", "upper_price", *group_columns]),
            "price_presence": pd.DataFrame(presence), "monthly_missing_prices": pd.DataFrame(missing)}


def calendar_analysis(frame: pd.DataFrame, daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    present = frame[["event_status_1", "event_status_2"]].eq("present").any(axis=1)
    absent = frame[["event_status_1", "event_status_2"]].eq("absent").all(axis=1)
    events = frame[["date"]].assign(event_state=np.select([present, absent], ["event", "non-event"], default="unknown")).drop_duplicates()
    event_daily = daily[daily["complete_day"]].merge(events, on="date", validate="one_to_one")
    event_rows = []
    for status in ("non-event", "event", "unknown"):
        group = event_daily[event_daily["event_state"] == status]
        event_rows.append({"event_state": status, "sample_days": len(group),
                           "series_day_observations": int(group["observed_series_days"].sum()),
                           "mean_daily_units": distribution(group["units_sold"])["mean"],
                           "median_daily_units": distribution(group["units_sold"])["median"]})

    flag = pd.Series("unknown", index=frame.index, dtype="string")
    for state in ("CA", "TX", "WI"):
        state_rows = frame["state_id"].eq(state)
        relevant = frame[f"snap_{state}"]
        flag.loc[state_rows & relevant.eq(True).fillna(False)] = "active"
        flag.loc[state_rows & relevant.eq(False).fillna(False)] = "inactive"
    tagged = frame.assign(snap_status=flag)
    expected = frame.groupby("state_id")["series_id"].nunique()
    per_day = tagged.groupby(["state_id", "date", "snap_status"], sort=True).agg(
        units_sold=("units_sold", lambda values: values.sum(min_count=1)), observed=("units_sold", "count"),
    ).reset_index()
    if per_day.duplicated(["state_id", "date"]).any():
        raise DatasetError("Conflicting state-specific SNAP flags within one day.")
    per_day = per_day[per_day["observed"].eq(per_day["state_id"].map(expected))]
    snap_rows = []
    for state in sorted(expected.index):
        for status in ("inactive", "active", "unknown"):
            group = per_day[per_day["state_id"].eq(state) & per_day["snap_status"].eq(status)]
            snap_rows.append({"state_id": state, "snap_status": status, "sample_days": len(group),
                              "series_day_observations": int(group["observed"].sum()),
                              "mean_daily_units": distribution(group["units_sold"])["mean"],
                              "median_daily_units": distribution(group["units_sold"])["median"]})
    return pd.DataFrame(event_rows), pd.DataFrame(snap_rows)


def analyze(frame: pd.DataFrame) -> tuple[dict, dict[str, pd.DataFrame]]:
    series, spikes = series_statistics(frame)
    daily = daily_totals(frame)
    weekly, monthly = period_totals(daily, "W-FRI"), period_totals(daily, "M")
    weekday, month_of_year = seasonality(daily, monthly)
    events, snap = calendar_analysis(frame, daily)
    prices = price_analysis(frame)
    observed = frame["units_sold"].dropna()
    total = sum(map(int, observed)) if len(observed) else None
    ordered = series.sort_values(["total_units", "series_id"], ascending=[False, True], na_position="last")
    summary = {
        "observations": len(frame), "series_count": len(series), "total_units": total,
        "series_day_distribution": distribution(frame["units_sold"]),
        "aggregate_daily_distribution": distribution(daily.loc[daily["complete_day"], "units_sold"]),
        "zero_sales_rows": int(frame["units_sold"].eq(0).sum()),
        "zero_sales_pct": percent(int(frame["units_sold"].eq(0).sum()), int(frame["units_sold"].count())),
        "missing_price_rows": int(frame["sell_price"].isna().sum()),
        "missing_price_pct": percent(int(frame["sell_price"].isna().sum()), len(frame)),
        "missing_price_key_rows": int(frame["price_record_present"].eq(False).sum()),
        "positive_sales_missing_price_rows": int((frame["sell_price"].isna() & frame["units_sold"].gt(0)).sum()),
        "sales_concentration_pct": {f"top_{n}_series": percent(int(ordered.head(n)["total_units"].sum()), total) for n in (1, 5, 10)},
        "variability": {column: distribution(series[column]) for column in ("daily_std", "zero_sales_pct",
                            "adi_observed_days_per_nonzero", "nonzero_cv_squared", "longest_zero_run_days")},
        "all_zero_series": int((series["observed_days"].gt(0) & series["nonzero_sales_days"].eq(0)).sum()),
        "series_with_adi": int(series["adi_observed_days_per_nonzero"].count()),
        "series_with_nonzero_cv_squared": int(series["nonzero_cv_squared"].count()),
        "spike_rule": "Strictly above Q3 + 1.5 × IQR of positive quantities, with at least four positive observations per series.",
        "flagged_spike_rows": len(spikes), "series_with_spike_threshold": int(series["positive_sales_upper_fence"].count()),
        "complete_weeks": int(weekly["complete_period"].sum()), "partial_weeks": int((~weekly["complete_period"]).sum()),
        "complete_months": int(monthly["complete_period"].sum()), "partial_months": int((~monthly["complete_period"]).sum()),
        "distinct_recorded_prices": int(frame["sell_price"].nunique()),
        "series_with_price_correlation": int(series["price_sales_spearman"].count()),
        "individual_series_shown": sorted(series["series_id"])[:3],
    }
    largest = frame[["series_id", "date", "units_sold"]].dropna(subset=["units_sold"]).sort_values(
        ["units_sold", "series_id", "date"], ascending=[False, True, True]).head(20)
    return summary, {"series_statistics": series, "spikes": spikes, "largest_observations": largest,
                     "daily_totals": daily, "weekly_totals": weekly, "monthly_totals": monthly,
                     "weekday_seasonality": weekday, "month_seasonality": month_of_year,
                     "event_patterns": events, "snap_patterns": snap, **prices}
