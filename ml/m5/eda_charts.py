"""Deterministic, headless visualizations for the development-only EDA report."""

import calendar
import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "stockpilot-matplotlib"))

import matplotlib

matplotlib.use("Agg")
from matplotlib import dates as mdates, pyplot as plt
import numpy as np
import pandas as pd


matplotlib_version = matplotlib.__version__
ORANGE = "#C65024"
TEAL = "#087F60"
INK = "#262626"
MUTED = "#737373"
STYLE = {"font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 11,
         "axes.labelcolor": INK, "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED,
         "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#D1CECA",
         "axes.titleweight": "medium", "axes.grid": True, "grid.color": "#E8E5E1", "grid.linewidth": .7,
         "axes.axisbelow": True, "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF",
         "legend.frameon": False, "savefig.dpi": 140}


def dates_axis(ax) -> None:
    locator = mdates.AutoDateLocator(minticks=3, maxticks=7)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))


def label_bars(ax, bars, labels) -> None:
    ax.bar_label(bars, labels=labels, padding=3, color=MUTED, fontsize=8)
    ax.margins(y=.15)


def make_charts(frame: pd.DataFrame, summary: dict, tables: dict[str, pd.DataFrame], context: dict, output: Path) -> None:
    scope = (f"M5 development · {context['series_count']} series · {', '.join(context['stores'])} · "
             f"{context['date_coverage']['start']} to {context['date_coverage']['end']}")

    def save(fig, filename, title):
        fig.suptitle(f"{title}\n{scope}", fontsize=13, fontweight="medium", linespacing=1.5)
        fig.savefig(output / filename, metadata={"Software": "StockPilot M5 EDA"})
        plt.close(fig)

    def labels(series):
        return series["item_id"] if len(context["stores"]) == 1 else series["series_id"]

    with plt.rc_context(STYLE):
        daily = tables["daily_totals"]
        fig, ax = plt.subplots(figsize=(11, 4.4), layout="constrained")
        ax.plot(daily["date"], daily["units_sold"], color=MUTED, alpha=.43, lw=.65, label="Recorded daily units")
        ax.plot(daily["date"], daily["descriptive_mean_7d"], color=ORANGE, lw=1, label="7-day trailing mean")
        ax.plot(daily["date"], daily["descriptive_mean_28d"], color=TEAL, lw=1.7, label="28-day trailing mean")
        ax.set(ylabel="Units sold / day", xlabel="Date")
        dates_axis(ax); ax.legend(loc="upper left", ncol=3)
        save(fig, "daily-sales.png", "Aggregate daily sales and descriptive moving averages")

        fig, axes = plt.subplots(2, 1, figsize=(11, 6.6), layout="constrained")
        for ax, period, table in zip(axes, ("Week (Saturday–Friday)", "Calendar month"),
                                     (tables["weekly_totals"], tables["monthly_totals"]), strict=True):
            complete = table["complete_period"]
            ax.plot(table["period_start"], table["units_sold"].where(complete), color=ORANGE, lw=1.2, label="Complete periods")
            partial = table[~complete]
            ax.scatter(partial["period_start"], partial["units_sold"], facecolors="none", edgecolors=INK, s=48, label="Partial periods", zorder=3)
            for row in partial.itertuples():
                ax.annotate(f"{row.complete_days}/{row.expected_days} days", (row.period_start, row.units_sold),
                            xytext=(4, 7), textcoords="offset points", fontsize=8)
            ax.set(title=period, ylabel="Recorded units", xlabel="Period start"); dates_axis(ax)
            ax.legend(loc="upper left", ncol=2)
        save(fig, "period-sales.png", "Weekly and monthly totals with partial periods identified")

        weekday, month = tables["weekday_seasonality"], tables["month_seasonality"]
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.7), layout="constrained")
        bars = axes[0].bar(weekday["weekday"].str[:3], weekday["mean_daily_units"].astype(float), color=ORANGE)
        label_bars(axes[0], bars, [f"n={n}" for n in weekday["sample_days"]]); axes[0].set(title="Weekday", ylabel="Mean aggregate units / day")
        bars = axes[1].bar([calendar.month_abbr[n] for n in month["month"]], month["mean_daily_units"].astype(float), color=TEAL)
        label_bars(axes[1], bars, [str(n) for n in month["complete_months"]]); axes[1].set(title="Month of year · labels show complete months", ylabel="Mean aggregate units / day")
        axes[1].tick_params(axis="x", rotation=40)
        if not month["complete_months"].any():
            axes[1].text(.5, .5, "No complete observed months", ha="center", transform=axes[1].transAxes)
        save(fig, "seasonality.png", "Calendar seasonality using complete observed days and months")

        series = tables["series_statistics"].sort_values(["total_units", "series_id"], ascending=[False, True])
        y = np.arange(1, len(series) + 1)
        fig, axes = plt.subplots(1, 2, figsize=(12, 8), layout="constrained")
        bars = axes[0].barh(y, series["total_units"], color=ORANGE)
        axes[0].set(yticks=y, yticklabels=labels(series), xlabel="Total units sold", title="Sales concentration")
        axes[0].bar_label(bars, labels=[f"{value:.1f}%" if pd.notna(value) else "" for value in series["sales_share_pct"]], padding=3, fontsize=8); axes[0].margins(x=.2)
        distributions = [frame.loc[frame["series_id"].eq(key), "units_sold"].dropna().to_numpy() for key in series["series_id"]]
        axes[1].boxplot(distributions, orientation="horizontal", positions=y, tick_labels=labels(series),
                        patch_artist=True, boxprops={"facecolor": "#F3D2C2", "edgecolor": ORANGE},
                        medianprops={"color": INK}, flierprops={"markersize": 2, "alpha": .45, "markeredgecolor": MUTED})
        axes[1].set(xlabel="Observed units / series-day", title="Daily distributions (zeros included)")
        for ax in axes:
            ax.set_ylim(len(series) + .6, .4); ax.grid(axis="y", visible=False)
        save(fig, "product-distributions.png", "Product/store sales totals and observed daily distributions")

        selected = summary["individual_series_shown"]
        fig, axes = plt.subplots(len(selected), 1, figsize=(11, 2.25 * len(selected) + 1), sharex=True, squeeze=False, layout="constrained")
        for ax, key in zip(axes[:, 0], selected, strict=True):
            group = frame[frame["series_id"].eq(key)].sort_values("date")
            flagged = tables["spikes"][tables["spikes"]["series_id"].eq(key)]
            ax.plot(group["date"], group["units_sold"], lw=.7, color=MUTED, label="Observed")
            ax.plot(group["date"], group["units_sold"].rolling(28, min_periods=28).mean(), color=TEAL, lw=1.3, label="28-day mean")
            ax.scatter(flagged["date"], flagged["units_sold"], s=9, color=ORANGE, label="Descriptive spike", zorder=3)
            ax.set(title=key, ylabel="Units/day"); dates_axis(ax)
        axes[0, 0].legend(loc="upper left", ncol=3); axes[-1, 0].set_xlabel("Date")
        save(fig, "individual-series.png", "Identifier-selected histories and flagged positive-sales spikes")

        series = series.sort_values(["zero_sales_pct", "series_id"], ascending=[False, True])
        y = np.arange(len(series))
        fig, axes = plt.subplots(1, 3, figsize=(15, 7), layout="constrained", gridspec_kw={"width_ratios": [1.5, 1, 1]})
        axes[0].barh(y, series["zero_sales_pct"], color=ORANGE); axes[0].set(yticks=y, yticklabels=labels(series), xlim=(0, 100), xlabel="Zero sales (%)", title="Intermittency by series")
        axes[0].invert_yaxis(); axes[0].grid(axis="y", visible=False)
        valid = series.dropna(subset=["adi_observed_days_per_nonzero", "nonzero_cv_squared"])
        axes[1].scatter(valid["adi_observed_days_per_nonzero"], valid["nonzero_cv_squared"], color=TEAL, edgecolor=INK, alpha=.8)
        axes[1].set(xlabel="Observed days / nonzero day", ylabel="CV² of nonzero quantities", title=f"Positive-sales variability · n={len(valid)}")
        axes[2].hist(series["daily_std"].dropna(), bins="auto" if len(series) > 1 else 1, color="#DC9A63", edgecolor=INK)
        axes[2].set(xlabel="Sample daily sales SD", ylabel="Number of series", title="Daily sales variability")
        save(fig, "intermittency.png", "Zero-heavy sales and variability across the selected series")

        bands = tables["price_bands"]
        fig, axes = plt.subplots(1, 2, figsize=(12, 5.1), layout="constrained")
        ax = axes[0]
        if not bands.empty:
            x = np.arange(len(bands))
            median = bands["median"].to_numpy(dtype=float)
            errors = np.vstack([median - bands["q25"].to_numpy(dtype=float), bands["q75"].to_numpy(dtype=float) - median])
            ax.errorbar(x, median, yerr=errors, fmt="o", color=ORANGE, capsize=5, label="Median and IQR")
            ax.scatter(x, bands["mean"], marker="D", color=TEAL, label="Mean", s=27)
            ax.set_xticks(x, [f"{r.lower_price:.3g}–{r.upper_price:.3g}\nn={r.observations:,}" for r in bands.itertuples()]); ax.legend()
        else:
            ax.text(.5, .5, "No recorded price observations", ha="center", transform=ax.transAxes)
        ax.set(title="Observed price bands", xlabel="Weekly selling price (source units)", ylabel="Units / series-day")
        correlated = series.dropna(subset=["price_std", "price_sales_spearman"])
        axes[1].scatter(correlated["price_std"], correlated["price_sales_spearman"], color=TEAL, edgecolor=INK, alpha=.85)
        axes[1].axhline(0, color=MUTED, lw=.8); axes[1].set(ylim=(-1, 1), title=f"Within-series association · n={len(correlated)} series",
                           xlabel="Recorded selling-price SD", ylabel="Spearman rank correlation")
        save(fig, "price-relationships.png", "Descriptive selling-price relationships on priced observations")

        missing = tables["monthly_missing_prices"]
        ordered = series.sort_values(["missing_price_pct", "series_id"], ascending=[False, True]); y = np.arange(len(ordered))
        fig, axes = plt.subplots(1, 2, figsize=(12, 6.5), layout="constrained")
        axes[0].plot(missing["month_start"], missing["missing_price_pct"], color=ORANGE, lw=1.6)
        axes[0].set(ylim=(0, 100), xlabel="Month", ylabel="Missing prices (%)", title="Missing price coverage over time"); dates_axis(axes[0])
        axes[1].barh(y, ordered["missing_price_pct"], color=TEAL); axes[1].set(yticks=y, yticklabels=labels(ordered), xlim=(0, 100), xlabel="Missing prices (%)", title="Coverage by series")
        axes[1].invert_yaxis(); axes[1].grid(axis="y", visible=False)
        save(fig, "missing-prices.png", "Missing selling-price observations by month and series")

        events = tables["event_patterns"].query("sample_days > 0"); snap = tables["snap_patterns"].query("sample_days > 0")
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout="constrained")
        bars = axes[0].bar(events["event_state"], events["mean_daily_units"], color=ORANGE); label_bars(axes[0], bars, [f"{n:,} days" for n in events["sample_days"]]); axes[0].set(title="Calendar event status", ylabel="Mean aggregate units / day")
        bars = axes[1].bar(snap["state_id"] + " " + snap["snap_status"], snap["mean_daily_units"], color=TEAL); label_bars(axes[1], bars, [f"{n:,} days" for n in snap["sample_days"]]); axes[1].set(title="Relevant state SNAP flag", ylabel="Mean state aggregate units / day")
        save(fig, "calendar-patterns.png", "Event and SNAP associations in observed sales")
