from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class LeadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    email: EmailStr | None = None
    phone: str | None = None
    source: str | None = None
    notes: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_email_or_phone(self) -> "LeadCreate":
        if self.email is None and not self.phone:
            raise ValueError("At least one of email or phone is required")
        return self


class LeadResponse(LeadCreate):
    id: UUID
