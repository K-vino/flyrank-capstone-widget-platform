from collections import defaultdict
from datetime import timedelta
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import BackgroundJob, Submission, User, Widget, utcnow
from app.schemas import (
    DashboardAnalyticsResponse,
    DashboardSummaryResponse,
    GeoBreakdownItem,
    JobHealthStats,
    PerWidgetStat,
    SubmissionListResponse,
    SubmissionResponse,
    TimeSeriesPoint,
)


def list_submissions_for_tenant(
    db: Session,
    owner: User,
    widget_id: uuid.UUID | None = None,
    country: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> SubmissionListResponse:
    query = db.query(Submission).filter(Submission.owner_id == owner.id)

    if widget_id is not None:
        query = query.filter(Submission.widget_id == widget_id)
    if country:
        query = query.filter(Submission.geo_country.ilike(f"%{country.strip()}%"))

    all_matching = query.order_by(Submission.created_at.desc()).all()
    if search:
        needle = search.strip().lower()
        all_matching = [
            s
            for s in all_matching
            if needle in str(s.payload).lower()
            or needle in (s.geo_city or "").lower()
            or needle in (s.geo_country or "").lower()
        ]

    total = len(all_matching)
    start = (page - 1) * page_size
    sliced = all_matching[start : start + page_size]

    return SubmissionListResponse(
        items=[SubmissionResponse.model_validate(s) for s in sliced],
        total=total,
        page=page,
        page_size=page_size,
    )


def get_submission_for_tenant(db: Session, owner: User, submission_id: uuid.UUID) -> Submission:
    submission = (
        db.query(Submission)
        .filter(Submission.id == submission_id, Submission.owner_id == owner.id)
        .first()
    )
    if submission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    return submission


def delete_submission_for_tenant(db: Session, owner: User, submission_id: uuid.UUID) -> None:
    submission = get_submission_for_tenant(db, owner, submission_id)
    db.delete(submission)
    db.commit()


def get_dashboard_summary(db: Session, owner: User) -> DashboardSummaryResponse:
    now = utcnow()
    last_24h = now - timedelta(hours=24)
    last_7d = now - timedelta(days=7)

    widgets = db.query(Widget).filter(Widget.owner_id == owner.id).all()
    total_widgets = len(widgets)
    active_widgets = sum(1 for w in widgets if w.is_active)
    spam_blocked_total = sum(w.spam_blocked_count for w in widgets)

    total_submissions = db.query(func.count(Submission.id)).filter(Submission.owner_id == owner.id).scalar() or 0
    submissions_24h = (
        db.query(func.count(Submission.id))
        .filter(Submission.owner_id == owner.id, Submission.created_at >= last_24h)
        .scalar()
        or 0
    )
    submissions_7d = (
        db.query(func.count(Submission.id))
        .filter(Submission.owner_id == owner.id, Submission.created_at >= last_7d)
        .scalar()
        or 0
    )
    geo_enriched_count = (
        db.query(func.count(Submission.id))
        .filter(Submission.owner_id == owner.id, Submission.geo_status == "enriched")
        .scalar()
        or 0
    )
    failed_jobs_count = (
        db.query(func.count(BackgroundJob.id))
        .filter(BackgroundJob.tenant_id == owner.id, BackgroundJob.status == "failed_permanent")
        .scalar()
        or 0
    )

    enrichment_rate = round((geo_enriched_count / total_submissions) * 100, 1) if total_submissions > 0 else 0.0

    return DashboardSummaryResponse(
        total_widgets=total_widgets,
        active_widgets=active_widgets,
        total_submissions=total_submissions,
        submissions_last_24h=submissions_24h,
        submissions_last_7d=submissions_7d,
        spam_blocked_total=spam_blocked_total,
        geo_enriched_count=geo_enriched_count,
        geo_enrichment_rate=enrichment_rate,
        failed_jobs_count=failed_jobs_count,
    )


def get_dashboard_analytics(db: Session, owner: User, days: int = 14) -> DashboardAnalyticsResponse:
    now = utcnow()
    start_date = (now - timedelta(days=days - 1)).date()

    submissions = (
        db.query(Submission)
        .filter(Submission.owner_id == owner.id)
        .order_by(Submission.created_at.asc())
        .all()
    )
    widgets = db.query(Widget).filter(Widget.owner_id == owner.id).all()
    jobs = db.query(BackgroundJob).filter(BackgroundJob.tenant_id == owner.id).all()

    daily_counts: dict[str, int] = defaultdict(int)
    for offset in range(days):
        day_str = (start_date + timedelta(days=offset)).isoformat()
        daily_counts[day_str] = 0

    widget_submission_counts: dict[uuid.UUID, int] = defaultdict(int)
    geo_counts: dict[tuple[str, str | None], int] = defaultdict(int)

    for sub in submissions:
        day_key = sub.created_at.date().isoformat()
        if day_key in daily_counts:
            daily_counts[day_key] += 1
        widget_submission_counts[sub.widget_id] += 1
        country_label = sub.geo_country or "Unknown / Unenriched"
        geo_counts[(country_label, sub.geo_country_code)] += 1

    submissions_over_time = [
        TimeSeriesPoint(date=date_str, count=count)
        for date_str, count in sorted(daily_counts.items())
    ]

    per_widget_stats = [
        PerWidgetStat(
            widget_id=w.id,
            public_id=w.public_id,
            name=w.name,
            widget_type=w.widget_type,
            submissions_count=widget_submission_counts[w.id],
            spam_blocked_count=w.spam_blocked_count,
        )
        for w in widgets
    ]

    geo_breakdown = [
        GeoBreakdownItem(country=country, country_code=code, count=count)
        for (country, code), count in sorted(geo_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    job_health = JobHealthStats(
        pending=sum(1 for j in jobs if j.status in {"pending", "processing"}),
        retrying=sum(1 for j in jobs if j.status == "retrying"),
        succeeded=sum(1 for j in jobs if j.status == "succeeded"),
        failed_permanent=sum(1 for j in jobs if j.status == "failed_permanent"),
    )

    return DashboardAnalyticsResponse(
        submissions_over_time=submissions_over_time,
        per_widget_stats=per_widget_stats,
        geo_breakdown=geo_breakdown,
        job_health=job_health,
    )
