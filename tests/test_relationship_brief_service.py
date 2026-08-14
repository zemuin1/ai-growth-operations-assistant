from uuid import uuid4

import pytest

from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import InMemoryLeadRepository
from growth_assistant.relationship_brief.models import (
    RelationshipBrief,
    RelationshipBriefRequest,
)
from growth_assistant.relationship_brief.service import (
    RelationshipBriefLeadNotFoundError,
    RelationshipBriefService,
)


class DeterministicGenerator:
    def __init__(self, result: RelationshipBrief) -> None:
        self._result = result
        self.requests: list[RelationshipBriefRequest] = []

    def generate(self, request: RelationshipBriefRequest) -> RelationshipBrief:
        self.requests.append(request)
        return self._result


def lead() -> LeadResponse:
    return LeadResponse(
        id=uuid4(),
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        source="Referral",
        notes="Interested in a townhouse.",
    )


def brief() -> RelationshipBrief:
    return RelationshipBrief(
        summary="Ada is interested in a townhouse.",
        known_facts=["Interested in a townhouse."],
        missing_information=["What location does Ada prefer?"],
        tags=["Buyer", "Townhouse"],
    )


def test_service_retrieves_lead_and_returns_generated_brief() -> None:
    saved_lead = lead()
    repository = InMemoryLeadRepository()
    repository.save(saved_lead)
    expected = brief()
    generator = DeterministicGenerator(expected)
    service = RelationshipBriefService(repository, generator)

    result = service.generate_for_lead(saved_lead.id)

    assert result == expected
    assert generator.requests == [RelationshipBriefRequest(lead=saved_lead)]


def test_service_raises_for_missing_lead_without_calling_generator() -> None:
    missing_lead_id = uuid4()
    generator = DeterministicGenerator(brief())
    service = RelationshipBriefService(InMemoryLeadRepository(), generator)

    with pytest.raises(RelationshipBriefLeadNotFoundError) as error:
        service.generate_for_lead(missing_lead_id)

    assert error.value.lead_id == missing_lead_id
    assert generator.requests == []
