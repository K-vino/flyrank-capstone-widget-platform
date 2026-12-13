import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import (
    DashboardAnalyticsResponse,
    DashboardSummaryResponse,
    SubmissionListResponse,
    SubmissionResponse,
)
from app.services import analytics_service

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.get_dashboard_summary(db, current_user)


@router.get("/dashboard/analytics", response_model=DashboardAnalyticsResponse)
def dashboard_analytics(
    days: int = Query(default=14, ge=1, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.get_dashboard_analytics(db, current_user, days=days)


@router.get("/submissions", response_model=SubmissionListResponse)
def list_submissions(
    widget_id: uuid.UUID | None = Query(default=None),
    country: str | None = Query(default=None, max_length=120),
    search: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.list_submissions_for_tenant(
        db,
        current_user,
        widget_id=widget_id,
        country=country,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/submissions/{submission_id}", response_model=SubmissionResponse)
def get_submission(
    submission_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    submission = analytics_service.get_submission_for_tenant(db, current_user, submission_id)
    return SubmissionResponse.model_validate(submission)


@router.delete("/submissions/{submission_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_submission(
    submission_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analytics_service.delete_submission_for_tenant(db, current_user, submission_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
