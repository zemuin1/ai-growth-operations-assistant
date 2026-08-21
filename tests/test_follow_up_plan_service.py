from uuid import uuid4

import pytest

from growth_assistant.follow_up.models import FollowUpPlan, FollowUpPlanRequest
from growth_assistant.follow_up.service import (
    FollowUpPlanLeadNotFoundError,
    FollowUpPlanService,
)
from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import InMemoryLeadRepository


class DeterministicGenerator:
    def __init__(self, result: FollowUpPlan) -> None:
        self._result = result
        self.requests: list[FollowUpPlanRequest] = []

    def generate(self, request: FollowUpPlanRequest) -> FollowUpPlan:
        self.requests.append(request)
        return self._result


def lead() -> LeadResponse:
    return LeadResponse(
        id=uuid4(),
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        source="Referral",
        notes="Would like to discuss selling a home.",
    )


def plan() -> FollowUpPlan:
    return FollowUpPlan(
        next_best_action="Call Ada to discuss the home she may sell.",
        follow_up_steps=["Review the lead.", "Call Ada."],
        recommended_timing="Within one business day.",
        rationale="Ada would like to discuss selling a home.",
    )


def test_service_retrieves_lead_and_returns_generated_plan() -> None:
    saved_lead = lead()
    repository = InMemoryLeadRepository()
    repository.save(saved_lead)
    expected = plan()
    generator = DeterministicGenerator(expected)
    service = FollowUpPlanService(repository, generator)

    result = service.generate_for_lead(saved_lead.id)

    assert result == expected
    assert generator.requests == [FollowUpPlanRequest(lead=saved_lead)]


def test_service_raises_for_missing_lead_without_calling_generator() -> None:
    missing_lead_id = uuid4()
    generator = DeterministicGenerator(plan())
    service = FollowUpPlanService(InMemoryLeadRepository(), generator)

    with pytest.raises(FollowUpPlanLeadNotFoundError) as error:
        service.generate_for_lead(missing_lead_id)

    assert error.value.lead_id == missing_lead_id
    assert generator.requests == []
