"""Verify all frozen Phase 7 experiments and publish one final development fit."""

import argparse
import hashlib
import json
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.m5.backtest import DEFAULT_HORIZON, FoldDefinition, SeriesRows, schema_entries
from ml.m5.baseline_evaluation import verify_bundle_files
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.direct import (CATEGORICAL_COLUMNS, build_origin_context, build_prediction_matrix, build_training_examples,
                          feature_contract, read_origin_context)
from ml.m5.evaluation import PREDICTION_SCHEMA
from ml.m5.final_audit import run_audit
from ml.m5.final_inference import (DEFAULT_PACKAGE, MODEL_FILE, MODEL_ID, MODEL_VERSION, BASELINE_CONTRACT,
                                   INPUT_CONTRACT, OUTPUT_CONTRACT, FROZEN_CANDIDATE, LIMITATIONS,
                                   environment, ForecastContext, Observation, forecast, load_model, origin_matrix)
from ml.m5.lightgbm_evaluation import fit_model, predict_model, prediction_records
from ml.m5.pipeline import tree_files
from ml.m5.preprocess import publish_result
from ml.m5.search_trials import rss_mib, write_json


def final_fold(source) -> FoldDefinition:
    """Use the existing verified development coverage, without constructing evaluation labels."""
    last=source.folds[-1]
    days=last.origin_day+last.horizon
    rows=tuple(SeriesRows(row.series_id,row.train_start,row.validation_stop,row.validation_stop,row.validation_stop)
               for row in last.series_rows)
    return FoldDefinition("final_development_origin",last.first_date,days,DEFAULT_HORIZON,rows)


def development_contexts(source, fold):
    # Read normalized development only; selling prices remain historical observation covariates.
    table=pq.read_table(source.root/"prepared/development/sales.parquet",
                        columns=[*CATEGORICAL_COLUMNS,"date","units_sold","sell_price"],
                        filters=[("date","<=",fold.origin)]).sort_by([("series_id","ascending"),("date","ascending")])
    if table.num_rows!=fold.train_count:
        raise DatasetError("Prepared development coverage differs from final origin.")
    for index,row in enumerate(fold.series_rows):
        group=table.slice(index*fold.origin_day,fold.origin_day)
        identity={name:group[name][0].as_py() for name in CATEGORICAL_COLUMNS}
        if identity["series_id"]!=row.series_id or any(group[name].to_pylist()!=[value]*fold.origin_day for name,value in identity.items()):
            raise DatasetError("Prepared development identity differs.")
        yield ForecastContext(**identity,forecast_origin=fold.origin,history_days=fold.origin_day,
                              observations=tuple(Observation(day,units,price) for day,units,price in zip(
                                  group["date"].to_pylist(),group["units_sold"].to_pylist(),group["sell_price"].to_pylist(),strict=True)))


def write_documents(staged,decision,tables,training):
    from ml.m5.comparison_report import markdown_table
    aggregate=tables["aggregate_rankings"]
    rows=[[r.cohort,r.model,f"{r.mae:.4f}",f"{r.rmse:.4f}",f"{r.wape:.2%}",f"{r.bias:+.4f}"]
          for r in aggregate.itertuples()]
    summary=markdown_table(["Cohort","Model","MAE","RMSE","WAPE","Bias"],rows)
    fold_table=tables["fold_metrics"].query("model in ['moving_average_28', 'lightgbm_direct_28', 'lightgbm_direct_search']")
    fold_summary=markdown_table(["Cohort","Fold","Model","MAE","RMSE","WAPE","Bias"],
        [[row.cohort,row.fold_id,row.model,f"{row.mae:.4f}",f"{row.rmse:.4f}",f"{row.wape:.2%}",f"{row.bias:+.4f}"]
         for row in fold_table.itertuples()])
    (staged/"selection_decision.md").write_text(
        "# Provisional model selection\n\n"
        f"Provisional champion: {decision['champion']}. ML challenger: {decision['ml_candidate']}, trial {FROZEN_CANDIDATE.trial_id}.\n\n"
        "The diverse searched-fold result favors the optimized direct model by a modest margin. "
        "The lightweight diagnostic favors MA(28), and the candidate has greater absolute bias than the moving average in both cohorts. "
        "A simple trailing-window model requires no fitted artifact or category mapping. MA(7) remains an intermittent-sales benchmark. "
        "These observations support a conservative provisional champion/challenger decision.\n\n"
        "The policy considers pooled error, fold and series consistency, signed bias, computational cost, and robustness across both cohorts. "
        "There is no outcome-tuned per-series model switching. All fitting and selection use development observations only.\n\n"
        "## Development evidence\n\n"+summary+"\n\n"
        "The reported metrics belong to the earlier fold-specific models. The final development refit has no independent performance score. "
        "The selection decision and inference contract must remain fixed before any future authorized single-use holdout evaluation.\n",encoding="utf-8")
    (staged/"model_card.md").write_text(
        "# StockPilot M5 observed-sales research model card\n\n"
        f"Version: {MODEL_VERSION}. Native global direct LightGBM regression, trial {FROZEN_CANDIDATE.trial_id}, 28-day horizon.\n\n"
        "## Intended use and provenance\n\n"
        "Private offline, noncommercial forecasting research using the official M5 Forecasting Accuracy competition dataset. "
        "The frozen diverse development cohort contains 100 product/store series. "
        "M5 competition rules and accepted research-use restrictions apply. Permission is required for broader distribution or commercial use.\n\n"
        "## Training and evaluation\n\n"
        f"Development context {training['first_date']} through {training['cutoff']} ({training['history_days']} days). "
        f"All {training['training_examples']:,} eligible supervised examples use the original eight-day origin stride and complete 28-day target blocks. "
        f"Latest supervised target d_{training['latest_training_label_day']}. "
        "The original three expanding temporal development folds supply the comparison evidence. "
        "The final refit has no scored evaluation window. The evaluation holdout is sealed.\n\n"
        +summary+"\n\n### Fold evidence\n\n"+fold_summary+"\n\n"
        "## Inputs and features\n\n"
        "The ordered 29 features use training-only categorical mappings, origin-inclusive lags and rolling/intermittency summaries, "
        "strictly historical price features and deterministic future dates/horizon. Future realized prices, events and sales cannot enter inference. "
        "Missing quantities and prices remain unknown. Model output clips finite negative values to zero and preserves fractional expectations.\n\n"
        "## Limitations and fallback\n\n"
        "The development-search result carries selection bias, three shared origins and limited nonrepresentative cohorts. "
        "The data record fulfilled sales; zero sales do not establish stockouts, and no unconstrained demand or inventory costs can be inferred. "
        "The model has no calibrated prediction interval. Unknown series, incompatible artifacts or unsafe native predictions fall back to MA(28) "
        "only with a complete trailing 28-day observed window. Insufficient or missing trailing history yields no forecast. "
        "Native predictions before the model's training cutoff are prohibited.\n\n"
        "## Future integration and retraining\n\n"
        "Before deployment, establish data rights, authorized workspace/product/store mappings, chronological real-business evaluation, "
        "coverage and bias monitoring, and versioned reliable inference. Changes in unit definitions, series identities, missing-data coverage, "
        "feature contracts or distribution drift require renewed validation and possibly retraining. "
        "M5 identifiers are research identities and cannot be treated as StockPilot inventory IDs. "
        "A future independent evaluation protocol must be frozen before opening the holdout. No production model is validated here.\n",encoding="utf-8")
    (staged/"holdout_protocol.md").write_text(
        "# Future single-use holdout evaluation protocol\n\n"
        "This document records the protocol only. Phase 7.6 has no holdout access or scoring.\n\n"
        "1. Before separately authorized evaluation, pin the manifest SHA-256 and the locked selection decision, "
        "feature schema, final configuration, cohort identities, unscored forecast file and metric definitions. "
        "Keep MA(28) as the declared simple reference and the frozen ML challenger as the declared fitted candidate.\n"
        "2. Predeclare the evaluation window d_1914–d_1941, identical series/date/origin/horizon keys, and reporting of pooled MAE, "
        "RMSE, WAPE, signed bias, coverage and per-series/horizon results. Preserve undefined WAPE when actual totals equal zero.\n"
        "3. Materialize both fixed-origin forecast arrays using development history only and fingerprint them before opening the evaluation labels. "
        "Verify official source provenance, exact holdout coverage and original chronological alignment. Decode the holdout once for scoring.\n"
        "4. Record the opening time, source and forecast checksums, model version and complete results. No new configuration selection, "
        "tuning, early stopping, calibration or repeated holdout optimization is permitted. Treat any subsequent model change as a new "
        "experiment requiring independent evaluation data.\n"
        "5. Disclose the prior searched-fold selection bias and cohort restrictions. A holdout score cannot establish customer-inventory "
        "performance or authorize use beyond the dataset terms. Future operational validation and data rights are separate prerequisites.\n",encoding="utf-8")


def build_package(output:Path=DEFAULT_PACKAGE):
    clock=time.perf_counter()
    output=output.resolve()
    repo=Path(__file__).resolve().parents[2]
    protected=[repo/"data/raw",repo/"data/processed",repo/"data/reports",
               *(repo/"ml/artifacts"/name for name in ("m5-baselines","m5-lightgbm","m5-lightgbm-recursive","m5-model-comparison","m5-hyperparameter-search"))]
    if any(output.is_relative_to(path) or path.is_relative_to(output) for path in protected):
        raise DatasetError("Final model package must be separate from frozen artifacts and data.")
    if output.exists():
        load_model(output)
    source,tables,decision,provenance,resources=run_audit()
    audit_seconds=time.perf_counter()-clock
    if source.spec.name!="diverse" or decision["ml_candidate"]!="lightgbm_direct_search":
        raise DatasetError("Final modeling scope differs from the frozen selection.")
    fold=final_fold(source)
    if fold.origin_day!=1913 or fold.origin!=source.folds[-1].validation_end:
        raise DatasetError("Final development cutoff must be d_1913.")
    config=FROZEN_CANDIDATE
    start=time.perf_counter()
    history=read_origin_context(source.path,fold)
    context=build_origin_context(history,fold)
    examples=build_training_examples(context,config)
    matrix=build_prediction_matrix(context,examples.encoder)
    latest=int(examples.origin_days.max())+DEFAULT_HORIZON
    if latest>fold.origin_day:
        raise DatasetError("Final supervised labels exceed development cutoff.")
    build_seconds=time.perf_counter()-start
    start=time.perf_counter()
    model=fit_model(examples,config)
    training_seconds=time.perf_counter()-start
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".m5-final-",dir=output.parent) as temp:
        staged=Path(temp)/"package"
        staged.mkdir()
        model.save_model(str(staged/MODEL_FILE))
        start=time.perf_counter()
        values,clipped=predict_model(model,matrix,config)
        native_inference_seconds=time.perf_counter()-start
        restored=lgb.Booster(model_file=str(staged/MODEL_FILE))
        again,reloaded_clipped=predict_model(restored,matrix,config)
        if not np.array_equal(values,again) or clipped!=reloaded_clipped:
            raise DatasetError("Final model reload differs.")
        leaves=[tree["num_leaves"] for tree in model.dump_model()["tree_info"]]
        identities=[context.series[index].identity for index in sorted(set(examples.series_indices.tolist()))]
        training={"first_date":fold.first_date.isoformat(),"cutoff":fold.origin.isoformat(),"history_days":fold.origin_day,
                  "development_rows":history.num_rows,"training_examples":len(examples.labels),"training_origin_blocks":examples.block_count,
                  "first_example_origin_day":int(examples.origin_days.min()),"last_example_origin_day":int(examples.origin_days.max()),
                  "latest_training_label_day":latest,"training_matrix_bytes":examples.matrix.nbytes,
                  "category_vocabulary":examples.encoder.manifest_entry(),"eligible_identities":[list(row) for row in identities],
                  "skipped_missing_label_windows":examples.skipped_label_windows,"boosting_rounds":model.current_iteration(),
                  "trees":model.num_trees(),"total_leaves":sum(leaves),"clipped_negative_predictions":clipped,
                  "native_model_bytes":(staged/MODEL_FILE).stat().st_size}
        # These are origin-only unscored forecasts. No external future target is decoded.
        predictions=prediction_records(values,fold,source.spec.name,model=MODEL_ID,model_version=MODEL_VERSION)
        pq.write_table(predictions,staged/"verification_predictions.parquet",compression="zstd")
        evidence=staged/"evidence"
        evidence.mkdir()
        for name,table in tables.items():
            table.to_csv(evidence/f"{name}.csv",index=False,float_format="%.17g",lineterminator="\n")
        write_json(staged/"decision.json",decision)
        write_json(staged/"baseline.json",BASELINE_CONTRACT)
        write_documents(staged,decision,tables,training)
        verify_bundle_files(source.root,source.spec,source.manifest)
        artifacts={name:{"path":name,**file_metadata(staged/name)} for name in sorted(tree_files(staged))}
        manifest={"schema_version":1,"dataset_version":"m5-phase-6.6-frozen-development-diverse",
                  "scope":"noncommercial offline observed-sales research; development refit only",
                  "model":{"identifier":MODEL_ID,"version":MODEL_VERSION,"strategy":"direct","file":MODEL_FILE,
                           "configuration":asdict(config),"parameters":config.parameters(),"horizon":DEFAULT_HORIZON},
                  "baseline":BASELINE_CONTRACT,"selection":decision,"feature_schema":feature_contract(),
                  "input_schema":INPUT_CONTRACT,"output_schema":OUTPUT_CONTRACT,"environment":environment(),
                  "training":training,"dataset_fingerprints":source.manifest["artifacts"],"upstream":provenance,
                  "training_policy":{"origin_stride":8,"first_candidate_origin_day":28,"target_window_days":28,
                                     "validation_early_stopping":False,"missing":"native NaN; no imputation",
                                     "output":"finite negatives clipped to zero; fractional expected units preserved"},
                  "verification":{"scope":"unscored origin-only predictions; no evaluation targets accessed",
                                  "prediction_schema":schema_entries(PREDICTION_SCHEMA),"rows":predictions.num_rows,
                                  "native_reload_equal":True,"prediction_bytes_sha256":hashlib.sha256(values.tobytes()).hexdigest()},
                  "limitations":list(LIMITATIONS),"artifacts":artifacts}
        write_json(staged/"manifest.json",manifest)
        digest=file_metadata(staged/"manifest.json")["sha256"]
        (staged/"manifest.sha256").write_text(digest+"\n")
        # Release large supervised arrays before measuring package loading and interface inference.
        del history,examples,model,restored,context
        start=time.perf_counter()
        loaded=load_model(staged,digest)
        model_load_seconds=time.perf_counter()-start
        start=time.perf_counter()
        verified_rows=0
        offline_inference_seconds=0.0
        interface_fallbacks=[]
        for index,item in enumerate(development_contexts(source,fold)):
            expected=values[index*DEFAULT_HORIZON:(index+1)*DEFAULT_HORIZON]
            input_matrix=origin_matrix(item,loaded.encoder)
            if not np.array_equal(input_matrix,matrix[index*DEFAULT_HORIZON:(index+1)*DEFAULT_HORIZON],equal_nan=True):
                raise DatasetError("Offline interface feature matrix differs from final-origin matrix.")
            inference_start=time.perf_counter()
            result=forecast(item,loaded,strategy="direct")
            offline_inference_seconds+=time.perf_counter()-inference_start
            if result["status"]=="ok":
                if not np.array_equal([row["predicted_units"] for row in result["predictions"]],expected):
                    raise DatasetError("Offline interface native predictions differ.")
                verified_rows+=len(result["predictions"])
            elif result["status"]=="fallback":
                interface_fallbacks.append({"series_id":item.series_id,"reason":result["reason"]})
            else:
                raise DatasetError("Complete final development history unexpectedly unavailable.")
        interface_seconds=time.perf_counter()-start
        if output.exists():
            if tree_files(output)-{"execution.json"}!=tree_files(staged):
                raise DatasetError("Existing final package differs.")
        publish_result(staged,output,manifest)
    execution={"audit_seconds":audit_seconds,"training_example_build_seconds":build_seconds,"training_seconds":training_seconds,
               "native_inference_seconds":native_inference_seconds,"verified_package_load_seconds":model_load_seconds,
               "offline_interface_verification_seconds":interface_seconds,"offline_inference_seconds":offline_inference_seconds,
               "offline_native_rows_verified":verified_rows,
               "offline_fallbacks":interface_fallbacks,"peak_process_rss_mib":rss_mib(),"elapsed_seconds":time.perf_counter()-clock,
               "deterministic_package_bytes":sum(row["size_bytes"] for row in artifacts.values())+(output/"manifest.json").stat().st_size+(output/"manifest.sha256").stat().st_size,
               "reference_resources":resources}
    write_json(output/"execution.json",execution)
    print(f"Final development package: {output}; manifest SHA-256: {digest}",flush=True)
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,default=DEFAULT_PACKAGE)
    parser.add_argument("--audit-only",action="store_true")
    args=parser.parse_args()
    try:
        if args.audit_only:
            _,tables,decision,_,_=run_audit()
            print(f"Verified seven models across both frozen cohorts; provisional champion {decision['champion']}; ML challenger {decision['ml_candidate']}.")
        else:
            build_package(args.output_dir)
    except (DatasetError,OSError,pa.ArrowException,lgb.basic.LightGBMError) as exc:
        parser.exit(2,f"Final model rejected: {exc}\n")


if __name__=="__main__":
    main()
