from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.schemas import GenerateRequest, GenerateResponse, HealthResponse
from inference import (
    InferenceConfigError,
    InferenceQueueFullError,
    InferenceTimeoutError,
    generate_text,
    get_backend_name,
    get_metrics_snapshot,
    get_inference_service,
)

router = APIRouter(tags=["inference"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    service = get_inference_service()
    return HealthResponse(
        status="ok",
        backend=get_backend_name(),
        queue_depth=service.queue_depth(),
        max_queue_size=service.max_queue_size(),
    )


@router.get("/metrics", tags=["observability"])
async def metrics() -> JSONResponse:
    service = get_inference_service()
    payload = get_metrics_snapshot()
    payload["backend"] = get_backend_name()
    payload["queue"] = {"depth": service.queue_depth(), "capacity": service.max_queue_size()}
    return JSONResponse(content=payload)


@router.post("/generate", response_model=GenerateResponse)
async def generate_post(payload: GenerateRequest) -> GenerateResponse:
    try:
        output = await generate_text(
            payload.prompt,
            payload.max_tokens,
            payload.timeout_seconds,
        )
    except InferenceConfigError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except InferenceQueueFullError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except InferenceTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc

    return GenerateResponse(response=output, backend=get_backend_name())
