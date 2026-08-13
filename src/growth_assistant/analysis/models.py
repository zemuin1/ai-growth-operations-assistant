from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from growth_assistant.leads.models import LeadResponse


class LeadCategory(StrEnum):
    BUYER = "Buyer"
    SELLER = "Seller"
    INVESTOR = "Investor"
    PASSIVE_INVESTOR = "Passive Investor"
    REALTOR_AGENT = "Realtor / Agent"
    LENDER = "Lender"
    CONTRACTOR_VENDOR = "Contractor / Vendor"
    PROFESSIONAL_SERVICE_PROVIDER = "Professional Service Provider"
    OTHER = "Other"


class LeadPriority(StrEnum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class LeadAnalysisRequest(BaseModel):
    lead: LeadResponse


class LeadAnalysis(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    category: LeadCategory
    confidence: float = Field(ge=0, le=1)
    priority: LeadPriority
    reasoning: str = Field(min_length=1)
    recommended_action: str = Field(min_length=1)
