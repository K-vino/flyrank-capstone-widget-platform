import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import BackgroundJobResponse
from app.services import job_service

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


@router.get("", response_model=list[BackgroundJobResponse])
def list_jobs(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = job_service.list_jobs_for_tenant(db, current_user, limit=limit)
    return [BackgroundJobResponse.model_validate(j) for j in jobs]


@router.post("/{job_id}/retry", response_model=BackgroundJobResponse)
def retry_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = job_service.retry_job_for_tenant(db, current_user, job_id)
    return BackgroundJobResponse.model_validate(job)
