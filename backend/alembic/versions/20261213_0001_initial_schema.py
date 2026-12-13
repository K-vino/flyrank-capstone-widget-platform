"""Initial schema for users, widgets, submissions, idempotency_keys, background_jobs.

Revision ID: 20261213_0001
Revises:
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261213_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("company_name", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "widgets",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("public_id", sa.String(length=32), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("widget_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("button_text", sa.String(length=60), nullable=False),
        sa.Column("fields_schema", json_type, nullable=False),
        sa.Column("display_options", json_type, nullable=False),
        sa.Column("allowed_origins", json_type, nullable=False),
        sa.Column("webhook_url", sa.String(length=500), nullable=True),
        sa.Column("notification_email", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("config_version", sa.Integer(), nullable=False),
        sa.Column("spam_blocked_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_widgets_public_id", "widgets", ["public_id"], unique=True)
    op.create_index("ix_widgets_owner_id", "widgets", ["owner_id"], unique=False)

    op.create_table(
        "submissions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("widget_id", sa.Uuid(as_uuid=True), sa.ForeignKey("widgets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("payload", json_type, nullable=False),
        sa.Column("visitor_ip", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("page_url", sa.String(length=500), nullable=True),
        sa.Column("geo_country", sa.String(length=120), nullable=True),
        sa.Column("geo_country_code", sa.String(length=8), nullable=True),
        sa.Column("geo_region", sa.String(length=120), nullable=True),
        sa.Column("geo_city", sa.String(length=120), nullable=True),
        sa.Column("geo_provider", sa.String(length=32), nullable=False),
        sa.Column("geo_status", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_submissions_widget_id", "submissions", ["widget_id"], unique=False)
    op.create_index("ix_submissions_owner_id", "submissions", ["owner_id"], unique=False)
    op.create_index("ix_submissions_owner_created", "submissions", ["owner_id", "created_at"], unique=False)
    op.create_index("ix_submissions_widget_created", "submissions", ["widget_id", "created_at"], unique=False)

    op.create_table(
        "idempotency_keys",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("widget_id", sa.Uuid(as_uuid=True), sa.ForeignKey("widgets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("response_body", json_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("widget_id", "key", name="uq_idempotency_widget_key"),
    )
    op.create_index("ix_idempotency_keys_widget_id", "idempotency_keys", ["widget_id"], unique=False)

    op.create_table(
        "background_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("widget_id", sa.Uuid(as_uuid=True), sa.ForeignKey("widgets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("submission_id", sa.Uuid(as_uuid=True), sa.ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("job_key", sa.String(length=128), nullable=False),
        sa.Column("payload", json_type, nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_background_jobs_tenant_id", "background_jobs", ["tenant_id"], unique=False)
    op.create_index("ix_background_jobs_widget_id", "background_jobs", ["widget_id"], unique=False)
    op.create_index("ix_background_jobs_submission_id", "background_jobs", ["submission_id"], unique=False)
    op.create_index("ix_background_jobs_job_key", "background_jobs", ["job_key"], unique=True)
    op.create_index("ix_background_jobs_status", "background_jobs", ["status"], unique=False)
    op.create_index("ix_background_jobs_status_next_run", "background_jobs", ["status", "next_run_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_background_jobs_status_next_run", table_name="background_jobs")
    op.drop_index("ix_background_jobs_status", table_name="background_jobs")
    op.drop_index("ix_background_jobs_job_key", table_name="background_jobs")
    op.drop_index("ix_background_jobs_submission_id", table_name="background_jobs")
    op.drop_index("ix_background_jobs_widget_id", table_name="background_jobs")
    op.drop_index("ix_background_jobs_tenant_id", table_name="background_jobs")
    op.drop_table("background_jobs")

    op.drop_index("ix_idempotency_keys_widget_id", table_name="idempotency_keys")
    op.drop_table("idempotency_keys")

    op.drop_index("ix_submissions_widget_created", table_name="submissions")
    op.drop_index("ix_submissions_owner_created", table_name="submissions")
    op.drop_index("ix_submissions_owner_id", table_name="submissions")
    op.drop_index("ix_submissions_widget_id", table_name="submissions")
    op.drop_table("submissions")

    op.drop_index("ix_widgets_owner_id", table_name="widgets")
    op.drop_index("ix_widgets_public_id", table_name="widgets")
    op.drop_table("widgets")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
