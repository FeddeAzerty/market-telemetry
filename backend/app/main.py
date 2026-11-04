from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.routers import companies, health, market
from app.services.scheduler import start_scheduler, stop_scheduler

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    running = start_scheduler(settings) if settings.enable_scheduler else None
    try:
        yield
    finally:
        if running:
            stop_scheduler(*running)


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title="Market Telemetry API",
        version="0.1.0",
        description="S&P 500 market data cached from free providers. Not financial advice.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    for router in (health.router, market.router, companies.router):
        app.include_router(router, prefix=API_PREFIX)
    return app


app = create_app()
