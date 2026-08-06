from .models import LeadResponse


class InMemoryLeadRepository:
    def __init__(self) -> None:
        self._leads: dict[str, LeadResponse] = {}

    def save(self, lead: LeadResponse) -> LeadResponse:
        self._leads[lead.id] = lead
        return lead

    def get(self, lead_id: str) -> LeadResponse | None:
        return self._leads.get(lead_id)