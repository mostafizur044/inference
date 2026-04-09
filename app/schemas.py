from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1)
    max_tokens: int = Field(100, ge=1, le=4096)
    timeout_seconds: float | None = Field(None, gt=0, le=300)


class GenerateResponse(BaseModel):
    response: str
    backend: str


class HealthResponse(BaseModel):
    status: str
    backend: str
    queue_depth: int
    max_queue_size: int
