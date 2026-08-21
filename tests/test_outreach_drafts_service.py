from uuid import uuid4

import pytest

from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import InMemoryLeadRepository
from growth_assistant.outreach_drafts.models import (
    OutreachDrafts,
    OutreachDraftsRequest,
)
from growth_assistant.outreach_drafts.service import (
    OutreachDraftsLeadNotFoundError,
    OutreachDraftsService,
)


class DeterministicGenerator:
    def __init__(self, result: OutreachDrafts) -> None:
        self._result = result
        self.requests: list[OutreachDraftsRequest] = []

    def generate(self, request: OutreachDraftsRequest) -> OutreachDrafts:
        self.requests.append(request)
        return self._result


def lead() -> LeadResponse:
    return LeadResponse(
        id=uuid4(),
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        source="Referral",
        notes="Would like to discuss selling her home.",
    )


def drafts() -> OutreachDrafts:
    return OutreachDrafts(
        email_subject="Discussing your home",
        email_body="Hi Ada, thanks for reaching out. When would you like to talk?",
        sms_body="Hi Ada, thanks for reaching out. When would be a good time to talk?",
    )


def test_service_retrieves_lead_and_returns_generated_drafts() -> None:
    saved_lead = lead()
    repository = InMemoryLeadRepository()
    repository.save(saved_lead)
    expected = drafts()
    generator = DeterministicGenerator(expected)
    service = OutreachDraftsService(repository, generator)

    result = service.generate_for_lead(saved_lead.id)

    assert result == expected
    assert generator.requests == [OutreachDraftsRequest(lead=saved_lead)]


def test_service_raises_for_missing_lead_without_calling_generator() -> None:
    missing_lead_id = uuid4()
    generator = DeterministicGenerator(drafts())
    service = OutreachDraftsService(InMemoryLeadRepository(), generator)

    with pytest.raises(OutreachDraftsLeadNotFoundError) as error:
        service.generate_for_lead(missing_lead_id)

    assert error.value.lead_id == missing_lead_id
    assert generator.requests == []
