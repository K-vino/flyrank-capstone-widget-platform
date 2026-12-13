import secrets
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import User, Widget
from app.schemas import (
    WidgetCreateRequest,
    WidgetResponse,
    WidgetSnippetResponse,
    WidgetUpdateRequest,
    default_fields_for_type,
)


def generate_public_widget_id() -> str:
    return f"wgt_{secrets.token_urlsafe(6).replace('-', '').replace('_', '')[:8].lower()}"


def build_embed_snippet(public_id: str) -> str:
    settings = get_settings()
    base = settings.PUBLIC_BASE_URL.rstrip("/")
    version = settings.WIDGET_BUNDLE_VERSION
    return f'<script src="{base}/assets/widget.{version}.js?id={public_id}" defer></script>'


def serialize_widget(widget: Widget) -> WidgetResponse:
    return WidgetResponse(
        id=widget.id,
        public_id=widget.public_id,
        owner_id=widget.owner_id,
        name=widget.name,
        widget_type=widget.widget_type,
        title=widget.title,
        description=widget.description,
        button_text=widget.button_text,
        fields_schema=widget.fields_schema,
        display_options=widget.display_options,
        allowed_origins=widget.allowed_origins,
        webhook_url=widget.webhook_url,
        notification_email=widget.notification_email,
        is_active=widget.is_active,
        config_version=widget.config_version,
        spam_blocked_count=widget.spam_blocked_count,
        embed_snippet=build_embed_snippet(widget.public_id),
        created_at=widget.created_at,
        updated_at=widget.updated_at,
    )


def list_widgets_for_tenant(db: Session, owner: User) -> list[WidgetResponse]:
    widgets = (
        db.query(Widget)
        .filter(Widget.owner_id == owner.id)
        .order_by(Widget.created_at.desc())
        .all()
    )
    return [serialize_widget(w) for w in widgets]


def get_widget_for_tenant(db: Session, owner: User, widget_id: uuid.UUID) -> Widget:
    widget = (
        db.query(Widget)
        .filter(Widget.id == widget_id, Widget.owner_id == owner.id)
        .first()
    )
    if widget is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Widget not found",
        )
    return widget


def create_widget_for_tenant(
    db: Session, owner: User, payload: WidgetCreateRequest
) -> WidgetResponse:
    public_id = generate_public_widget_id()
    while db.query(Widget.id).filter(Widget.public_id == public_id).first() is not None:
        public_id = generate_public_widget_id()

    fields = (
        [f.model_dump() for f in payload.fields_schema]
        if payload.fields_schema is not None
        else default_fields_for_type(payload.widget_type)
    )

    widget = Widget(
        public_id=public_id,
        owner_id=owner.id,
        name=payload.name.strip(),
        widget_type=payload.widget_type,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        button_text=payload.button_text.strip(),
        fields_schema=fields,
        display_options=payload.display_options.model_dump(),
        allowed_origins=payload.allowed_origins,
        webhook_url=payload.webhook_url,
        notification_email=str(payload.notification_email) if payload.notification_email else None,
        is_active=payload.is_active,
        config_version=1,
    )
    db.add(widget)
    db.commit()
    db.refresh(widget)
    return serialize_widget(widget)


def update_widget_for_tenant(
    db: Session, owner: User, widget_id: uuid.UUID, payload: WidgetUpdateRequest
) -> WidgetResponse:
    widget = get_widget_for_tenant(db, owner, widget_id)
    update_data = payload.model_dump(exclude_unset=True)

    if "fields_schema" in update_data and update_data["fields_schema"] is not None:
        update_data["fields_schema"] = [
            f.model_dump() if hasattr(f, "model_dump") else f
            for f in update_data["fields_schema"]
        ]
    if "display_options" in update_data and update_data["display_options"] is not None:
        val = update_data["display_options"]
        update_data["display_options"] = val.model_dump() if hasattr(val, "model_dump") else val
    if "notification_email" in update_data and update_data["notification_email"] is not None:
        update_data["notification_email"] = str(update_data["notification_email"])

    for key, value in update_data.items():
        setattr(widget, key, value)

    widget.config_version += 1
    db.add(widget)
    db.commit()
    db.refresh(widget)
    return serialize_widget(widget)


def delete_widget_for_tenant(db: Session, owner: User, widget_id: uuid.UUID) -> None:
    widget = get_widget_for_tenant(db, owner, widget_id)
    db.delete(widget)
    db.commit()


def get_widget_snippet(db: Session, owner: User, widget_id: uuid.UUID) -> WidgetSnippetResponse:
    widget = get_widget_for_tenant(db, owner, widget_id)
    settings = get_settings()
    base = settings.PUBLIC_BASE_URL.rstrip("/")
    version = settings.WIDGET_BUNDLE_VERSION
    script_url = f"{base}/assets/widget.{version}.js?id={widget.public_id}"
    return WidgetSnippetResponse(
        widget_id=widget.id,
        public_id=widget.public_id,
        bundle_version=version,
        script_url=script_url,
        embed_snippet=f'<script src="{script_url}" defer></script>',
        legacy_snippet=f'<script src="{base}/widget.js?id={widget.public_id}" defer></script>',
    )
