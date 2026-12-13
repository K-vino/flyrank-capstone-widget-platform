import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import (
    WidgetCreateRequest,
    WidgetResponse,
    WidgetSnippetResponse,
    WidgetUpdateRequest,
)
from app.services import widget_service

router = APIRouter(prefix="/api/v1/widgets", tags=["widgets"])


@router.get("", response_model=list[WidgetResponse])
def list_widgets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return widget_service.list_widgets_for_tenant(db, current_user)


@router.post("", response_model=WidgetResponse, status_code=status.HTTP_201_CREATED)
def create_widget(
    payload: WidgetCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return widget_service.create_widget_for_tenant(db, current_user, payload)


@router.get("/{widget_id}", response_model=WidgetResponse)
def get_widget(
    widget_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    widget = widget_service.get_widget_for_tenant(db, current_user, widget_id)
    return widget_service.serialize_widget(widget)


@router.patch("/{widget_id}", response_model=WidgetResponse)
def update_widget(
    widget_id: uuid.UUID,
    payload: WidgetUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return widget_service.update_widget_for_tenant(db, current_user, widget_id, payload)


@router.delete("/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_widget(
    widget_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    widget_service.delete_widget_for_tenant(db, current_user, widget_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{widget_id}/snippet", response_model=WidgetSnippetResponse)
def get_snippet(
    widget_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return widget_service.get_widget_snippet(db, current_user, widget_id)
