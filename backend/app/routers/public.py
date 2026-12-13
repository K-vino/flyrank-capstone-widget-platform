import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Widget
from app.schemas import PublicSubmissionRequest, PublicSubmissionResponse, PublicWidgetConfigResponse
from app.services.submission_service import ingest_public_submission

router = APIRouter(tags=["public"])

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def _serve_widget_script(request: Request, cache_control: str) -> Response:
    settings = get_settings()
    script_path = STATIC_DIR / f"widget.{settings.WIDGET_BUNDLE_VERSION}.js"
    if not script_path.exists():
        script_path = STATIC_DIR / "widget.v1.js"
    content = script_path.read_text(encoding="utf-8")
    # Inject default API base URL placeholder if needed, while allowing script.src auto-detection
    etag = f'"widget-{settings.WIDGET_BUNDLE_VERSION}-{hashlib.sha256(content.encode()).hexdigest()[:12]}"'
    if request.headers.get("if-none-match") == etag:
        return Response(
            status_code=status.HTTP_304_NOT_MODIFIED,
            headers={"Cache-Control": cache_control, "ETag": etag},
        )
    return Response(
        content=content,
        media_type="application/javascript; charset=utf-8",
        headers={
            "Cache-Control": cache_control,
            "ETag": etag,
            "X-Widget-Bundle-Version": settings.WIDGET_BUNDLE_VERSION,
        },
    )


@router.get("/assets/widget.{version}.js")
def get_versioned_widget_bundle(version: str, request: Request):
    settings = get_settings()
    if version != settings.WIDGET_BUNDLE_VERSION:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget bundle version not found")
    return _serve_widget_script(request, cache_control="public, max-age=31536000, immutable")


@router.get("/widget.js")
def get_legacy_widget_loader(request: Request, id: str | None = None):
    return _serve_widget_script(request, cache_control="public, max-age=300")


@router.get("/api/v1/public/widgets/{public_id}/config", response_model=PublicWidgetConfigResponse)
def get_public_widget_config(
    public_id: str,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    widget = (
        db.query(Widget)
        .filter(Widget.public_id == public_id, Widget.is_active.is_(True))
        .first()
    )
    if widget is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found or inactive")

    etag = f'"wgt-{widget.public_id}-v{widget.config_version}"'
    cache_control = "public, max-age=60, stale-while-revalidate=30"
    if request.headers.get("if-none-match") == etag:
        return Response(
            status_code=status.HTTP_304_NOT_MODIFIED,
            headers={"Cache-Control": cache_control, "ETag": etag},
        )

    response.headers["Cache-Control"] = cache_control
    response.headers["ETag"] = etag

    return PublicWidgetConfigResponse(
        public_id=widget.public_id,
        widget_type=widget.widget_type,
        title=widget.title,
        description=widget.description,
        button_text=widget.button_text,
        fields_schema=widget.fields_schema,
        display_options=widget.display_options,
        config_version=widget.config_version,
    )


@router.post("/api/v1/public/submissions", response_model=PublicSubmissionResponse)
def submit_public_lead(
    payload: PublicSubmissionRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
):
    status_code, result = ingest_public_submission(db, request, payload, idempotency_key=idempotency_key)
    return JSONResponse(status_code=status_code, content=result.model_dump(mode="json"))
