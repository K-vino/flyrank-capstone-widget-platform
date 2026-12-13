from datetime import timedelta
from email.message import EmailMessage
import logging
import smtplib
import uuid

from fastapi import HTTPException, status
import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import BackgroundJob, Submission, User, Widget, utcnow
from app.services.geo_service import runtime_provider_state

logger = logging.getLogger(__name__)


def enqueue_submission_jobs(db: Session, widget: Widget, submission: Submission) -> list[BackgroundJob]:
    """Create idempotent background jobs for side effects. Never raises to caller."""
    settings = get_settings()
    created_jobs: list[BackgroundJob] = []

    try:
        recipient = widget.notification_email or submission.payload.get("email")
        if recipient:
            email_job_key = f"email:{submission.id}"
            existing = db.query(BackgroundJob).filter(BackgroundJob.job_key == email_job_key).first()
            if existing is None:
                email_job = BackgroundJob(
                    tenant_id=widget.owner_id,
                    widget_id=widget.id,
                    submission_id=submission.id,
                    job_type="send_confirmation_email",
                    job_key=email_job_key,
                    payload={
                        "recipient": str(recipient),
                        "widget_name": widget.name,
                        "widget_public_id": widget.public_id,
                        "submission_id": str(submission.id),
                        "lead_data": submission.payload,
                    },
                    status="pending",
                    attempts=0,
                    max_attempts=settings.JOB_MAX_ATTEMPTS,
                    next_run_at=utcnow(),
                )
                db.add(email_job)
                created_jobs.append(email_job)

        if widget.webhook_url:
            webhook_job_key = f"webhook:{submission.id}"
            existing_wh = db.query(BackgroundJob).filter(BackgroundJob.job_key == webhook_job_key).first()
            if existing_wh is None:
                webhook_job = BackgroundJob(
                    tenant_id=widget.owner_id,
                    widget_id=widget.id,
                    submission_id=submission.id,
                    job_type="deliver_webhook",
                    job_key=webhook_job_key,
                    payload={
                        "webhook_url": widget.webhook_url,
                        "event": "lead.created",
                        "widget_public_id": widget.public_id,
                        "submission_id": str(submission.id),
                        "data": submission.payload,
                        "geo": {
                            "country": submission.geo_country,
                            "city": submission.geo_city,
                            "provider": submission.geo_provider,
                        },
                    },
                    status="pending",
                    attempts=0,
                    max_attempts=settings.JOB_MAX_ATTEMPTS,
                    next_run_at=utcnow(),
                )
                db.add(webhook_job)
                created_jobs.append(webhook_job)

        if created_jobs:
            db.commit()
    except Exception as exc:
        logger.error("Non-fatal error enqueuing side-effect jobs for submission %s: %s", submission.id, exc)
        db.rollback()

    return created_jobs


def _send_email_side_effect(payload: dict) -> None:
    settings = get_settings()
    mode = runtime_provider_state.email_mode

    if mode == "fail":
        raise RuntimeError("Simulated email transport failure (EMAIL_MODE=fail)")

    recipient = payload["recipient"]
    subject = f"[FlyRank] New lead captured via {payload['widget_name']}"
    body = (
        f"Widget: {payload['widget_name']} ({payload['widget_public_id']})\n"
        f"Submission ID: {payload['submission_id']}\n"
        f"Lead Data: {payload['lead_data']}\n"
    )

    if mode == "console":
        logger.info("EMAIL_SIDE_EFFECT [console] to=%s subject=%r", recipient, subject)
        return

    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=3) as smtp:
        smtp.send_message(msg)
    logger.info("EMAIL_SIDE_EFFECT [smtp] delivered to=%s", recipient)


def _deliver_webhook_side_effect(payload: dict) -> None:
    settings = get_settings()
    webhook_url = payload["webhook_url"]
    with httpx.Client(timeout=settings.WEBHOOK_TIMEOUT_SECONDS) as client:
        response = client.post(
            webhook_url,
            json={
                "event": payload["event"],
                "widget_id": payload["widget_public_id"],
                "submission_id": payload["submission_id"],
                "data": payload["data"],
                "geo": payload["geo"],
            },
            headers={"X-FlyRank-Event": "lead.created", "X-Idempotency-Key": payload["submission_id"]},
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Webhook returned HTTP {response.status_code}")
    logger.info("WEBHOOK_SIDE_EFFECT delivered to=%s", webhook_url)


def execute_job(db: Session, job: BackgroundJob) -> BackgroundJob:
    """Execute one background job with retry & failure-alert handling."""
    if job.status == "succeeded":
        return job

    job.status = "processing"
    db.add(job)
    db.commit()

    try:
        if job.job_type == "send_confirmation_email":
            _send_email_side_effect(job.payload)
        elif job.job_type == "deliver_webhook":
            _deliver_webhook_side_effect(job.payload)
        else:
            raise ValueError(f"Unknown job_type: {job.job_type}")

        job.status = "succeeded"
        job.last_error = None
        db.add(job)
        db.commit()
        db.refresh(job)
        return job
    except Exception as exc:
        job.attempts += 1
        job.last_error = str(exc)[:500]
        if job.attempts >= job.max_attempts:
            job.status = "failed_permanent"
            logger.error(
                "FAILURE_ALERT: Background job %s (%s) failed permanently after %d attempts: %s",
                job.id,
                job.job_type,
                job.attempts,
                job.last_error,
            )
        else:
            backoff_seconds = 2 ** job.attempts
            job.status = "retrying"
            job.next_run_at = utcnow() + timedelta(seconds=backoff_seconds)
            logger.warning(
                "Background job %s (%s) attempt %d/%d failed (%s); retrying in %ds",
                job.id,
                job.job_type,
                job.attempts,
                job.max_attempts,
                job.last_error,
                backoff_seconds,
            )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job


def process_due_jobs(db: Session, limit: int = 10) -> int:
    """Claim and run due pending/retrying jobs. Uses SKIP LOCKED on PostgreSQL."""
    now = utcnow()
    query = (
        db.query(BackgroundJob)
        .filter(
            BackgroundJob.status.in_(["pending", "retrying"]),
            BackgroundJob.next_run_at <= now,
        )
        .order_by(BackgroundJob.next_run_at.asc())
        .limit(limit)
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        query = query.with_for_update(skip_locked=True)

    jobs = query.all()
    for job in jobs:
        execute_job(db, job)
    return len(jobs)


def list_jobs_for_tenant(db: Session, owner: User, limit: int = 50) -> list[BackgroundJob]:
    return (
        db.query(BackgroundJob)
        .filter(BackgroundJob.tenant_id == owner.id)
        .order_by(BackgroundJob.created_at.desc())
        .limit(limit)
        .all()
    )


def retry_job_for_tenant(db: Session, owner: User, job_id: uuid.UUID) -> BackgroundJob:
    job = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.id == job_id, BackgroundJob.tenant_id == owner.id)
        .first()
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.status == "succeeded":
        return job

    job.status = "pending"
    job.attempts = 0
    job.next_run_at = utcnow()
    job.last_error = None
    db.add(job)
    db.commit()
    return execute_job(db, job)
