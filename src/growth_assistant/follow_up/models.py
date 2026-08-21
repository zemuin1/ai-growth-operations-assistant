from pydantic import BaseModel, ConfigDict, Field, field_validator

from growth_assistant.leads.models import LeadResponse


class FollowUpPlanRequest(BaseModel):
    lead: LeadResponse


class FollowUpPlan(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    next_best_action: str = Field(min_length=1)
    follow_up_steps: list[str] = Field(min_length=1, max_length=5)
    recommended_timing: str = Field(min_length=1)
    rationale: str = Field(min_length=1)

    @field_validator("follow_up_steps")
    @classmethod
    def trim_and_reject_blank_steps(cls, value: list[str]) -> list[str]:
        trimmed = [step.strip() for step in value]
        if any(not step for step in trimmed):
            raise ValueError("follow-up steps must not be blank")
        return trimmed
