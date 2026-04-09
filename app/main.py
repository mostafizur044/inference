from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routers.generate import router as generate_router
from inference import get_inference_service


@asynccontextmanager
async def lifespan(_: FastAPI):
    service = get_inference_service()
    await service.start()
    try:
        yield
    finally:
        await service.stop()


def create_app() -> FastAPI:
    application = FastAPI(title="LLM System", version="0.1.0", lifespan=lifespan)
    application.include_router(generate_router)
    return application


app = create_app()
