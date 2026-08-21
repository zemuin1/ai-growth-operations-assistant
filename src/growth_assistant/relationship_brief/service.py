from uuid import UUID

from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import LeadRepository

from .generator import RelationshipBriefGenerator
from .models import RelationshipBrief, RelationshipBriefRequest


class RelationshipBriefLeadNotFoundError(Exception):
    def __init__(self, lead_id: UUID) -> None:
        self.lead_id = lead_id
        super().__init__(f"Lead not found: {lead_id}")


class RelationshipBriefService:
    def __init__(
        self,
        repository: LeadRepository,
        generator: RelationshipBriefGenerator,
    ) -> None:
        self._repository = repository
        self._generator = generator

    def generate_for_lead(self, lead_id: UUID) -> RelationshipBrief:
        lead = self._repository.get(lead_id)
        if lead is None:
            raise RelationshipBriefLeadNotFoundError(lead_id)

        return self.generate(lead)

    def generate(self, lead: LeadResponse) -> RelationshipBrief:
        return self._generator.generate(RelationshipBriefRequest(lead=lead))
