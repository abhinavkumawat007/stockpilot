"""Render private, deterministic baseline evaluation figures."""

from pathlib import Path

import pandas as pd

from ml.m5.baselines import BASELINES
from ml.m5.eda_charts import STYLE, dates_axis, plt


LINES = {
    "naive": ("#737373", "--"),
    "seasonal_naive_7": ("#C65024", "-"),
    "moving_average_7": ("#087F60", "-."),
    "moving_average_28": ("#295C97", ":"),
}


def save_charts(scored: pd.DataFrame, horizon: pd.DataFrame, examples: list[dict],
                histories: dict[tuple[str, str], pd.DataFrame], output: Path, cohort: str,
                model_lines: dict[str, tuple[str, str, str]] | None = None,
                experiment_label: str = "Experimental baseline forecasts") -> None:
    """Compare the same preselected histories and all methods across each fold."""
    lines = model_lines if model_lines is not None else {
        model.name: (model.label, *LINES[model.name]) for model in BASELINES
    }
    with plt.rc_context(STYLE):
        for example in examples:
            series = example["series_id"]
            selected = scored[scored["series_id"].eq(series)]
            folds = sorted(selected["fold_id"].unique())
            fig, axes = plt.subplots(len(folds), 1, figsize=(11.5, 3.1 * len(folds) + 1.0),
                                     squeeze=False, layout="constrained")
            for index, fold in enumerate(folds):
                ax = axes[index, 0]
                group = selected[selected["fold_id"].eq(fold)]
                actual = group[group["model"].eq(next(iter(lines)))]
                history = histories[(fold, series)]
                ax.plot(history["date"], history["units_sold"], color="#9CA3AF", linewidth=1.1, label="Observed history")
                ax.plot(actual["date"], actual["units_sold"], color="#202020", linewidth=1.55, marker=".",
                        markersize=4, label="Validation actuals", zorder=4)
                for name, (label, color, style) in lines.items():
                    values = group[group["model"].eq(name)]
                    ax.plot(values["date"], values["prediction"], color=color, linestyle=style, linewidth=1.6, label=label)
                origin = pd.Timestamp(actual["forecast_origin"].iloc[0])
                ax.axvline(origin, color="#525252", linewidth=.85, linestyle="--")
                ax.axvspan(origin, actual["date"].iloc[-1], color="#E8E5E1", alpha=.28, zorder=0)
                ax.set_title(f"{fold.replace('_', ' ').title()} · origin {origin.date().isoformat()}", loc="left")
                ax.set_ylabel("Units sold/day")
                ax.set_ylim(bottom=0)
                dates_axis(ax)
                if index == 0:
                    ax.legend(loc="upper center", bbox_to_anchor=(.5, 1.0), ncol=3, fontsize=8)
                    ax.margins(y=.35)
            fig.suptitle(f"{experiment_label} · {cohort}\n{series} · {example['label']} in fold 1 history "
                         f"({100 * example['zero_ratio']:.1f}% recorded zeros)", fontsize=13, fontweight="medium")
            fig.savefig(output / f"{example['kind']}.png", metadata={"Software": "StockPilot M5 baseline evaluation"})
            plt.close(fig)

        fig, ax = plt.subplots(figsize=(10.8, 4.6), layout="constrained")
        for name, (label, color, style) in lines.items():
            values = horizon[horizon["model"].eq(name)].sort_values("horizon_step")
            ax.plot(values["horizon_step"], values["mae"], color=color, linestyle=style, linewidth=1.7,
                    marker="o", markersize=3, label=label)
        ax.set(xlabel="Forecast horizon step (days after origin)", ylabel="Pooled MAE (units sold/day)",
               xticks=[1, 7, 14, 21, 28], ylim=(0, None), title="Errors pooled across all series and three fixed origins")
        ax.legend(ncol=2)
        fig.suptitle(f"{experiment_label} · {cohort}", fontsize=13, fontweight="medium")
        fig.savefig(output / "horizon-mae.png", metadata={"Software": "StockPilot M5 baseline evaluation"})
        plt.close(fig)
