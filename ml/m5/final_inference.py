"""Versioned offline observed-sales inference for already-authorized series contexts."""

import argparse
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from importlib.metadata import version
import json
from pathlib import Path
from platform import python_version

import lightgbm as lgb
import numpy as np
import pyarrow as pa

from ml.m5.backtest import DEFAULT_HORIZON, FoldDefinition, SeriesRows
from ml.m5.baselines import moving_average_28
from ml.m5.dataset import DatasetError, file_metadata
from ml.m5.direct import (CATEGORICAL_COLUMNS, FEATURE_NAMES, HISTORY_SCHEMA, CategoryEncoder,
                          build_origin_context, build_prediction_matrix, feature_contract)
from ml.m5.evaluation import validate_predictions
from ml.m5.inspect import MAX_EXACT_INTEGER
from ml.m5.lightgbm_evaluation import predict_model
from ml.m5.pipeline import tree_files
from ml.m5.search import Candidate


MODEL_ID = "lightgbm_direct_final"
MODEL_VERSION = "m5-trial13-development-v1"
FROZEN_CANDIDATE = Candidate(learning_rate=.075, num_leaves=15, max_depth=8, min_data_in_leaf=500,
                             boosting_rounds=120, feature_fraction=1.0, lambda_l1=0.0, lambda_l2=.5)
BASELINE_ID = "moving_average_28"
BASELINE_VERSION = "1"
MODEL_FILE = "model.txt"
DEFAULT_PACKAGE = Path("ml/artifacts/m5-final/development-v1")
LIMITATIONS = ("expected observed sales units; no unconstrained demand or stock availability inference",
               "M5 noncommercial research candidate; no independent final evaluation",
               "no prediction intervals or production inventory recommendations")
INPUT_CONTRACT = {
    "schema_version":1,"series_identity":list(CATEGORICAL_COLUMNS),"optional_static_metadata":["category_id","department_id"],
    "forecast_origin":"ISO calendar date",
    "history_days":"positive integer calendar span ending on forecast_origin",
    "observations":{"date":"unique ISO calendar date within history span","units_sold":"nonnegative integer or null",
                    "sell_price":"optional nonnegative exact decimal string, scale <= 4, or null"},
    "calendar_policy":"gregorian_from_origin","calendar_fields":["weekday ISO","day of month","month","ISO week","weekend"],
    "future_covariates":"deterministic target dates only; future actuals, realized prices, events and SNAP excluded",
    "missing_dates":"unobserved calendar days become unknown; never zero",
}
OUTPUT_CONTRACT = {
    "schema_version":1,"status":["ok","fallback","insufficient_data"],
    "fields":["series_id","forecast_origin","history_days","observed_days","requested_strategy","status","reason","limitations","predictions"],
    "prediction_fields":["series_id","forecast_origin","date","horizon_step","predicted_units","model_id","model_version","strategy"],
    "horizon":DEFAULT_HORIZON,"row_policy":"28 chronological nonnegative finite fractions on success; no rows for insufficient data",
}
BASELINE_CONTRACT = {"model_id":BASELINE_ID,"model_version":BASELINE_VERSION,"strategy":"ma28","horizon":DEFAULT_HORIZON,
                     "formula":"mean of 28 consecutive observed daily sales through origin, repeated for 28 target dates",
                     "missing_policy":"require all trailing 28 values; preserve genuine zero; no imputation"}


def environment() -> dict:
    return {"python":python_version(),**{name:version(name) for name in ("lightgbm","numpy","pandas","pyarrow","scipy","narwhals")}}


def parse_date(value) -> date:
    try:
        result=date.fromisoformat(value)
        if result.isoformat()!=value:
            raise ValueError
        return result
    except (TypeError,ValueError) as exc:
        raise DatasetError("Dates must use ISO YYYY-MM-DD.") from exc


@dataclass(frozen=True)
class Observation:
    date: date
    units_sold: int | None
    sell_price: Decimal | None = None

    def __post_init__(self):
        if type(self.date) is not date:
            raise DatasetError("Observation date must be a calendar date.")
        if self.units_sold is not None and (type(self.units_sold) is not int or not 0<=self.units_sold<=MAX_EXACT_INTEGER):
            raise DatasetError("Observed sales must be nonnegative whole units or null.")
        value=self.sell_price
        if value is not None:
            try:
                valid = (isinstance(value,Decimal) and value.is_finite() and 0<=value<Decimal("100000000000000")
                         and value==value.quantize(Decimal("0.0001")))
            except InvalidOperation:
                valid = False
            if not valid:
                raise DatasetError("Selling price must fit a nonnegative decimal(18,4).")


@dataclass(frozen=True)
class ForecastContext:
    series_id: str
    item_id: str
    store_id: str
    category_id: str | None
    department_id: str | None
    forecast_origin: date
    history_days: int
    observations: tuple[Observation, ...]

    def __post_init__(self):
        if any(not isinstance(value,str) or not value or value.strip()!=value for value in self.identity[:3]):
            raise DatasetError("Series, item and store identifiers must be nonempty canonical strings.")
        if any(value is not None and (not isinstance(value,str) or not value or value.strip()!=value) for value in self.identity[3:]):
            raise DatasetError("Optional category and department identifiers must be canonical strings or null.")
        if not isinstance(self.observations,tuple):
            raise DatasetError("Historical observations must be an immutable tuple.")
        if type(self.forecast_origin) is not date or type(self.history_days) is not int or self.history_days<1:
            raise DatasetError("Forecast origin and history length are invalid.")
        try:
            start=self.first_date
            self.forecast_origin+timedelta(days=DEFAULT_HORIZON)
        except (OverflowError,ValueError) as exc:
            raise DatasetError("History span or forecast dates are invalid.") from exc
        dates=set()
        for observation in self.observations:
            if not isinstance(observation,Observation) or not start<=observation.date<=self.forecast_origin:
                raise DatasetError("Observation lies outside the permitted origin history.")
            if observation.date in dates:
                raise DatasetError("Duplicate historical observation date.")
            dates.add(observation.date)

    @property
    def identity(self) -> tuple[str | None,...]:
        return tuple(getattr(self,name) for name in CATEGORICAL_COLUMNS)

    @property
    def first_date(self) -> date:
        return self.forecast_origin-timedelta(days=self.history_days-1)

    def dense(self):
        lookup={observation.date:observation for observation in self.observations}
        dates=[self.first_date+timedelta(days=i) for i in range(self.history_days)]
        return dates,[lookup[d].units_sold if d in lookup else None for d in dates],[
            lookup[d].sell_price if d in lookup else None for d in dates]


def parse_context(value) -> ForecastContext:
    fields={*CATEGORICAL_COLUMNS[:3],"forecast_origin","history_days","observations"}
    if not isinstance(value,dict) or not fields.issubset(value) or set(value)-fields-{"calendar_policy","category_id","department_id"}:
        raise DatasetError("Unsupported offline forecast context schema.")
    if value.get("calendar_policy","gregorian_from_origin")!="gregorian_from_origin" or not isinstance(value["observations"],list):
        raise DatasetError("Unsupported calendar policy or observations.")
    observations=[]
    for row in value["observations"]:
        if not isinstance(row,dict) or not {"date","units_sold"}.issubset(row) or set(row)-{"date","units_sold","sell_price"}:
            raise DatasetError("Unsupported historical observation schema.")
        raw=row.get("sell_price")
        if raw is not None and not isinstance(raw,str):
            raise DatasetError("Selling price must be an exact decimal string.")
        try:
            price=Decimal(raw) if raw is not None else None
        except InvalidOperation as exc:
            raise DatasetError("Invalid decimal selling price.") from exc
        observations.append(Observation(parse_date(row["date"]),row["units_sold"],price))
    return ForecastContext(**{name:value.get(name) for name in CATEGORICAL_COLUMNS},forecast_origin=parse_date(value["forecast_origin"]),
                           history_days=value["history_days"],observations=tuple(observations))


def origin_matrix(context: ForecastContext, encoder: CategoryEncoder) -> np.ndarray:
    if any(value is None for value in context.identity):
        raise DatasetError("Native inference requires complete static metadata.")
    dates,quantities,prices=context.dense()
    # Price features use the same observed dates as the original Phase 6/7 contract.
    lag=[None,*prices[:-1]]
    previous=[None,*lag[:-1]]
    relative=[float((a-b)/b) if a is not None and b is not None and b>0 else None for a,b in zip(lag,previous,strict=True)]
    history=pa.Table.from_pydict({"date":dates,"units_sold":quantities,
        **{name:[value]*context.history_days for name,value in zip(CATEGORICAL_COLUMNS,context.identity,strict=True)},
        "price_lag_1":lag,"price_lag_1_missing":[price is None for price in lag],"price_relative_change_1d":relative},schema=HISTORY_SCHEMA)
    fold=FoldDefinition("offline_inference",context.first_date,context.history_days,DEFAULT_HORIZON,
                        (SeriesRows(context.series_id,0,context.history_days,context.history_days,context.history_days),))
    return build_prediction_matrix(build_origin_context(history,fold),encoder)


@dataclass(frozen=True)
class LoadedModel:
    model: lgb.Booster
    config: Candidate
    encoder: CategoryEncoder
    identities: dict[str,tuple[str,...]]
    cutoff: date
    manifest_sha256: str


def load_model(path: Path, expected_manifest_sha256: str | None = None) -> LoadedModel:
    """Verify the exact native package before constructing a Booster."""
    try:
        files=tree_files(path)
        digest=file_metadata(path/"manifest.json")["sha256"]
        if (path/"manifest.sha256").read_text().strip()!=digest or (expected_manifest_sha256 is not None and digest!=expected_manifest_sha256):
            raise DatasetError("Model package manifest checksum differs.")
        manifest=json.loads((path/"manifest.json").read_text())
        required={MODEL_FILE,"baseline.json","decision.json","selection_decision.md","model_card.md","holdout_protocol.md","verification_predictions.parquet",
                  "evidence/aggregate_metrics.csv","evidence/fold_metrics.csv","evidence/horizon_metrics.csv","evidence/series_metrics.csv"}
        if not required.issubset(manifest["artifacts"]):
            raise DatasetError("Required final package artifacts are missing.")
        if files-{"execution.json"}!=set(manifest["artifacts"])|{"manifest.json","manifest.sha256"}:
            raise DatasetError("Model package artifact coverage differs.")
        for name,expected in manifest["artifacts"].items():
            actual=file_metadata(path/name)
            if expected["path"]!=name or any(actual[key]!=expected[key] for key in ("sha256","size_bytes")):
                raise DatasetError(f"Model package artifact checksum differs: {name}.")
        model=manifest["model"]
        config=Candidate(**model["configuration"])
        if (manifest["schema_version"]!=1 or manifest["dataset_version"]!="m5-phase-6.6-frozen-development-diverse" or config!=FROZEN_CANDIDATE or model["parameters"]!=config.parameters()
                or model["identifier"]!=MODEL_ID or model["version"]!=MODEL_VERSION or model["file"]!=MODEL_FILE
                or model["strategy"]!="direct" or model["horizon"]!=DEFAULT_HORIZON
                or manifest["feature_schema"]!=feature_contract() or manifest["environment"]!=environment()
                or manifest["input_schema"]!=INPUT_CONTRACT or manifest["output_schema"]!=OUTPUT_CONTRACT
                or manifest["baseline"]!=BASELINE_CONTRACT):
            raise DatasetError("Model package configuration, schema or runtime is incompatible.")
        if json.loads((path/"baseline.json").read_text())!=BASELINE_CONTRACT:
            raise DatasetError("Baseline fallback contract differs.")
        training=manifest["training"]
        cutoff=parse_date(training["cutoff"])
        first=parse_date(training["first_date"])
        if (cutoff!=date(2016,4,24) or first!=date(2011,1,29) or training["history_days"]!=1913
                or training["history_days"]!=(cutoff-first).days+1 or training["latest_training_label_day"]>training["history_days"]
                or training["latest_training_label_day"]!=training["last_example_origin_day"]+DEFAULT_HORIZON):
            raise DatasetError("Model training cutoff is inconsistent.")
        vocabulary=training["category_vocabulary"]
        identities=[tuple(row) for row in training["eligible_identities"]]
        if (len(identities)!=len({row[0] for row in identities}) or not identities
                or any(len(row)!=len(CATEGORICAL_COLUMNS) or any(not isinstance(v,str) or not v for v in row) for row in identities)
                or set(vocabulary)!=set(CATEGORICAL_COLUMNS)):
            raise DatasetError("Model series identity contract is invalid.")
        encoder=CategoryEncoder(tuple(tuple(vocabulary[name]) for name in CATEGORICAL_COLUMNS))
        if encoder!=CategoryEncoder.fit(identities):
            raise DatasetError("Model categorical vocabulary differs from its fitted identities.")
        booster=lgb.Booster(model_file=str(path/MODEL_FILE))
        if booster.feature_name()!=list(FEATURE_NAMES) or booster.current_iteration()!=training["boosting_rounds"]:
            raise DatasetError("Native model feature ordering or boosting rounds differ.")
        return LoadedModel(booster,config,encoder,{row[0]:row for row in identities},cutoff,digest)
    except (OSError,ValueError,TypeError,KeyError,IndexError,lgb.basic.LightGBMError) as exc:
        if isinstance(exc,DatasetError):
            raise
        raise DatasetError("Cannot load verified native model package.") from exc


def forecast(context: ForecastContext, model: LoadedModel | None = None, *, strategy: str = "ma28",
             artifact_reason: str = "artifact_unavailable") -> dict:
    if strategy not in ("ma28","direct"):
        raise DatasetError("Unsupported forecasting strategy.")
    _,quantities,_=context.dense()
    observed=sum(value is not None for value in quantities)
    result={"series_id":context.series_id,"forecast_origin":context.forecast_origin.isoformat(),"history_days":context.history_days,
            "observed_days":observed,"requested_strategy":strategy,"status":"ok","reason":None,"limitations":list(LIMITATIONS),"predictions":[]}
    if len(quantities)<DEFAULT_HORIZON or any(value is None for value in quantities[-DEFAULT_HORIZON:]):
        return result|{"status":"insufficient_data","reason":"requires_28_consecutive_observed_days"}
    reason=None
    values=None
    if strategy=="direct":
        if all(value==0 for value in quantities if value is not None):
            reason="all_observed_sales_zero"
        elif model is None:
            reason=artifact_reason
        elif any(value is None for value in context.identity):
            reason="incomplete_static_metadata"
        elif context.series_id not in model.identities:
            reason="unseen_series_identity"
        elif model.identities[context.series_id]!=context.identity:
            reason="incompatible_series_metadata"
        elif context.forecast_origin<model.cutoff:
            reason="origin_precedes_model_training_cutoff"
        else:
            try:
                values,_=predict_model(model.model,origin_matrix(context,model.encoder),model.config)
            except (DatasetError,ValueError,OverflowError,pa.ArrowException,lgb.basic.LightGBMError):
                reason="native_prediction_failed"
    if values is None:
        values=moving_average_28(quantities)
        model_id,model_version,used=BASELINE_ID,BASELINE_VERSION,"ma28"
    else:
        model_id,model_version,used=MODEL_ID,MODEL_VERSION,"direct"
    values=validate_predictions(values,DEFAULT_HORIZON)
    if reason:
        result.update(status="fallback",reason=reason)
    result["predictions"]=[{"series_id":context.series_id,"forecast_origin":context.forecast_origin.isoformat(),
        "date":(context.forecast_origin+timedelta(days=step)).isoformat(),"horizon_step":step,
        "predicted_units":float(value),"model_id":model_id,"model_version":model_version,"strategy":used}
        for step,value in enumerate(values,1)]
    return result


def forecast_from_package(context: ForecastContext, path: Path = DEFAULT_PACKAGE, *, strategy: str = "ma28",
                          expected_manifest_sha256: str | None = None) -> dict:
    model=None
    reason="artifact_unavailable"
    if strategy=="direct" and path.exists():
        try:
            model=load_model(path,expected_manifest_sha256)
        except DatasetError:
            reason="artifact_incompatible"
    return forecast(context,model,strategy=strategy,artifact_reason=reason)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--package",type=Path,default=DEFAULT_PACKAGE)
    parser.add_argument("--strategy",choices=("ma28","direct"),default="ma28")
    parser.add_argument("--manifest-sha256")
    args=parser.parse_args()
    try:
        context=parse_context(json.loads(args.input.read_text()))
        result=forecast_from_package(context,args.package,strategy=args.strategy,expected_manifest_sha256=args.manifest_sha256)
    except (DatasetError,OSError,ValueError) as exc:
        parser.exit(2,f"Offline inference rejected: {exc}\n")
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
