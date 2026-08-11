from typing import Protocol
from uuid import UUID

from .models import LeadResponse


class LeadRepository(Protocol):
    def save(self, lead: LeadResponse) -> LeadResponse: ...

    def get(self, lead_id: UUID) -> LeadResponse | None: ...


class InMemoryLeadRepository:
    def __init__(self) -> None:
        self._leads: dict[UUID, LeadResponse] = {}

    def save(self, lead: LeadResponse) -> LeadResponse:
        self._leads[lead.id] = lead
        return lead

    def get(self, lead_id: UUID) -> LeadResponse | None:
        return self._leads.get(lead_id)
