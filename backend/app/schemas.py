from datetime import datetime
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


WidgetType = Literal["signup_form", "contact_form", "cta_popover"]
FieldType = Literal["text", "email", "textarea", "tel"]


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=120)
    company_name: str | None = Field(default=None, max_length=120)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    company_name: str | None
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class WidgetFieldSchema(BaseModel):
    name: str = Field(..., pattern=r"^[a-zA-Z0-9_]{1,40}$")
    label: str = Field(..., min_length=1, max_length=80)
    type: FieldType = "text"
    required: bool = True
    placeholder: str | None = Field(default=None, max_length=120)


class DisplayOptions(BaseModel):
    accent_color: str = Field(default="#10b981", pattern=r"^#[0-9a-fA-F]{6}$")
    position: Literal["inline", "bottom-right", "modal"] = "inline"
    trigger_delay_seconds: int = Field(default=0, ge=0, le=60)
    theme: Literal["light", "dark"] = "light"


def default_fields_for_type(widget_type: WidgetType) -> list[dict[str, Any]]:
    if widget_type == "contact_form":
        return [
            {"name": "name", "label": "Full Name", "type": "text", "required": True, "placeholder": "Jane Doe"},
            {"name": "email", "label": "Work Email", "type": "email", "required": True, "placeholder": "jane@company.com"},
            {"name": "message", "label": "How can we help?", "type": "textarea", "required": True, "placeholder": "Tell us about your project"},
        ]
    if widget_type == "cta_popover":
        return [
            {"name": "email", "label": "Email Address", "type": "email", "required": True, "placeholder": "you@example.com"},
        ]
    return [
        {"name": "name", "label": "Name", "type": "text", "required": False, "placeholder": "Your name"},
        {"name": "email", "label": "Email Address", "type": "email", "required": True, "placeholder": "you@example.com"},
    ]


class WidgetCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    widget_type: WidgetType = "signup_form"
    title: str = Field(..., min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=1000)
    button_text: str = Field(default="Get Started", min_length=1, max_length=60)
    fields_schema: list[WidgetFieldSchema] | None = Field(default=None, max_length=12)
    display_options: DisplayOptions = Field(default_factory=DisplayOptions)
    allowed_origins: list[str] = Field(default_factory=lambda: ["*"], max_length=20)
    webhook_url: str | None = Field(default=None, max_length=500)
    notification_email: EmailStr | None = None
    is_active: bool = True

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        trimmed = value.strip()
        if not (trimmed.startswith("http://") or trimmed.startswith("https://")):
            raise ValueError("webhook_url must start with http:// or https://")
        return trimmed


class WidgetUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    widget_type: WidgetType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=1000)
    button_text: str | None = Field(default=None, min_length=1, max_length=60)
    fields_schema: list[WidgetFieldSchema] | None = Field(default=None, max_length=12)
    display_options: DisplayOptions | None = None
    allowed_origins: list[str] | None = Field(default=None, max_length=20)
    webhook_url: str | None = Field(default=None, max_length=500)
    notification_email: EmailStr | None = None
    is_active: bool | None = None

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        trimmed = value.strip()
        if not (trimmed.startswith("http://") or trimmed.startswith("https://")):
            raise ValueError("webhook_url must start with http:// or https://")
        return trimmed


class WidgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    public_id: str
    owner_id: uuid.UUID
    name: str
    widget_type: str
    title: str
    description: str | None
    button_text: str
    fields_schema: list[dict[str, Any]]
    display_options: dict[str, Any]
    allowed_origins: list[str]
    webhook_url: str | None
    notification_email: str | None
    is_active: bool
    config_version: int
    spam_blocked_count: int
    embed_snippet: str
    created_at: datetime
    updated_at: datetime


class WidgetSnippetResponse(BaseModel):
    widget_id: uuid.UUID
    public_id: str
    bundle_version: str
    script_url: str
    embed_snippet: str
    legacy_snippet: str


class PublicWidgetConfigResponse(BaseModel):
    public_id: str
    widget_type: str
    title: str
    description: str | None
    button_text: str
    fields_schema: list[dict[str, Any]]
    display_options: dict[str, Any]
    honeypot_field: str = "_hp_website"
    config_version: int


class PublicSubmissionRequest(BaseModel):
    widget_id: str = Field(..., min_length=3, max_length=64)
    data: dict[str, Any] = Field(...)
    honeypot: str | None = Field(default=None, max_length=500)
    page_url: str | None = Field(default=None, max_length=500)

    @field_validator("data")
    @classmethod
    def validate_data_bounds(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) == 0:
            raise ValueError("data must include at least one field")
        if len(value) > 25:
            raise ValueError("data exceeds maximum of 25 fields")
        for key, item in value.items():
            if not isinstance(key, str) or len(key) > 64:
                raise ValueError("All field names must be strings under 64 characters")
            if isinstance(item, str) and len(item) > 2000:
                raise ValueError(f"Field '{key}' exceeds 2000 character limit")
        return value


class PublicSubmissionResponse(BaseModel):
    status: str
    submission_id: uuid.UUID | None = None
    widget_id: str
    geo_enriched: bool = False
    geo_provider: str = "none"
    message: str


class SubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    widget_id: uuid.UUID
    owner_id: uuid.UUID
    payload: dict[str, Any]
    visitor_ip: str | None
    user_agent: str | None
    page_url: str | None
    geo_country: str | None
    geo_country_code: str | None
    geo_region: str | None
    geo_city: str | None
    geo_provider: str
    geo_status: str
    idempotency_key: str | None
    created_at: datetime


class SubmissionListResponse(BaseModel):
    items: list[SubmissionResponse]
    total: int
    page: int
    page_size: int


class BackgroundJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    widget_id: uuid.UUID
    submission_id: uuid.UUID
    job_type: str
    job_key: str
    status: str
    attempts: int
    max_attempts: int
    next_run_at: datetime
    last_error: str | None
    created_at: datetime
    updated_at: datetime


class DashboardSummaryResponse(BaseModel):
    total_widgets: int
    active_widgets: int
    total_submissions: int
    submissions_last_24h: int
    submissions_last_7d: int
    spam_blocked_total: int
    geo_enriched_count: int
    geo_enrichment_rate: float
    failed_jobs_count: int


class TimeSeriesPoint(BaseModel):
    date: str
    count: int


class PerWidgetStat(BaseModel):
    widget_id: uuid.UUID
    public_id: str
    name: str
    widget_type: str
    submissions_count: int
    spam_blocked_count: int


class GeoBreakdownItem(BaseModel):
    country: str
    country_code: str | None
    count: int


class JobHealthStats(BaseModel):
    pending: int
    retrying: int
    succeeded: int
    failed_permanent: int


class DashboardAnalyticsResponse(BaseModel):
    submissions_over_time: list[TimeSeriesPoint]
    per_widget_stats: list[PerWidgetStat]
    geo_breakdown: list[GeoBreakdownItem]
    job_health: JobHealthStats


class ProviderToggleRequest(BaseModel):
    geo_provider_a_mode: Literal["live", "mock", "down"] | None = None
    geo_provider_b_mode: Literal["live", "mock", "down"] | None = None
    email_mode: Literal["console", "smtp", "fail"] | None = None
