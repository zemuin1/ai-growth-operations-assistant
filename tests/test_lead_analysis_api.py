from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from growth_assistant.analysis.analyzer import LeadAnalysisError
from growth_assistant.analysis.models import (
    LeadAnalysis,
    LeadAnalysisRequest,
    LeadCategory,
    LeadPriority,
)
from growth_assistant.main import create_app


class FakeLeadAnalyzer:
    def __init__(
        self,
        result: LeadAnalysis | None = None,
        error: LeadAnalysisError | None = None,
    ) -> None:
        self._result = result
        self._error = error
        self.requests: list[LeadAnalysisRequest] = []

    def analyze(self, request: LeadAnalysisRequest) -> LeadAnalysis:
        self.requests.append(request)
        if self._error is not None:
            raise self._error
        assert self._result is not None
        return self._result


def valid_lead_payload() -> dict[str, str]:
    return {
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.com",
        "phone": "+1 555 0100",
        "source": "Referral",
        "notes": "Ready to tour a townhouse this weekend.",
    }


def analysis() -> LeadAnalysis:
    return LeadAnalysis(
        category=LeadCategory.BUYER,
        confidence=0.96,
        priority=LeadPriority.HIGH,
        reasoning="The lead is ready to tour a townhouse this weekend.",
        recommended_action="Contact the lead to schedule a townhouse tour.",
    )


def test_analyze_stored_lead_returns_structured_analysis(tmp_path: Path) -> None:
    expected = analysis()
    analyzer = FakeLeadAnalyzer(result=expected)

    with TestClient(create_app(tmp_path / "leads.db", analyzer=analyzer)) as client:
        create_response = client.post("/api/v1/leads", json=valid_lead_payload())
        lead_id = create_response.json()["id"]

        response = client.post(f"/api/v1/leads/{lead_id}/analysis")

    assert create_response.status_code == 201
    assert response.status_code == 200
    assert response.json() == expected.model_dump(mode="json")
    assert len(analyzer.requests) == 1
    assert analyzer.requests[0].lead.id.hex == lead_id.replace("-", "")
    assert analyzer.requests[0].lead.notes == valid_lead_payload()["notes"]


def test_analyze_missing_lead_returns_not_found(tmp_path: Path) -> None:
    analyzer = FakeLeadAnalyzer(result=analysis())

    with TestClient(create_app(tmp_path / "leads.db", analyzer=analyzer)) as client:
        response = client.post(f"/api/v1/leads/{uuid4()}/analysis")

    assert response.status_code == 404
    assert response.json() == {"detail": "Lead not found"}
    assert analyzer.requests == []


def test_analyze_malformed_uuid_returns_unprocessable_entity(tmp_path: Path) -> None:
    analyzer = FakeLeadAnalyzer(result=analysis())

    with TestClient(create_app(tmp_path / "leads.db", analyzer=analyzer)) as client:
        response = client.post("/api/v1/leads/not-a-uuid/analysis")

    assert response.status_code == 422
    assert analyzer.requests == []


def test_analyzer_failure_returns_sanitized_bad_gateway(tmp_path: Path) -> None:
    provider_details = "raw provider error with secret-key and request payload"
    analyzer = FakeLeadAnalyzer(error=LeadAnalysisError(provider_details))

    with TestClient(create_app(tmp_path / "leads.db", analyzer=analyzer)) as client:
        create_response = client.post("/api/v1/leads", json=valid_lead_payload())
        lead_id = create_response.json()["id"]

        response = client.post(f"/api/v1/leads/{lead_id}/analysis")

    assert create_response.status_code == 201
    assert response.status_code == 502
    assert response.json() == {"detail": "Lead analysis is temporarily unavailable"}
    assert provider_details not in response.text
