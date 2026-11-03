"""Authenticated storage views, admin actions and strictly local public demonstration."""

from typing import Annotated
from collections import deque
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.engine import make_url

from infrasight.api.auth import require_admin
from infrasight.sre.lifecycle import SREError
from infrasight.storage.queries import StorageQueries
from infrasight.storage.schemas import RemediationRequest, ScenarioRequest
from infrasight.storage.service import StorageService

router = APIRouter(prefix="/storage", tags=["Simulated storage protection"])


def enabled(request: Request):
    if not request.app.state.settings.storage_simulation_enabled:
        raise SREError("STORAGE_SIMULATION_DISABLED", 503)


def local_scope(request: Request):
    settings = request.app.state.settings
    host = make_url(settings.database_url.get_secret_value()).host
    peer = request.client.host if request.client else None
    local_peer = peer in {"127.0.0.1", "::1"} or (
        settings.app_env == "test" and peer == "testclient"
    )
    origin = request.headers.get("Origin")
    try:
        parsed_origin = urlsplit(origin) if origin else None
    except ValueError:
        return False
    local_origin = parsed_origin is None or (
        parsed_origin.scheme == "http"
        and parsed_origin.hostname in {"localhost", "127.0.0.1", "::1"}
        and not parsed_origin.username
        and not parsed_origin.password
        and not parsed_origin.path
        and not parsed_origin.query
        and not parsed_origin.fragment
    )
    return (
        local_origin
        and settings.storage_simulation_enabled
        and settings.app_env in {"development", "test"}
        and host in {"127.0.0.1", "localhost", "::1"}
        and local_peer
    )


def local_controls(request: Request):
    return local_scope(request) and request.app.state.settings.storage_public_demo_enabled


def require_local_demo(request: Request):
    if not local_controls(request):
        raise SREError("STORAGE_PUBLIC_DEMO_DISABLED", 403)



# INFRASIGHT_PUBLIC_CLOUD_DEMO_V1
# Public actions are limited to deterministic simulated storage operations.
_public_lock = Lock()
_public_minute = deque()
_public_day = deque()


def require_public_cloud_demo(request: Request):
    settings = request.app.state.settings

    if (
        settings.app_env != "production"
        or not settings.storage_simulation_enabled
        or not settings.storage_public_demo_enabled
    ):
        raise SREError("STORAGE_PUBLIC_DEMO_DISABLED", 403)

    origin = request.headers.get("origin")
    if not origin or origin not in settings.cors_allowed_origins:
        raise SREError("STORAGE_PUBLIC_ORIGIN_DENIED", 403)

    now = monotonic()

    with _public_lock:
        while _public_minute and now - _public_minute[0] >= 60:
            _public_minute.popleft()
        while _public_day and now - _public_day[0] >= 86400:
            _public_day.popleft()

        if len(_public_minute) >= 12 or len(_public_day) >= 120:
            raise SREError("STORAGE_PUBLIC_RATE_LIMIT", 429)

        _public_minute.append(now)
        _public_day.append(now)


def no_query(request: Request):
    if request.query_params:
        raise SREError("STORAGE_PARAMETERS_NOT_ALLOWED", 422)


def reads(request: Request):
    return StorageQueries(request.app.state.engine)


def mutations(request: Request):
    return StorageService(request.app.state.engine, request.app.state.metrics)


Reads = Annotated[StorageQueries, Depends(reads)]
Writes = Annotated[StorageService, Depends(mutations)]
feature = [Depends(enabled)]
admin = [Depends(require_admin), Depends(enabled), Depends(no_query)]
demo = [Depends(enabled), Depends(require_local_demo), Depends(no_query)]
public_demo = [Depends(enabled), Depends(require_public_cloud_demo), Depends(no_query)]


def envelope(request, data):
    return {"data": data, "meta": {"request_id": request.state.request_id, "simulated": True}}


@router.get("/demo/context", dependencies=feature)
def verification_context(request: Request):
    # Settings-only identity gate: no SQL, readiness probe or resource mutation.
    database = make_url(request.app.state.settings.database_url.get_secret_value())
    if not local_scope(request) or database.database != "infrasight_storage_demo":
        raise SREError("STORAGE_LOCAL_VERIFICATION_DISABLED", 403)
    return envelope(
        request,
        {
            "local_verification_allowed": True,
            "simulated": True,
            "application": "infrasight-storage-demo-v1",
        },
    )


@router.get("/overview", dependencies=feature)
def overview(request: Request, service: Reads, limit: int = Query(default=20, ge=1, le=50)):
    return envelope(
        request, {**service.summary(limit), "local_controls_enabled": local_controls(request) or (request.app.state.settings.app_env == "production" and request.app.state.settings.storage_public_demo_enabled)}
    )


@router.get("/incidents/{incident_id}", dependencies=feature)
def incident(incident_id: UUID, request: Request, service: Reads):
    return envelope(request, service.incident(incident_id))


@router.get("/jobs/{job_id}/executions", dependencies=feature)
def job_executions(
    job_id: UUID,
    request: Request,
    service: Reads,
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=500),
):
    return envelope(request, service.job_executions(job_id, limit, offset))


@router.get("/runbooks/{runbook_id}", dependencies=feature)
def runbook(runbook_id: str, request: Request, service: Reads):
    return envelope(request, service.runbook(runbook_id))


@router.post("/scenarios", dependencies=admin)
@router.post("/demo/scenarios", dependencies=demo)
@router.post("/public/scenarios", dependencies=public_demo)
def scenario(body: ScenarioRequest, request: Request, service: Writes):
    return envelope(request, service.inject(body, UUID(request.state.request_id)))


@router.post("/incidents/{incident_id}/remediate", dependencies=admin)
@router.post("/demo/incidents/{incident_id}/remediate", dependencies=demo)
@router.post("/public/incidents/{incident_id}/remediate", dependencies=public_demo)
def remediate(incident_id: UUID, body: RemediationRequest, request: Request, service: Writes):
    return envelope(request, service.remediate(incident_id, body, UUID(request.state.request_id)))
