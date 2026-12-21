"""Reproducible visual summaries and separate variable timing chart."""

from pathlib import Path
import tempfile

import numpy as np
import pandas as pd

from ml.m5.eda_charts import STYLE, plt
from ml.m5.lightgbm_evaluation import MODEL as DIRECT
from ml.m5.search import SPACE
from ml.m5.search_trials import MODEL


LABELS={"moving_average_7":"MA(7)","moving_average_28":"MA(28)",DIRECT:"Frozen direct",MODEL:"Search candidate"}
COLORS={"moving_average_7":"#087F60","moving_average_28":"#737373",DIRECT:"#C65024",MODEL:"#295C97"}


def save(fig, folder, name, title, subtitle):
    fig.suptitle(f"{title}\n{subtitle}",fontsize=12,fontweight="medium")
    fig.savefig(folder/name,metadata={"Software":"StockPilot M5 development search"})
    plt.close(fig)


def save_charts(output, ranked, results, comparison, best):
    origins = ", ".join(row["forecast_origin"] for row in results[best][0]["fold_training"])
    subtitle = f"Diverse development-search folds · origins {origins} · 28 days"
    labels=[f"{int(row.trial_order):02d} {'control' if row.control else ''}" for row in ranked.itertuples()]
    colors=["#295C97" if row.trial_id==best else "#C65024" if row.control else "#9CA3AF" for row in ranked.itertuples()]
    with plt.rc_context(STYLE):
        fig,ax=plt.subplots(figsize=(9, max(4,len(ranked)*.34+1.5)),layout="constrained")
        bars=ax.barh(labels,ranked.mae,color=colors)
        ax.bar_label(bars,fmt="%.4f",padding=3,fontsize=8)
        ax.invert_yaxis()
        ax.set(xlabel="Pooled MAE (units/day)",xlim=(0,ranked.mae.max()*1.15),ylabel="Trial order")
        save(fig,output,"trial-rankings.png","Candidate ranking on searched folds",subtitle)

        fig,axes=plt.subplots(1,2,figsize=(10,4.4),layout="constrained")
        for ax,x,axis_label in zip(axes,("total_leaves","native_model_bytes"),("Total leaves across three models","Native model bytes across three folds"),strict=True):
            ax.scatter(ranked[x],ranked.mae,c=colors,s=45)
            ax.set(xlabel=axis_label,ylabel="Pooled MAE (units/day)")
        save(fig,output,"model-complexity.png","Development error and model complexity",subtitle)

        fig,axes=plt.subplots(2,4,figsize=(13,7),layout="constrained")
        for ax,parameter in zip(axes.ravel(),SPACE,strict=True):
            ax.scatter(ranked[parameter],ranked.mae,c=colors,s=30,alpha=.9)
            ax.set(xlabel=parameter,ylabel="MAE (units/day)")
        save(fig,output,"hyperparameters.png","Observed candidate relationships (joint search)",subtitle)

        fig,ax=plt.subplots(figsize=(10,4.6),layout="constrained")
        for row,color,label in zip(ranked.itertuples(),colors,labels,strict=True):
            fold=results[row.trial_id][1]["fold_metrics"]
            highlighted=row.control or row.trial_id==best
            ax.plot(fold.fold_id,fold.mae,color=color,marker="o" if highlighted else ".",alpha=1 if highlighted else .45,
                    linewidth=2 if highlighted else .85,label=f"Trial {label}" if highlighted else None)
        ax.set(ylabel="MAE (units/day)",ylim=(0,None))
        ax.legend()
        save(fig,output,"fold-performance.png","All completed candidates across folds",subtitle)

        fig,axes=plt.subplots(1,2,figsize=(11,4.6),layout="constrained")
        for ax,cohort in zip(axes,("diverse","lightweight"),strict=True):
            group=comparison["aggregate_metrics"].query("cohort == @cohort").set_index("model").loc[list(LABELS)]
            bars=ax.barh([LABELS[m] for m in LABELS],group.mae,color=[COLORS[m] for m in LABELS])
            ax.bar_label(bars,fmt="%.4f",padding=3,fontsize=8)
            ax.set(xlabel="Pooled MAE (units/day)",title=cohort+" · "+("searched folds" if cohort=="diverse" else "diagnostic only"),
                   xlim=(0,group.mae.max()*1.2))
            ax.invert_yaxis()
        save(fig,output,"benchmark-comparison.png","Frozen benchmarks and selected development candidate","28-day forecasts · same three origins per cohort")

        fig,axes=plt.subplots(1,2,figsize=(13,4.6),layout="constrained")
        for ax,cohort in zip(axes,("diverse","lightweight"),strict=True):
            for name,label in LABELS.items():
                group=comparison["horizon_metrics"].query("cohort == @cohort and model == @name").sort_values("horizon_step")
                ax.plot(group.horizon_step,group.mae,color=COLORS[name],label=label,marker=".",linewidth=1.5)
            ax.set(title=cohort+" · "+("searched folds" if cohort=="diverse" else "diagnostic only"),xlabel="Horizon day",
                   ylabel="MAE (units/day)",xticks=[1,7,14,21,28],ylim=(0,None))
            ax.legend(fontsize=8)
        save(fig,output,"horizon-comparison.png","Forecast errors by horizon","Development research · fixed 28-day forecasts")


def save_resource_chart(output,ranked,results):
    target=output/"runtime"
    target.mkdir(exist_ok=True)
    time=[results[trial][3]["training_seconds"] for trial in ranked.trial_id]
    colors=["#295C97" if row.mae_rank==1 else "#C65024" if row.control else "#9CA3AF" for row in ranked.itertuples()]
    with plt.rc_context(STYLE),tempfile.TemporaryDirectory(prefix="runtime-",dir=target) as temp:
        fig,ax=plt.subplots(figsize=(8,4.5),layout="constrained")
        ax.scatter(time,ranked.mae,c=colors,s=45)
        ax.set(xlabel="Training time across three folds (seconds)",ylabel="Pooled MAE (units/day)")
        save(fig,Path(temp),"mae-vs-training-time.png","Development MAE and recorded fitting cost","Diverse searched folds · variable local timing")
        (Path(temp)/"mae-vs-training-time.png").replace(target/"mae-vs-training-time.png")


def write_report(output,table,ranked,comparison,selection):
    from ml.m5.comparison_report import markdown_table, number
    rows=[]
    for row in table.itertuples():
        rows.append([row.trial_order,row.trial_id,f"control / {row.status}" if row.control else row.status,
                     *[getattr(row,p) for p in SPACE],number(row.mae),number(row.rmse),number(row.wape,True),number(row.bias)])
    report=["# Direct LightGBM development hyperparameter search",
            "This deterministic ranking uses pooled diverse-cohort MAE across the original three folds. "
            "The lightweight experiment is a separate post-selection diagnostic. The final evaluation holdout remains sealed.",
            "## Trials",
            markdown_table(["Order","ID","Status",*SPACE,"MAE","RMSE","WAPE","Bias"],rows),
            "## Locked development candidate",
            f"Trial {selection['trial_id']}, pooled diverse MAE {selection['pooled_diverse_mae']:.6f}.",
            "## Benchmarks and diagnostic metrics",
            markdown_table(["Cohort","Method","MAE","RMSE","WAPE","Bias"],
                [[row.cohort,LABELS[row.model],number(row.mae),number(row.rmse),number(row.wape,True),number(row.bias)]
                 for row in comparison["aggregate_metrics"].itertuples()]),
            "## Interpretation",
            "The searched-fold winner is subject to selection bias. Joint parameter changes confound individual hyperparameter effects. "
            "Three origins and bounded diagnostic cohorts limit generalization. Lightweight is a post-selection robustness check, "
            "with possible item/store overlap and previously consulted development results. Final model selection remains deferred.",
            "Complete fold, series and horizon tables, trial manifests, native models, predictions and separate time/memory telemetry accompany this report."]
    (output/"report.md").write_text("\n\n".join(report)+"\n",encoding="utf-8")
