from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from growth_assistant.processing_package.models import LeadProcessingPackage


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ProcessingPackageReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_id: UUID
    lead_id: UUID
    status: ReviewStatus
    package_snapshot: LeadProcessingPackage
    reviewer_notes: str | None = None
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def validate_review(self) -> "ProcessingPackageReview":
        if self.lead_id != self.package_snapshot.lead.id:
            raise ValueError("lead_id must match the package snapshot lead id")
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise ValueError("review timestamps must be timezone-aware")
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must not precede created_at")
        return self


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reviewer_notes: str | None = None


class PendingReviewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    package_snapshot: LeadProcessingPackage | None = None
    reviewer_notes: str | None = None

    @model_validator(mode="after")
    def validate_update(self) -> "PendingReviewUpdate":
        if not self.model_fields_set:
            raise ValueError("at least one review field must be provided")
        if (
            "package_snapshot" in self.model_fields_set
            and self.package_snapshot is None
        ):
            raise ValueError("package_snapshot cannot be null")
        return self
