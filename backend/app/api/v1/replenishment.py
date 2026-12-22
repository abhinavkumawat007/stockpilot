from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.body import bounded_input
from app.api.dependencies import DatabaseSession, private_cache_policy
from app.core.auth import get_es256_user
from app.schemas.exposure import Exposure, SimulationRequest
from app.services.exposure import get_exposure
from app.schemas.catalog import ErrorResponse
from app.schemas.replenishment import PlanningReadiness, PolicyResult, PolicyWrite, ReadinessParams, Recommendation, Schedule
from app.services.planning_policy import approve_policy, read_policy
from app.services.recommendations import get_recommendation
from app.services.replenishment import get_readiness, get_schedule


router = APIRouter(prefix="/replenishment", tags=["replenishment"],
                   dependencies=[Depends(private_cache_policy)],
                   responses={code: {"model": ErrorResponse} for code in (401, 404, 422, 503)})
Owner = Annotated[UUID, Depends(get_es256_user)]


def product_key(request: Request, params: Annotated[ReadinessParams, Query()]) -> UUID:
    if len(request.query_params.getlist("product_id")) != 1:
        raise HTTPException(422, "Invalid request.")
    return params.product_id


ProductKey = Annotated[UUID, Depends(product_key)]


@router.get("/readiness")
def readiness(db: DatabaseSession, subject: Owner, product_id: ProductKey) -> PlanningReadiness:
    return get_readiness(db, subject, product_id)


@router.get("/inbound")
def inbound(db: DatabaseSession, subject: Owner, product_id: ProductKey) -> Schedule:
    return get_schedule(db, subject, product_id)


@router.get("/policies")
def policy(db: DatabaseSession, subject: Owner, product_id: ProductKey) -> PolicyResult:
    return read_policy(db, subject, product_id)


@router.put("/policies", responses={409: {"model": ErrorResponse}})
def approve(db: DatabaseSession, subject: Owner, product_id: ProductKey, data: PolicyWrite) -> PolicyResult:
    return approve_policy(db, subject, product_id, data)


@router.get("/recommendations")
def recommendation(db: DatabaseSession, subject: Owner, product_id: ProductKey) -> Recommendation:
    return get_recommendation(db, subject, product_id)


@router.get("/exposure")
def exposure(db: DatabaseSession, subject: Owner, product_id: ProductKey) -> Exposure:
    return get_exposure(db, subject, product_id)


async def scenario_input(request: Request) -> SimulationRequest:
    return await bounded_input(request, SimulationRequest, 8192)


def simulation_body():
    # Inline the nested scenario so its reference resolves inside the OpenAPI document.
    schema = SimulationRequest.model_json_schema()
    schema["properties"]["scenarios"]["items"] = schema.pop("$defs")["Scenario"]
    return {"requestBody": {"required": True, "content": {"application/json": {"schema": schema}}}}


@router.post("/simulations", openapi_extra=simulation_body(),
             responses={code: {"model": ErrorResponse} for code in (409, 413, 415)})
def simulate(db: DatabaseSession, subject: Owner, product_id: ProductKey,
             data: Annotated[SimulationRequest, Depends(scenario_input)]) -> Exposure:
    """Read-only comparison. Creates no orders, stock movements or policy revisions."""
    return get_exposure(db, subject, product_id, data)
