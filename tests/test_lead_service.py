from uuid import UUID, uuid4

from growth_assistant.leads.models import LeadCreate, LeadResponse
from growth_assistant.leads.repository import InMemoryLeadRepository
from growth_assistant.leads.service import LeadService


def lead_input() -> LeadCreate:
    return LeadCreate(
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        phone="+1 555 0100",
        source="Referral",
        notes="Interested in a townhouse.",
    )


def test_create_lead_generates_id_and_saves_lead() -> None:
    lead_id = UUID("f9e7f029-69e5-49cf-a692-4dcd3617b915")
    repository = InMemoryLeadRepository()
    service = LeadService(repository, uuid_factory=lambda: lead_id)

    created_lead = service.create_lead(lead_input())

    assert created_lead == LeadResponse(id=lead_id, **lead_input().model_dump())
    assert repository.get(lead_id) == created_lead


def test_get_lead_returns_saved_lead() -> None:
    repository = InMemoryLeadRepository()
    service = LeadService(repository)
    saved_lead = service.create_lead(lead_input())

    assert service.get_lead(saved_lead.id) == saved_lead


def test_get_lead_returns_none_for_missing_lead() -> None:
    service = LeadService(InMemoryLeadRepository())

    assert service.get_lead(uuid4()) is None
