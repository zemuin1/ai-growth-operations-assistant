from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator, model_validator


class NotificationChannel(StrEnum):
    EMAIL = "email"


class NotificationStatus(StrEnum):
    """Pilot adapter acceptance status, not external email delivery confirmation."""

    SENT = "sent"


class AgentNotification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notification_id: UUID
    export_id: UUID
    review_id: UUID
    lead_id: UUID
    channel: NotificationChannel
    provider: str
    recipient: EmailStr
    subject: str
    body: str
    created_at: datetime
    status: NotificationStatus

    @field_validator("provider", "subject", "body")
    @classmethod
    def validate_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must be nonblank")
        return value

    @model_validator(mode="after")
    def validate_notification(self) -> "AgentNotification":
        if self.created_at.tzinfo is None:
            raise ValueError("created_at must be timezone-aware")
        return self
