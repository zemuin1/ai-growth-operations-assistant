from pydantic import BaseModel, ConfigDict, Field

from growth_assistant.leads.models import LeadResponse


class OutreachDraftsRequest(BaseModel):
    lead: LeadResponse


class OutreachDrafts(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email_subject: str = Field(min_length=1, max_length=120)
    email_body: str = Field(min_length=1, max_length=1500)
    sms_body: str = Field(min_length=1, max_length=320)
