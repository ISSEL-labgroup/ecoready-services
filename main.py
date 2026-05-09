"""Main FastAPI application entry point.

This module initializes the FastAPI application and registers all routers,
middleware, and exception handlers for the ECO-Ready multi-tenant data platform.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from config import settings
from core.exceptions import AppException, app_exception_handler
from core.middleware import RequestLoggingMiddleware
from routers import (
    auth,
    collections,
    delete_data,
    get_data,
    get_data_stats,
    get_live_data,
    live_aggregations,
    organization,
    project,
    project_keys,
    send_data,
    users,
)
from routers.health import router as health_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Manage application startup and shutdown events."""
    del application
    logger.info("Starting ECO-Ready API")
    if settings.environment != "development":
        if settings.jwt_secret_key == "supersecretkey":
            raise RuntimeError(
                "JWT_SECRET_KEY must be changed from default in production"
            )
        if settings.api_key_secret == "default-api-key-secret":
            raise RuntimeError(
                "API_KEY_SECRET must be changed from default in production"
            )
    yield
    from utilities.cassandra_connector import shutdown_cassandra

    shutdown_cassandra()
    logger.info("ECO-Ready API shutdown complete")


# Rate limiter
limiter = Limiter(
    key_func=get_remote_address, default_limits=[settings.rate_limit_default]
)

app = FastAPI(
    title=settings.app_name,
    version="1.0.1",  # Change version here
    description=(
        "The ECO-Ready API provides endpoints for managing "
        "the ECO-Ready multi-tenant data platform."
    ),
    lifespan=lifespan,
)

# Exception handlers
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]
app.add_exception_handler(AppException, app_exception_handler)  # type: ignore[arg-type]

# Middleware stack (order matters: last added = first executed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SlowAPIMiddleware)

# Routers
app.include_router(health_router)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(organization.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(project.router, prefix="/api/v1")
app.include_router(project_keys.router, prefix="/api/v1")
app.include_router(collections.router, prefix="/api/v1")
app.include_router(send_data.router, prefix="/api/v1")
app.include_router(get_data.router, prefix="/api/v1")
app.include_router(delete_data.router, prefix="/api/v1")
app.include_router(get_data_stats.router, prefix="/api/v1")
app.include_router(get_live_data.router, prefix="/api/v1")
app.include_router(live_aggregations.router, prefix="/api/v1")
