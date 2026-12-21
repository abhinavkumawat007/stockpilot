"""Deterministic direct versus recursive forecast comparisons."""

from ml.m5.eda_charts import STYLE, plt
from ml.m5.forecast_charts import save_charts


def save_comparison_charts(combined, tables, examples, histories, output, cohort, direct, recursive):
    lines = {
        "moving_average_28": ("Moving average (28)", "#737373", ":"),
        direct: ("LightGBM direct", "#C65024", "-"),
        recursive: ("LightGBM recursive", "#295C97", "--"),
    }
    save_charts(combined.to_pandas(), tables["horizon_metrics"], examples, histories, output, cohort,
                model_lines=lines, experiment_label="Direct and recursive observed-sales forecasts (28 days)")
    origins = sorted(set(combined["forecast_origin"].to_pylist()))
    subtitle = f"{cohort} · three origins: {', '.join(map(str, origins))} · 28-day horizon"
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(10, 4.7), layout="constrained")
        aggregate = tables["aggregate_metrics"].set_index("model")
        for ax, metric in zip(axes, ("mae", "rmse"), strict=True):
            models = [direct, recursive]
            bars = ax.bar(["Direct", "Recursive"], aggregate.loc[models, metric], color=[lines[m][1] for m in models])
            ax.bar_label(bars, fmt="%.3f", padding=4)
            ax.set(ylabel=f"Pooled {metric.upper()} (units/day)", ylim=(0, ax.get_ylim()[1] * 1.15))
        fig.suptitle(f"LightGBM strategy comparison\n{subtitle}", fontsize=12)
        fig.savefig(output / "strategy-errors.png", metadata={"Software": "StockPilot M5 recursive evaluation"})
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(10.8, 4.6), layout="constrained")
        for model, (label, color, style) in lines.items():
            frame = tables["horizon_metrics"].query("model == @model").sort_values("horizon_step")
            ax.plot(frame.horizon_step, frame.rmse, color=color, linestyle=style, marker="o", markersize=3, label=label)
        ax.set(xlabel="Forecast horizon step (days)", ylabel="Pooled RMSE (units/day)", xticks=[1, 7, 14, 21, 28], ylim=(0, None))
        ax.legend()
        fig.suptitle(f"Error by forecast horizon\n{subtitle}", fontsize=12)
        fig.savefig(output / "horizon-rmse.png", metadata={"Software": "StockPilot M5 recursive evaluation"})
        plt.close(fig)

        series = tables["series_metrics"].pivot(index="series_id", columns="model", values="mae").sort_index()
        delta = series[recursive] - series[direct]
        fig, ax = plt.subplots(figsize=(11, max(4, len(delta) * .17 + 2)), layout="constrained")
        ax.barh(range(len(delta)), delta, color=["#C65024" if value > 0 else "#295C97" for value in delta])
        ax.axvline(0, color="#444444", linewidth=1)
        ax.set_yticks(range(len(delta)), delta.index, fontsize=6 if len(delta) > 30 else 8)
        ax.invert_yaxis()
        ax.set_xlabel("Recursive minus direct MAE (units/day)")
        fig.suptitle(f"Per-series errors across all folds\n{subtitle}", fontsize=12)
        fig.savefig(output / "series-mae-difference.png", metadata={"Software": "StockPilot M5 recursive evaluation"})
        plt.close(fig)
