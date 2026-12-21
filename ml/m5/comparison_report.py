"""Compact reproducible Markdown summary of all measured comparison results."""

import pandas as pd

from ml.m5.comparison import DIRECT
from ml.m5.comparison_charts import LABELS


def markdown_table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |",
                      *["| " + " | ".join(map(str, row)) + " |" for row in rows]])


def number(value, percent=False):
    if pd.isna(value):
        return "Undefined"
    return f"{value:.2%}" if percent else f"{value:.4f}"


def metrics(row):
    return [number(row.mae), number(row.rmse), number(row.wape, True), number(row.bias)]


def write_report(tables, control, output, cohort, origins, count):
    sections = [f"# {cohort.capitalize()} M5 development model comparison",
                f"Six model versions (v1), {count:,} identical scoring targets per method, 28-day horizon. "
                f"Forecast origins {', '.join(origins)}. MAE and RMSE are in units/day, WAPE is a ratio of sums, "
                "and signed bias is prediction minus observed unit sales.",
                "## Overall rankings",
                markdown_table(["Method","MAE rank","RMSE rank","WAPE rank","MAE","RMSE","WAPE","Bias"],
                               [[LABELS[row.model],row.mae_rank,row.rmse_rank,row.wape_rank,*metrics(row)]
                                for row in tables["aggregate_rankings"].itertuples()]),
                "## Fold rankings",
                markdown_table(["Fold","MAE rank","Method","MAE","RMSE","WAPE","Bias"],
                               [[row.fold_id,row.mae_rank,LABELS[row.model],*metrics(row)] for row in tables["fold_rankings"].itertuples()]),
                "## Horizon groups",
                markdown_table(["Days","Method","MAE","RMSE","WAPE","Bias"],
                               [[row.horizon_group,LABELS[row.model],*metrics(row)] for row in tables["horizon_group_metrics"].itertuples()]),
                "## Series wins",
                "Tied minimum errors count for every winning model. Undefined WAPE receives no rank.",
                markdown_table(["Method","Series","MAE wins","RMSE wins","WAPE wins"],
                               [[LABELS[row.model],row.series_count,row.mae_wins,row.rmse_wins,row.wape_wins]
                                for row in tables["series_win_counts"].itertuples()]),
                "## Origin-history intermittency",
                "Groups use at least 28 observed history days, with all-zero, low-zero (<25%), medium-zero (25–<75%) "
                "and high-zero (75–<100%) categories. Insufficient history is separate. "
                "Counts are series-folds, since one series may change groups across origins.",
                markdown_table(["Group","Method","Series","Series-folds","MAE","RMSE","WAPE","Bias"],
                               [[row.demand_group,LABELS[row.model],row.series_count,row.series_fold_count,*metrics(row)]
                                for row in tables["demand_group_metrics"].itertuples()]),
                "## Paired error differences",
                "Candidate minus reference MAE. Negative values favor the candidate. "
                "The interval is a descriptive item-cluster bootstrap percentile range conditional on the three origins. "
                "Shared calendar and store shocks limit uncertainty interpretation.",
                markdown_table(["Candidate","Reference","MAE difference","Relative change","Wins","Losses","Ties","95% interval"],
                               [[LABELS[row.candidate],LABELS[row.reference],number(row.mae_delta),number(row.relative_mae_change,True),
                                 row.series_wins,row.series_losses,row.series_ties,
                                 f"[{number(row.cluster_bootstrap_p025)}, {number(row.cluster_bootstrap_p975)}]"]
                                for row in tables["paired_aggregate"].itertuples()]),
                "## Strategy and resource boundaries",
                "The frozen direct and recursive models differ in feature sets, eligible origin counts, target formulation and feedback. "
                "Both use the same fixed regression hyperparameters. The direct model has a horizon field and the recursive model has six additional extrema fields. "
                "The direct strategy evaluates 28 target offsets together and the recursive strategy repeatedly updates its history with expected sales.",
                "Recorded source training, inference, memory and model size measurements are in execution.json. "
                "Inference timing scopes differ, and four-baseline telemetry is combined. See inference-cost.png for the fitted-model comparison."]
    if control is not None:
        frame = pd.read_csv(output/"matched-lightgbm/aggregate_metrics.csv")
        sections.extend(["## Supplemental matched-origin diagnostic",
                         "The recursive model uses the frozen direct model's eligible origin set and shared covariates. "
                         "The direct model uses all 28 labels at every origin while the matched model uses one. "
                         "The results remain a comparison of distinct objectives.",
                         markdown_table(["Method","MAE","RMSE","WAPE","Bias"],
                                        [["Frozen direct" if row.model == DIRECT else "Matched recursive",*metrics(row)]
                                         for row in frame.itertuples()])])
    sections.extend(["## Detailed artifacts",
                     "The CSV files contain complete per-fold, per-series, series-fold, horizon, store, category, department, "
                     "intermittency and all 15 paired comparisons. history_diagnostics.csv gives the origin-time statistics. "
                     "The manifest records versions, hashes, grouping and analysis contracts. Results are private development research. "
                     "The final evaluation holdout remains sealed."])
    (output/"report.md").write_text("\n\n".join(sections)+"\n",encoding="utf-8")
