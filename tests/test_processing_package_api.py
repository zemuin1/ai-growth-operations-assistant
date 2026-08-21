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
from growth_assistant.follow_up.models import FollowUpPlan, FollowUpPlanRequest
from growth_assistant.main import create_app
from growth_assistant.outreach_drafts.models import (
    OutreachDrafts,
    OutreachDraftsRequest,
)
from growth_assistant.relationship_brief.models import (
    RelationshipBrief,
    RelationshipBriefRequest,
)


class FakeAnalyzer:
    def __init__(self, error: LeadAnalysisError | None = None) -> None:
        self.error = error
        self.requests: list[LeadAnalysisRequest] = []

    def analyze(self, request: LeadAnalysisRequest) -> LeadAnalysis:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return analysis()


class FakeBriefGenerator:
    def generate(self, request: RelationshipBriefRequest) -> RelationshipBrief:
        return brief()


class FakeDraftsGenerator:
    def generate(self, request: OutreachDraftsRequest) -> OutreachDrafts:
        return drafts()


class FakePlanGenerator:
    def generate(self, request: FollowUpPlanRequest) -> FollowUpPlan:
        return plan()


def lead_payload() -> dict[str, str]:
    return {
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.com",
        "phone": "+1 555 0100",
        "source": "Referral",
        "notes": "Interested in a townhouse.",
    }


def analysis() -> LeadAnalysis:
    return LeadAnalysis(
        category=LeadCategory.BUYER,
        confidence=0.9,
        priority=LeadPriority.HIGH,
        reasoning="Ada is actively looking for a townhouse.",
        recommended_action="Schedule a buyer consultation.",
    )


def brief() -> RelationshipBrief:
    return RelationshipBrief(
        summary="Ada is interested in a townhouse.",
        known_facts=["Interested in a townhouse."],
        missing_information=["What location does Ada prefer?"],
        tags=["Buyer", "Townhouse"],
    )


def drafts() -> OutreachDrafts:
    return OutreachDrafts(
        email_subject="Your townhouse search",
        email_body="Hi Ada, when would you like to discuss your search?",
        sms_body="Hi Ada, when would be a good time to discuss your search?",
    )


def plan() -> FollowUpPlan:
    return FollowUpPlan(
        next_best_action="Call Ada about her townhouse search.",
        follow_up_steps=["Review the lead.", "Call Ada."],
        recommended_timing="Within one business day.",
        rationale="Ada is interested in a townhouse.",
    )


def app_client(tmp_path: Path, analyzer: FakeAnalyzer) -> TestClient:
    return TestClient(
        create_app(
            tmp_path / "leads.db",
            analyzer=analyzer,
            relationship_brief_generator=FakeBriefGenerator(),
            outreach_drafts_generator=FakeDraftsGenerator(),
            follow_up_plan_generator=FakePlanGenerator(),
        )
    )


def test_processing_package_returns_lead_and_all_generated_sections(
    tmp_path: Path,
) -> None:
    analyzer = FakeAnalyzer()

    with app_client(tmp_path, analyzer) as client:
        create_response = client.post("/api/v1/leads", json=lead_payload())
        created_lead = create_response.json()
        response = client.post(f"/api/v1/leads/{created_lead['id']}/processing-package")

    assert create_response.status_code == 201
    assert response.status_code == 200
    assert response.json() == {
        "lead": created_lead,
        "analysis": analysis().model_dump(mode="json"),
        "relationship_brief": brief().model_dump(mode="json"),
        "outreach_drafts": drafts().model_dump(mode="json"),
        "follow_up_plan": plan().model_dump(mode="json"),
    }
    assert len(analyzer.requests) == 1
    assert analyzer.requests[0].lead.id.hex == created_lead["id"].replace("-", "")


def test_processing_package_returns_not_found_for_missing_lead(
    tmp_path: Path,
) -> None:
    analyzer = FakeAnalyzer()

    with app_client(tmp_path, analyzer) as client:
        response = client.post(f"/api/v1/leads/{uuid4()}/processing-package")

    assert response.status_code == 404
    assert response.json() == {"detail": "Lead not found"}
    assert analyzer.requests == []


def test_processing_package_returns_422_for_malformed_uuid(tmp_path: Path) -> None:
    analyzer = FakeAnalyzer()

    with app_client(tmp_path, analyzer) as client:
        response = client.post("/api/v1/leads/not-a-uuid/processing-package")

    assert response.status_code == 422
    assert analyzer.requests == []


def test_processing_package_failure_does_not_leak_provider_details(
    tmp_path: Path,
) -> None:
    provider_details = "raw provider error with secret-key and request payload"
    analyzer = FakeAnalyzer(LeadAnalysisError(provider_details))

    with app_client(tmp_path, analyzer) as client:
        create_response = client.post("/api/v1/leads", json=lead_payload())
        response = client.post(
            f"/api/v1/leads/{create_response.json()['id']}/processing-package"
        )

    assert create_response.status_code == 201
    assert response.status_code == 502
    assert response.json() == {
        "detail": "Lead processing package is temporarily unavailable"
    }
    assert provider_details not in response.text
