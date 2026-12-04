"""FastAPI application factory and runtime initialization."""

import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.v1.routes import router as v1_router
from .config import Settings, settings
from .database import Base, create_engine_and_session_factory
from .database import models as _models  # noqa: F401
from .errors import register_error_handlers
from .services.realtime import MonitoringConnectionManager
from .services.simulation_manager import SimulationManager


def create_app(
    configured_settings: Settings | None = None,
    database_url: str | None = None,
) -> FastAPI:
    """Build an application instance, optionally isolated for tests."""
    app_settings = configured_settings or settings
    engine, session_factory = create_engine_and_session_factory(
        database_url or app_settings.resolved_database_url
    )
    logging.basicConfig(
        level=getattr(logging, app_settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logger = logging.getLogger("skyward")
    connection_manager = MonitoringConnectionManager()
    simulation_manager = SimulationManager(
        session_factory=session_factory,
        connection_manager=connection_manager,
        seed=app_settings.simulation_seed,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        Base.metadata.create_all(bind=engine)
        logger.info("SKYWARD database initialized")
        try:
            yield
        finally:
            await simulation_manager.shutdown()
            engine.dispose()

    app = FastAPI(title=app_settings.app_name, lifespan=lifespan)
    app.state.settings = app_settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.logger = logger
    app.state.connection_manager = connection_manager
    app.state.simulation_manager = simulation_manager
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v1_router, prefix=app_settings.api_v1_prefix)
    register_error_handlers(app)
    frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if frontend_dist.is_dir():
        app.mount(
            "/",
            StaticFiles(directory=frontend_dist, html=True),
            name="frontend",
        )
    return app


app = create_app()
