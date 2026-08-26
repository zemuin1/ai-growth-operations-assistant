from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from growth_assistant.processing_package.models import LeadProcessingPackage


class ExportStatus(StrEnum):
    EXPORTED = "exported"


class CRMExport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    export_id: UUID
    review_id: UUID
    lead_id: UUID
    provider: str
    exported_at: datetime
    status: ExportStatus
    package_snapshot: LeadProcessingPackage

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("provider must be nonblank")
        return value

    @model_validator(mode="after")
    def validate_export(self) -> "CRMExport":
        if self.lead_id != self.package_snapshot.lead.id:
            raise ValueError("lead_id must match the package snapshot lead id")
        if self.exported_at.tzinfo is None:
            raise ValueError("exported_at must be timezone-aware")
        return self
