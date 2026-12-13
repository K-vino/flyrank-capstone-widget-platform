import hashlib
import json
import logging
import re

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.middleware.rate_limiter import rate_limiter
from app.models import IdempotencyKey, Submission, Widget
from app.schemas import PublicSubmissionRequest, PublicSubmissionResponse
from app.services.geo_service import enrich_ip_with_fallback, extract_client_ip
from app.services.job_service import enqueue_submission_jobs

logger = logging.getLogger(__name__)
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _hash_submission_request(payload: PublicSubmissionRequest) -> str:
    canonical = json.dumps(
        {"widget_id": payload.widget_id, "data": payload.data, "page_url": payload.page_url},
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _validate_data_against_widget_schema(widget: Widget, data: dict) -> dict:
    sanitized: dict = {}
    schema_by_name = {f["name"]: f for f in (widget.fields_schema or []) if isinstance(f, dict) and "name" in f}

    for field_name, field_def in schema_by_name.items():
        raw_value = data.get(field_name)
        is_required = bool(field_def.get("required", False))
        field_type = field_def.get("type", "text")

        if raw_value is None or (isinstance(raw_value, str) and raw_value.strip() == ""):
            if is_required:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Missing required field: '{field_name}'",
                )
            continue

        if not isinstance(raw_value, (str, int, float, bool)):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Field '{field_name}' must be a scalar value",
            )

        value_str = str(raw_value).strip()
        if field_type == "email" and not EMAIL_REGEX.match(value_str):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Field '{field_name}' must be a valid email address",
            )
        sanitized[field_name] = value_str

    # Preserve extra non-honeypot fields if sent by custom embeds, bounded safely
    for key, raw_value in data.items():
        if key in {"_hp_website", "honeypot"}:
            continue
        if key not in sanitized and isinstance(raw_value, (str, int, float, bool)):
            val = str(raw_value).strip()
            if val:
                sanitized[key] = val

    if not sanitized:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Submission contains no valid field values",
        )
    return sanitized


def ingest_public_submission(
    db: Session,
    request: Request,
    payload: PublicSubmissionRequest,
    idempotency_key: str | None = None,
) -> tuple[int, PublicSubmissionResponse]:
    client_ip = extract_client_ip(request)

    # 1. Rate limiting (per IP and per widget)
    allowed, retry_after = rate_limiter.check_and_record(client_ip, payload.widget_id)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please slow down and try again.",
            headers={"Retry-After": str(retry_after)},
        )

    # 2. Look up active widget
    widget = (
        db.query(Widget)
        .filter(Widget.public_id == payload.widget_id, Widget.is_active.is_(True))
        .first()
    )
    if widget is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active widget not found",
        )

    # 3. Honeypot spam protection (silently drops spam without revealing detection)
    honeypot_val = payload.honeypot or payload.data.get("_hp_website")
    if honeypot_val is not None and str(honeypot_val).strip() != "":
        widget.spam_blocked_count += 1
        db.add(widget)
        db.commit()
        logger.info("Honeypot triggered for widget=%s ip=%s; submission dropped", widget.public_id, client_ip)
        return (
            status.HTTP_202_ACCEPTED,
            PublicSubmissionResponse(
                status="accepted",
                submission_id=None,
                widget_id=widget.public_id,
                geo_enriched=False,
                geo_provider="none",
                message="Thank you for your submission.",
            ),
        )

    # 4. Idempotency check (if Idempotency-Key header provided)
    clean_idem_key = idempotency_key.strip()[:128] if idempotency_key and idempotency_key.strip() else None
    request_hash = _hash_submission_request(payload)
    if clean_idem_key:
        existing_idem = (
            db.query(IdempotencyKey)
            .filter(IdempotencyKey.widget_id == widget.id, IdempotencyKey.key == clean_idem_key)
            .first()
        )
        if existing_idem is not None:
            if existing_idem.request_hash != request_hash:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency-Key already used with a different payload",
                )
            return existing_idem.status_code, PublicSubmissionResponse(**existing_idem.response_body)

    # 5. Validate submission fields against widget schema
    sanitized_data = _validate_data_against_widget_schema(widget, payload.data)

    # 6. Geo enrichment with fallback chain (Provider A -> Provider B -> store anyway)
    geo = enrich_ip_with_fallback(client_ip)

    # 7. Persist submission & idempotency record atomically
    submission = Submission(
        widget_id=widget.id,
        owner_id=widget.owner_id,
        payload=sanitized_data,
        visitor_ip=client_ip,
        user_agent=(request.headers.get("user-agent") or "")[:512] or None,
        page_url=payload.page_url,
        geo_country=geo.country,
        geo_country_code=geo.country_code,
        geo_region=geo.region,
        geo_city=geo.city,
        geo_provider=geo.provider,
        geo_status=geo.status,
        idempotency_key=clean_idem_key,
    )
    db.add(submission)
    db.flush()

    response_model = PublicSubmissionResponse(
        status="created",
        submission_id=submission.id,
        widget_id=widget.public_id,
        geo_enriched=(geo.status == "enriched"),
        geo_provider=geo.provider,
        message="Submission received successfully.",
    )

    if clean_idem_key:
        idem_record = IdempotencyKey(
            widget_id=widget.id,
            key=clean_idem_key,
            request_hash=request_hash,
            status_code=status.HTTP_201_CREATED,
            response_body=response_model.model_dump(mode="json"),
        )
        db.add(idem_record)

    db.commit()
    db.refresh(submission)

    # 8. Enqueue background side effects safely (failure must never break submission)
    enqueue_submission_jobs(db, widget, submission)

    return status.HTTP_201_CREATED, response_model
