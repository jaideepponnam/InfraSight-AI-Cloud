from contextlib import asynccontextmanager
from time import perf_counter
from uuid import UUID, uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from infrasight.api.errors import install_handlers
from infrasight.api.health import router
from infrasight.api.metrics import router as metrics_router
from infrasight.api.router import router as business_router
from infrasight.api.sre_demo import router as sre_demo_router
from infrasight.config import Settings, get_settings
from infrasight.db.session import create_database_engine, create_session_factory
from infrasight.logging import configure_logging
from infrasight.metrics import Metrics


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_file)
    logger = structlog.get_logger(__name__)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = create_database_engine(settings)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        if settings.storage_simulation_enabled:
            from infrasight.storage.service import StorageService

            storage_service = StorageService(engine)
            with storage_service.transaction() as session:
                storage_service.initialize(session)
        logger.info("application_started", environment=settings.app_env)
        try:
            yield
        finally:
            engine.dispose()
            logger.info("application_stopped")

    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["X-API-Key", "Content-Type"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )
    app.state.settings = settings
    app.state.metrics = Metrics()
    app.include_router(router)
    app.include_router(business_router)
    app.include_router(sre_demo_router)
    app.include_router(metrics_router)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = str(uuid4())
        tokens = structlog.contextvars.bind_contextvars(request_id=request_id)
        request.state.request_id = request_id
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            duration = perf_counter() - started
            route = request.scope.get("route")
            path = getattr(route, "path", "unmatched")
            if path != "/metrics":
                app.state.metrics.http(request.method, path, status, duration)
            fields = dict(
                method=request.method,
                path=path,
                status_code=status,
                failure_category="SERVER_ERROR"
                if status >= 500
                else ("CLIENT_ERROR" if status >= 400 else None),
                outcome="FAILED" if status >= 400 else "SUCCEEDED",
                duration_ms=round(duration * 1000, 2),
            )
            # Log only canonical UUID path identities; never arbitrary path values.
            requested_incident = request.path_params.get("incident_id")
            if requested_incident is not None:
                try:
                    fields["incident_id"] = str(UUID(str(requested_incident)))
                except (TypeError, ValueError, AttributeError):
                    pass
            logger.info("http_request", **fields)
            if status >= 400:
                logger.warning("api_failure", **fields)
            structlog.contextvars.reset_contextvars(**tokens)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        # Exception messages can contain credentials; log only the type.
        request_id = getattr(request.state, "request_id", str(uuid4()))
        logger.error("request_failed", request_id=request_id, error_type=type(exc).__name__)
        return JSONResponse(
            status_code=500,
            headers={"X-Request-ID": request_id},
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "The request could not be completed.",
                    "details": [],
                },
                "request_id": request_id,
            },
        )

    original_openapi = app.openapi

    def openapi_with_combined_admin_security():
        schema = original_openapi()
        for path, operations in schema["paths"].items():
            if (
                path in {"/api/v1/etl/run", "/api/v1/demo/etl/run"}
                or path.startswith("/api/v1/sre/")
                or (path.startswith("/api/v1/storage/") and "/demo/" not in path)
            ):
                if "post" in operations:
                    operations["post"]["security"] = [{"ApplicationKey": [], "AdminKey": []}]
        return schema

    app.openapi = openapi_with_combined_admin_security
    install_handlers(app)
    return app
