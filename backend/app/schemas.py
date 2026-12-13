import re
from datetime import datetime
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EMAIL_PATTERN = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,189}\.[^@\s]{2,}$")


class Credentials(BaseModel):
    email: Annotated[str, Field(min_length=3, max_length=254)]
    password: Annotated[str, Field(min_length=12, max_length=128)]

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Enter a valid email address")
        return value


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class WidgetCreate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    headline: Annotated[str, Field(default="Let's get in touch", max_length=140)]
    description: Annotated[str, Field(default="Leave your details and we'll be in touch.", max_length=300)]
    button_text: Annotated[str, Field(default="Send message", max_length=40)]
    webhook_url: Annotated[str | None, Field(default=None, max_length=2048)]

    @field_validator("name", "headline", "description", "button_text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            parts = urlsplit(value.strip())
            hostname = parts.hostname
        except ValueError as error:
            raise ValueError("Invalid webhook URL") from error
        if (
            parts.scheme != "https"
            or not hostname
            or parts.username
            or parts.password
        ):
            raise ValueError("Webhook URL must be an absolute HTTPS URL without user information")
        return value.strip()


class WidgetUpdate(BaseModel):
    name: Annotated[str | None, Field(default=None, min_length=1, max_length=100)]
    headline: Annotated[str | None, Field(default=None, max_length=140)]
    description: Annotated[str | None, Field(default=None, max_length=300)]
    button_text: Annotated[str | None, Field(default=None, max_length=40)]
    webhook_url: Annotated[str | None, Field(default=None, max_length=2048)]

    @field_validator("name", "headline", "description", "button_text")
    @classmethod
    def validate_text_update(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("This field cannot be blank")
        return value

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            parts = urlsplit(value.strip())
            hostname = parts.hostname
        except ValueError as error:
            raise ValueError("Invalid webhook URL") from error
        if (
            parts.scheme != "https"
            or not hostname
            or parts.username
            or parts.password
        ):
            raise ValueError("Webhook URL must be an absolute HTTPS URL without user information")
        return value.strip()

    @model_validator(mode="after")
    def reject_null_text_fields(self):
        for field in ("name", "headline", "description", "button_text"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class WidgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    headline: str
    description: str
    button_text: str
    webhook_url: str | None
    created_at: datetime


class LeadCreate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=120)]
    email: Annotated[str, Field(min_length=3, max_length=254)]
    phone: Annotated[str | None, Field(default=None, max_length=40)]
    message: Annotated[str | None, Field(default=None, max_length=4000)]
    website: Annotated[str | None, Field(default=None, max_length=500)]

    @field_validator("name", "email", "phone", "message", "website")
    @classmethod
    def strip_optional_text(cls, value):
        if value is None:
            return value
        return value.strip()

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value:
            raise ValueError("Name cannot be blank")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Enter a valid email address")
        return value


class LeadResponse(BaseModel):
    id: int
    status: str


class LeadItem(BaseModel):
    id: int
    name: str
    email: str
    phone: str | None
    message: str | None
    country: str | None
    city: str | None
    created_at: datetime
    delivery_status: str


class AnalyticsResponse(BaseModel):
    total_leads: int
    leads_today: int
    widgets: int
