"""Charts from the complete verified comparison tables."""

import numpy as np
import pandas as pd

from ml.m5.comparison import MODELS, DIRECT, RECURSIVE
from ml.m5.eda_charts import STYLE, plt


LABELS = dict(zip(MODELS, ("Naïve", "Seasonal naïve", "MA(7)", "MA(28)", "Direct LGBM", "Recursive LGBM"), strict=True))
COLORS = dict(zip(MODELS, ("#737373", "#9A6A39", "#087F60", "#6D7BA8", "#C65024", "#295C97"), strict=True))


def save(fig, output, name, title, subtitle):
    fig.suptitle(f"{title}\n{subtitle}", fontsize=12, fontweight="medium")
    fig.savefig(output / name, metadata={"Software": "StockPilot M5 model comparison"})
    plt.close(fig)


def comparison_charts(tables, output, cohort, origins):
    subtitle = f"{cohort} · origins {', '.join(origins)} · 28 days · model v1"
    names = list(MODELS)
    labels = [LABELS[m] for m in names]
    colors = [COLORS[m] for m in names]
    aggregate = tables["aggregate_rankings"].set_index("model").loc[names]
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 3, figsize=(12, 4.5), layout="constrained")
        for metric, ax in zip(("mae", "rmse", "wape"), axes, strict=True):
            values = aggregate[metric] * (100 if metric == "wape" else 1)
            ax.barh(labels, values, color=colors)
            ax.invert_yaxis()
            ax.set_xlabel(f"{metric.upper()} ({'%' if metric == 'wape' else 'units/day'})")
        save(fig, output, "overall-performance.png", "Pooled validation errors", subtitle)

        fig, ax = plt.subplots(figsize=(10, 4.8), layout="constrained")
        folds = tables["fold_rankings"].pivot(index="fold_id", columns="model", values="mae")
        for name in names:
            ax.plot(folds.index, folds[name], marker="o", label=LABELS[name], color=COLORS[name])
        ax.set(ylabel="MAE (units/day)", ylim=(0, None), xticks=range(len(origins)), xticklabels=origins)
        ax.legend(ncol=3)
        save(fig, output, "fold-mae.png", "MAE by forecast origin", subtitle)

        fig, ax = plt.subplots(figsize=(10.5, 4.5), layout="constrained")
        horizon = tables["horizon_metrics"]
        for name in names:
            group = horizon[horizon.model.eq(name)]
            ax.plot(group.horizon_step, group.mae, marker=".", label=LABELS[name], color=COLORS[name])
        ax.set(xlabel="Forecast horizon (days)", ylabel="MAE (units/day)", ylim=(0, None), xticks=[1,7,14,21,28])
        ax.legend(ncol=3)
        save(fig, output, "horizon-mae.png", "Error by horizon", subtitle)

        fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4), layout="constrained")
        group_metrics = tables["horizon_group_metrics"]
        for ax, metric in zip(axes, ("mae", "rmse"), strict=True):
            for name in (DIRECT, RECURSIVE):
                group = group_metrics[group_metrics.model.eq(name)].sort_values("horizon_group", key=lambda x: x.str.split("-").str[0].astype(int))
                ax.plot(group.horizon_group, group[metric], marker="o", label=LABELS[name], color=COLORS[name])
            ax.set(xlabel="Forecast days", ylabel=f"{metric.upper()} (units/day)", ylim=(0, None))
            ax.legend()
        save(fig, output, "direct-recursive.png", "Direct and recursive horizon errors", subtitle)

        fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
        wins = tables["series_win_counts"].set_index("model").loc[names]
        bars = ax.barh(labels, wins.mae_wins, color=colors)
        ax.bar_label(bars, padding=3)
        ax.set(xlabel="Series with minimum MAE (ties included)", xlim=(0, max(1, wins.mae_wins.max()) * 1.15))
        ax.invert_yaxis()
        save(fig, output, "series-wins.png", "Per-series model wins", subtitle)

        fig, ax = plt.subplots(figsize=(11, 5.3), layout="constrained")
        groups = tables["demand_group_metrics"]
        counts = groups[groups.model.eq(names[0])].set_index("demand_group").series_fold_count
        order = [group for group in ("insufficient", "all_zero", "low_zero", "medium_zero", "high_zero") if group in counts]
        points = np.arange(len(order))
        for index, name in enumerate(names):
            values = groups[groups.model.eq(name)].set_index("demand_group").loc[order, "mae"]
            ax.bar(points + (index-2.5)*.13, values, width=.13, color=COLORS[name], label=LABELS[name])
        ax.set(xticks=points, xticklabels=[f"{group.replace('_', ' ')}\n(n={counts[group]} series-folds)" for group in order],
               ylabel="Pooled MAE (units/day)")
        ax.legend(ncol=3)
        save(fig, output, "intermittency-mae.png", "Historical zero-sales groups at each forecast origin", subtitle)

        fig, ax = plt.subplots(figsize=(10, 4.5), layout="constrained")
        ax.barh(labels, aggregate.bias, color=colors)
        ax.axvline(0, color="#444444", linewidth=1)
        ax.set(xlabel="Signed forecast bias (units/day)")
        ax.invert_yaxis()
        save(fig, output, "bias.png", "Overprediction and underprediction", subtitle)

        fig, ax = plt.subplots(figsize=(10, 4.5), layout="constrained")
        paired = tables["paired_series"]
        selections = [(DIRECT, "moving_average_28"), (RECURSIVE, DIRECT), (RECURSIVE, "moving_average_28")]
        distributions = [paired[(paired.candidate == c) & (paired.reference == r)].mae_delta for c,r in selections]
        ax.boxplot(distributions, tick_labels=[f"{LABELS[c]} − {LABELS[r]}" for c,r in selections], showfliers=True)
        ax.axhline(0, color="#737373", linestyle="--")
        ax.set(ylabel="Paired per-series MAE difference (units/day)")
        save(fig, output, "paired-series.png", "Distribution across every series", subtitle)


def resource_chart(rows, aggregate, output, cohort):
    """Variable source timing telemetry, deliberately outside deterministic outputs."""
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
        for row in rows:
            name = row["model"]
            seconds = row["inference_seconds"]
            if seconds is not None and seconds > 0 and name in (DIRECT, RECURSIVE):
                mae = aggregate.loc[aggregate.model.eq(name), "mae"].iloc[0]
                ax.scatter(seconds, mae, s=70, color=COLORS[name], label=LABELS[name])
        ax.set(xscale="log", xlabel="Recorded inference seconds, three folds (log scale)", ylabel="Pooled MAE (units/day)")
        ax.legend()
        save(fig, output, "inference-cost.png", "Validation error and recorded inference cost",
             f"{cohort} · model v1 · timings from prior execution records")
