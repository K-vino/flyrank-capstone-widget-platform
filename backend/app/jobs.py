import smtplib
import time
from email.message import EmailMessage
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select

from .config import settings
from .database import SessionLocal
from .models import DeliveryJob, Lead, User, Widget

MAX_ATTEMPTS = 3


def update_lead_status(db, lead: Lead) -> None:
    db.flush()
    statuses = list(
        db.scalars(select(DeliveryJob.status).where(DeliveryJob.lead_id == lead.id))
    )
    if not statuses:
        lead.delivery_status = "not_configured"
    elif any(status in {"queued", "running"} for status in statuses):
        lead.delivery_status = "queued"
    elif any(status == "failed" for status in statuses):
        lead.delivery_status = "failed"
    elif all(status == "delivered" for status in statuses):
        lead.delivery_status = "delivered"
    else:
        lead.delivery_status = "failed"


def process_delivery_job(job_id: int) -> None:
    db = SessionLocal()
    try:
        job = db.get(DeliveryJob, job_id)
        if job is None or job.status == "delivered":
            return
        lead = db.get(Lead, job.lead_id)
        widget = db.get(Widget, lead.widget_id) if lead else None
        owner = db.get(User, widget.user_id) if widget else None
        if lead is None or widget is None or owner is None:
            job.status = "failed"
            job.last_error = "Lead owner is unavailable"
            if lead is not None:
                update_lead_status(db, lead)
            db.commit()
            return

        if job.channel == "webhook":
            hostname = (urlsplit(widget.webhook_url or "").hostname or "").lower()
            if not widget.webhook_url or hostname not in settings.webhook_allowed_hosts:
                job.status = "failed"
                job.last_error = "Webhook host is not in WEBHOOK_ALLOWED_HOSTS"
                update_lead_status(db, lead)
                db.commit()
                return
        elif job.channel == "email":
            if not settings.smtp_host or not settings.smtp_from:
                job.status = "failed"
                job.last_error = "SMTP is not configured"
                update_lead_status(db, lead)
                db.commit()
                return
        else:
            job.status = "failed"
            job.last_error = "Unknown delivery channel"
            update_lead_status(db, lead)
            db.commit()
            return

        payload = {
            "id": lead.id,
            "name": lead.name,
            "email": lead.email,
            "phone": lead.phone,
            "message": lead.message,
            "country": lead.country,
            "city": lead.city,
            "created_at": lead.created_at.isoformat(),
        }
        for attempt in range(job.attempts, MAX_ATTEMPTS):
            job.attempts = attempt + 1
            lead.delivery_attempts = job.attempts
            job.status = "running"
            update_lead_status(db, lead)
            db.commit()
            try:
                if job.channel == "webhook":
                    response = httpx.post(
                        widget.webhook_url,
                        json=payload,
                        headers={"Idempotency-Key": f"lead-{lead.id}"},
                        timeout=3.0,
                        follow_redirects=False,
                        trust_env=False,
                    )
                    response.raise_for_status()
                else:
                    message = EmailMessage()
                    message["Subject"] = f"New lead for {widget.name}"
                    message["From"] = settings.smtp_from
                    message["To"] = owner.email
                    message.set_content(
                        "\n".join(f"{key}: {value or ''}" for key, value in payload.items())
                    )
                    with smtplib.SMTP(
                        settings.smtp_host, settings.smtp_port, timeout=3.0
                    ) as server:
                        if settings.smtp_starttls:
                            server.starttls()
                        if settings.smtp_username:
                            server.login(settings.smtp_username, settings.smtp_password)
                        server.send_message(message)
                job.status = "delivered"
                job.last_error = None
                update_lead_status(db, lead)
                db.commit()
                return
            except (httpx.HTTPError, smtplib.SMTPException, OSError, ValueError) as error:
                if job.channel == "webhook" and isinstance(error, httpx.HTTPStatusError):
                    job.last_error = f"Webhook returned HTTP {error.response.status_code}"
                else:
                    job.last_error = f"{job.channel.capitalize()} delivery failed"
                job.status = "queued" if job.attempts < MAX_ATTEMPTS else "failed"
                update_lead_status(db, lead)
                db.commit()
                if job.attempts < MAX_ATTEMPTS:
                    time.sleep(2**attempt)
    except Exception:
        db.rollback()
        job = db.get(DeliveryJob, job_id)
        if job is not None:
            job.status = "failed"
            job.last_error = "Delivery processing failed"
            lead = db.get(Lead, job.lead_id)
            if lead is not None:
                update_lead_status(db, lead)
            db.commit()
    finally:
        db.close()
