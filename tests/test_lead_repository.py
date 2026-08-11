from uuid import uuid4

from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import InMemoryLeadRepository, LeadRepository


def test_in_memory_repository_saves_and_gets_lead() -> None:
    repository: LeadRepository = InMemoryLeadRepository()
    lead = LeadResponse(
        id=uuid4(),
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        notes="Interested in a townhouse.",
    )

    saved_lead = repository.save(lead)

    assert saved_lead == lead
    assert repository.get(lead.id) == lead


def test_in_memory_repository_returns_none_for_missing_lead() -> None:
    repository = InMemoryLeadRepository()

    assert repository.get(uuid4()) is None
