from uuid import uuid4

import pytest
from pydantic import ValidationError

from growth_assistant.analysis.models import (
    LeadAnalysis,
    LeadCategory,
    LeadPriority,
)
from growth_assistant.follow_up.models import FollowUpPlan
from growth_assistant.leads.models import LeadResponse
from growth_assistant.outreach_drafts.models import OutreachDrafts
from growth_assistant.processing_package.models import LeadProcessingPackage
from growth_assistant.relationship_brief.models import RelationshipBrief


def package_values() -> dict[str, object]:
    return {
        "lead": LeadResponse(
            id=uuid4(),
            first_name="Ada",
            last_name="Lovelace",
            email="ada@example.com",
            notes="Interested in a townhouse.",
        ),
        "analysis": LeadAnalysis(
            category=LeadCategory.BUYER,
            confidence=0.9,
            priority=LeadPriority.HIGH,
            reasoning="Ada is actively looking for a townhouse.",
            recommended_action="Schedule a buyer consultation.",
        ),
        "relationship_brief": RelationshipBrief(
            summary="Ada is interested in a townhouse.",
            known_facts=["Interested in a townhouse."],
            missing_information=["What location does Ada prefer?"],
            tags=["Buyer", "Townhouse"],
        ),
        "outreach_drafts": OutreachDrafts(
            email_subject="Your townhouse search",
            email_body="Hi Ada, when would you like to discuss your search?",
            sms_body="Hi Ada, when would be a good time to discuss your search?",
        ),
        "follow_up_plan": FollowUpPlan(
            next_best_action="Call Ada about her townhouse search.",
            follow_up_steps=["Review the lead.", "Call Ada."],
            recommended_timing="Within one business day.",
            rationale="Ada is interested in a townhouse.",
        ),
    }


def test_processing_package_contains_typed_lead_and_generated_sections() -> None:
    values = package_values()

    processing_package = LeadProcessingPackage.model_validate(values)

    assert processing_package.lead == values["lead"]
    assert processing_package.analysis == values["analysis"]
    assert processing_package.relationship_brief == values["relationship_brief"]
    assert processing_package.outreach_drafts == values["outreach_drafts"]
    assert processing_package.follow_up_plan == values["follow_up_plan"]


@pytest.mark.parametrize(
    "field",
    [
        "lead",
        "analysis",
        "relationship_brief",
        "outreach_drafts",
        "follow_up_plan",
    ],
)
def test_processing_package_requires_every_section(field: str) -> None:
    values = package_values()
    del values[field]

    with pytest.raises(ValidationError):
        LeadProcessingPackage.model_validate(values)
