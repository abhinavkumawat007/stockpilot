from fastapi import HTTPException, Request
from pydantic import BaseModel, ValidationError


async def bounded_input[T: BaseModel](request: Request, model: type[T], limit: int) -> T:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "Send JSON.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, "Request is too large.")
        body.extend(chunk)
    try:
        return model.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid request.") from None
