import hmac

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.exc import SQLAlchemyError

from infrasight.storage.queries import StorageQueries

router = APIRouter()


@router.get("/metrics", include_in_schema=False)
def metrics(request: Request):
    settings = request.app.state.settings
    if not settings.metrics_enabled:
        raise HTTPException(404, "NOT_FOUND")
    expected = settings.metrics_token
    if (
        expected is None
        or len(expected.get_secret_value()) < 24
        or any(
            key
            and hmac.compare_digest(
                expected.get_secret_value().encode(), key.get_secret_value().encode()
            )
            for key in (settings.api_read_key, settings.api_admin_key)
        )
    ):
        raise HTTPException(503, "METRICS_AUTH_NOT_CONFIGURED")
    # Separate scrape credential. Application read/admin keys grant no metrics access.
    supplied = request.headers.get("Authorization", "")
    if not hmac.compare_digest(
        supplied.encode(), ("Bearer " + expected.get_secret_value()).encode()
    ):
        raise HTTPException(401, "INVALID_METRICS_TOKEN")
    active, available = None, None
    if settings.storage_simulation_enabled:
        try:
            active = StorageQueries(request.app.state.engine).active_counts()
            available = True
        except SQLAlchemyError:
            # Missing/unavailable evidence is unknown, never a false zero.
            available = False
    return Response(
        request.app.state.metrics.render(active, available),
        media_type="text/plain; version=0.0.4",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
