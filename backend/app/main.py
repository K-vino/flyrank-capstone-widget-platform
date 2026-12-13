import html
import uuid
from datetime import datetime, time, timezone

import jwt
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .enrichment import enrich_ip
from .jobs import process_delivery_job
from .models import DeliveryJob, Lead, User, Widget
from .schemas import (
    AnalyticsResponse,
    Credentials,
    LeadCreate,
    LeadItem,
    LeadResponse,
    TokenResponse,
    WidgetCreate,
    WidgetResponse,
    WidgetUpdate,
)
from .security import create_access_token, hash_password, verify_password

limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

app = FastAPI(title="FlyRank Widget Platform", version="1.0.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)


def current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        subject = payload.get("sub")
        if not isinstance(subject, str) or not subject.isdigit():
            raise unauthorized
    except InvalidTokenError as error:
        raise unauthorized from error
    user = db.get(User, int(subject))
    if user is None:
        raise unauthorized
    return user


def owned_widget(widget_id: str, user: User, db: Session) -> Widget:
    widget = db.scalar(
        select(Widget).where(Widget.id == widget_id, Widget.user_id == user.id)
    )
    if widget is None:
        raise HTTPException(status_code=404, detail="Widget not found")
    return widget


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/register", response_model=TokenResponse, status_code=201)
def register(payload: Credentials, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists") from error
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user.id))


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=create_access_token(user.id))


@app.get("/api/widgets", response_model=list[WidgetResponse])
def list_widgets(
    user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return list(
        db.scalars(
            select(Widget).where(Widget.user_id == user.id).order_by(Widget.created_at.desc())
        )
    )


@app.post("/api/widgets", response_model=WidgetResponse, status_code=201)
def create_widget(
    payload: WidgetCreate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    widget = Widget(id=uuid.uuid4().hex, user_id=user.id, **payload.model_dump())
    db.add(widget)
    db.commit()
    db.refresh(widget)
    return widget


@app.patch("/api/widgets/{widget_id}", response_model=WidgetResponse)
def update_widget(
    widget_id: str,
    payload: WidgetUpdate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    widget = owned_widget(widget_id, user, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "webhook_url" and value is not None:
            validated = WidgetCreate(name=widget.name, webhook_url=value)
            value = validated.webhook_url
        if isinstance(value, str) and field != "webhook_url":
            value = value.strip()
        setattr(widget, field, value)
    db.commit()
    db.refresh(widget)
    return widget


@app.delete("/api/widgets/{widget_id}", status_code=204)
def delete_widget(
    widget_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    widget = owned_widget(widget_id, user, db)
    db.delete(widget)
    db.commit()
    return Response(status_code=204)


@app.get("/api/widgets/{widget_id}/snippet")
def get_embed_snippet(
    widget_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    widget = owned_widget(widget_id, user, db)
    origin = settings.public_base_url
    return {
        "snippet": f'<script async src="{origin}/api/embed/{widget.id}.js"></script>',
        "preview_url": f"{origin}/embed/{widget.id}",
    }


@app.get("/api/widgets/{widget_id}/leads", response_model=list[LeadItem])
def list_leads(
    widget_id: str,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    owned_widget(widget_id, user, db)
    leads = db.scalars(
        select(Lead).where(Lead.widget_id == widget_id).order_by(Lead.created_at.desc())
    )
    return [
        LeadItem(
            id=lead.id,
            name=lead.name,
            email=lead.email,
            phone=lead.phone,
            message=lead.message,
            country=lead.country,
            city=lead.city,
            created_at=lead.created_at,
            delivery_status=lead.delivery_status,
        )
        for lead in leads
    ]


@app.get("/api/analytics", response_model=AnalyticsResponse)
def analytics(user: User = Depends(current_user), db: Session = Depends(get_db)):
    widget_ids = select(Widget.id).where(Widget.user_id == user.id)
    today = datetime.now(timezone.utc).date()
    total = db.scalar(select(func.count(Lead.id)).where(Lead.widget_id.in_(widget_ids))) or 0
    today_count = (
        db.scalar(
            select(func.count(Lead.id)).where(
                Lead.widget_id.in_(widget_ids),
                Lead.created_at >= datetime.combine(today, time.min, timezone.utc),
            )
        )
        or 0
    )
    widget_count = db.scalar(select(func.count(Widget.id)).where(Widget.user_id == user.id)) or 0
    return AnalyticsResponse(total_leads=total, leads_today=today_count, widgets=widget_count)


@app.get("/api/embed/{widget_id}.js", response_class=PlainTextResponse)
def embed_script(widget_id: str, request: Request, db: Session = Depends(get_db)):
    widget = db.get(Widget, widget_id)
    if widget is None:
        raise HTTPException(status_code=404, detail="Widget not found")
    frame_url = settings.public_base_url + f"/embed/{widget.id}"
    script = (
        "(function(){"
        "var s=document.currentScript;"
        "var f=document.createElement('iframe');"
        f"f.src={frame_url!r};"
        f"f.title={widget.name!r};"
        "f.loading='lazy';"
        "f.style.cssText='width:100%;max-width:420px;height:520px;border:0;border-radius:16px';"
        "s.parentNode.insertBefore(f,s.nextSibling);"
        "})();"
    )
    return Response(
        content=script,
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


@app.get("/embed/{widget_id}", response_class=HTMLResponse)
def embed_form(widget_id: str, db: Session = Depends(get_db)):
    widget = db.get(Widget, widget_id)
    if widget is None:
        raise HTTPException(status_code=404, detail="Widget not found")
    headline = html.escape(widget.headline)
    description = html.escape(widget.description)
    button_text = html.escape(widget.button_text)
    safe_name = html.escape(widget.name)
    return HTMLResponse(
        f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{safe_name}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;padding:24px;font:15px/1.5 system-ui,sans-serif;color:#17233c;background:#f4f7fb}}
form{{max-width:420px;margin:auto;padding:28px;background:white;border:1px solid #e1e8f0;border-radius:16px;box-shadow:0 12px 32px #263b5912}}
h1{{font-size:23px;margin:0 0 6px}}p{{color:#63718a;margin:0 0 18px}}label{{display:block;font-weight:600;margin:12px 0 5px}}
input,textarea{{width:100%;padding:11px;border:1px solid #d6dfeb;border-radius:8px;font:inherit}}textarea{{min-height:84px;resize:vertical}}
button{{width:100%;margin-top:16px;padding:12px;border:0;border-radius:8px;background:#425ce8;color:#fff;font:600 15px system-ui;cursor:pointer}}
.trap{{position:absolute;left:-10000px}}#result{{min-height:24px;margin-top:12px;color:#245a47}}
</style>
<form id="lead-form">
<h1>{headline}</h1><p>{description}</p>
<label>Name<input name="name" autocomplete="name" maxlength="120" required></label>
<label>Email<input name="email" type="email" autocomplete="email" maxlength="254" required></label>
<label>Phone<input name="phone" type="tel" autocomplete="tel" maxlength="40"></label>
<label>Message<textarea name="message" maxlength="4000"></textarea></label>
<label class="trap" aria-hidden="true">Company website<input name="website" tabindex="-1" autocomplete="off"></label>
<button>{button_text}</button><div id="result" role="status" aria-live="polite"></div></form>
<script>
const form=document.getElementById('lead-form');
form.addEventListener('submit',async(event)=>{{
 event.preventDefault();const button=form.querySelector('button');const result=document.getElementById('result');
 button.disabled=true;result.textContent='Sending…';
 const values=Object.fromEntries(new FormData(form).entries());
 try{{
  const key=globalThis.crypto?.randomUUID?.()||Date.now().toString(36)+'-'+Math.random().toString(36).slice(2);
  const response=await fetch('/api/public/widgets/{widget.id}/leads',{{method:'POST',headers:{{'Content-Type':'application/json','Idempotency-Key':key}},body:JSON.stringify(values)}});
  if(!response.ok)throw new Error('Please try again in a moment.');
  result.textContent='Thank you — your message has been received.';form.reset();
 }}catch(error){{result.textContent=error.message||'Unable to send your message.';}}
 finally{{button.disabled=false;}}
}});
</script></html>""",
        headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors *"},
    )


@app.post(
    "/api/public/widgets/{widget_id}/leads",
    response_model=LeadResponse,
    status_code=201,
)
@limiter.limit("10/minute")
def submit_lead(
    widget_id: str,
    payload: LeadCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
):
    widget = db.get(Widget, widget_id)
    if widget is None:
        raise HTTPException(status_code=404, detail="Widget not found")
    if idempotency_key is not None:
        idempotency_key = idempotency_key.strip()
        if not idempotency_key or len(idempotency_key) > 128:
            raise HTTPException(status_code=400, detail="Invalid Idempotency-Key")
        existing = db.scalar(
            select(Lead).where(
                Lead.widget_id == widget.id,
                Lead.idempotency_key == idempotency_key,
            )
        )
        if existing:
            return LeadResponse(id=existing.id, status="received")
    if payload.website:
        return LeadResponse(id=0, status="discarded")

    country, city = enrich_ip(request.client.host if request.client else None)
    lead = Lead(
        widget_id=widget.id,
        idempotency_key=idempotency_key,
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        message=payload.message,
        country=country,
        city=city,
        delivery_status="queued" if widget.webhook_url else "not_configured",
    )
    db.add(lead)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if idempotency_key:
            existing = db.scalar(
                select(Lead).where(
                    Lead.widget_id == widget.id,
                    Lead.idempotency_key == idempotency_key,
                )
            )
            if existing:
                return LeadResponse(id=existing.id, status="received")
        raise HTTPException(status_code=409, detail="Unable to save lead")
    db.refresh(lead)

    channels = []
    if widget.webhook_url:
        channels.append("webhook")
    if settings.smtp_host and settings.smtp_from:
        channels.append("email")
    for channel in channels:
        job = DeliveryJob(lead_id=lead.id, channel=channel)
        db.add(job)
        db.commit()
        db.refresh(job)
        background_tasks.add_task(process_delivery_job, job.id)
    return LeadResponse(id=lead.id, status="received")
