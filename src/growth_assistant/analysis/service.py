from uuid import UUID

from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import LeadRepository

from .analyzer import LeadAnalyzer
from .models import LeadAnalysis, LeadAnalysisRequest


class LeadNotFoundError(Exception):
    def __init__(self, lead_id: UUID) -> None:
        self.lead_id = lead_id
        super().__init__(f"Lead not found: {lead_id}")


class LeadAnalysisService:
    def __init__(
        self,
        repository: LeadRepository,
        analyzer: LeadAnalyzer,
    ) -> None:
        self._repository = repository
        self._analyzer = analyzer

    def analyze_lead(self, lead_id: UUID) -> LeadAnalysis:
        lead = self._repository.get(lead_id)
        if lead is None:
            raise LeadNotFoundError(lead_id)

        return self.analyze(lead)

    def analyze(self, lead: LeadResponse) -> LeadAnalysis:
        return self._analyzer.analyze(LeadAnalysisRequest(lead=lead))
