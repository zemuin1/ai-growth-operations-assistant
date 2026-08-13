from uuid import uuid4

import pytest

from growth_assistant.analysis.models import (
    LeadAnalysis,
    LeadAnalysisRequest,
    LeadCategory,
    LeadPriority,
)
from growth_assistant.analysis.service import (
    LeadAnalysisService,
    LeadNotFoundError,
)
from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import InMemoryLeadRepository


class StubLeadAnalyzer:
    def __init__(self, result: LeadAnalysis) -> None:
        self._result = result
        self.requests: list[LeadAnalysisRequest] = []

    def analyze(self, request: LeadAnalysisRequest) -> LeadAnalysis:
        self.requests.append(request)
        return self._result


def lead() -> LeadResponse:
    return LeadResponse(
        id=uuid4(),
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        notes="Interested in a townhouse.",
    )


def analysis() -> LeadAnalysis:
    return LeadAnalysis(
        category=LeadCategory.BUYER,
        confidence=0.9,
        priority=LeadPriority.HIGH,
        reasoning="The lead is actively looking for a townhouse.",
        recommended_action="Schedule a buyer consultation.",
    )


def test_analyze_lead_retrieves_lead_and_returns_analyzer_result() -> None:
    saved_lead = lead()
    repository = InMemoryLeadRepository()
    repository.save(saved_lead)
    expected_analysis = analysis()
    analyzer = StubLeadAnalyzer(expected_analysis)
    service = LeadAnalysisService(repository, analyzer)

    result = service.analyze_lead(saved_lead.id)

    assert result == expected_analysis
    assert analyzer.requests == [LeadAnalysisRequest(lead=saved_lead)]


def test_analyze_lead_raises_for_missing_lead_without_calling_analyzer() -> None:
    missing_lead_id = uuid4()
    analyzer = StubLeadAnalyzer(analysis())
    service = LeadAnalysisService(InMemoryLeadRepository(), analyzer)

    with pytest.raises(LeadNotFoundError) as error:
        service.analyze_lead(missing_lead_id)

    assert error.value.lead_id == missing_lead_id
    assert analyzer.requests == []
