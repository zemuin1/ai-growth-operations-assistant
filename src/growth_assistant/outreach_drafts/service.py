from uuid import UUID

from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import LeadRepository

from .generator import OutreachDraftsGenerator
from .models import OutreachDrafts, OutreachDraftsRequest


class OutreachDraftsLeadNotFoundError(Exception):
    def __init__(self, lead_id: UUID) -> None:
        self.lead_id = lead_id
        super().__init__(f"Lead not found: {lead_id}")


class OutreachDraftsService:
    def __init__(
        self,
        repository: LeadRepository,
        generator: OutreachDraftsGenerator,
    ) -> None:
        self._repository = repository
        self._generator = generator

    def generate_for_lead(self, lead_id: UUID) -> OutreachDrafts:
        lead = self._repository.get(lead_id)
        if lead is None:
            raise OutreachDraftsLeadNotFoundError(lead_id)

        return self.generate(lead)

    def generate(self, lead: LeadResponse) -> OutreachDrafts:
        return self._generator.generate(OutreachDraftsRequest(lead=lead))
