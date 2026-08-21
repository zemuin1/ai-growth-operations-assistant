from uuid import UUID

from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import LeadRepository

from .generator import FollowUpPlanGenerator
from .models import FollowUpPlan, FollowUpPlanRequest


class FollowUpPlanLeadNotFoundError(Exception):
    def __init__(self, lead_id: UUID) -> None:
        self.lead_id = lead_id
        super().__init__(f"Lead not found: {lead_id}")


class FollowUpPlanService:
    def __init__(
        self,
        repository: LeadRepository,
        generator: FollowUpPlanGenerator,
    ) -> None:
        self._repository = repository
        self._generator = generator

    def generate_for_lead(self, lead_id: UUID) -> FollowUpPlan:
        lead = self._repository.get(lead_id)
        if lead is None:
            raise FollowUpPlanLeadNotFoundError(lead_id)

        return self.generate(lead)

    def generate(self, lead: LeadResponse) -> FollowUpPlan:
        return self._generator.generate(FollowUpPlanRequest(lead=lead))
