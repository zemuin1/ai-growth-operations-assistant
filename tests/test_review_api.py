import copy
import logging
import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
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
from growth_assistant.reviews.sqlite_repository import SQLiteReviewRepository


class FakeAnalyzer:
    def __init__(self, error: LeadAnalysisError | None = None) -> None:
        self.error = error
        self.requests: list[LeadAnalysisRequest] = []

    def analyze(self, request: LeadAnalysisRequest) -> LeadAnalysis:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return LeadAnalysis(
            category=LeadCategory.BUYER,
            confidence=0.9,
            priority=LeadPriority.HIGH,
            reasoning="Ada is actively looking.",
            recommended_action="Schedule a consultation.",
        )


class FakeBriefGenerator:
    def generate(self, request: RelationshipBriefRequest) -> RelationshipBrief:
        return RelationshipBrief(
            summary="Ada is interested in a townhouse.",
            known_facts=["Interested in a townhouse."],
            missing_information=["Preferred location?"],
            tags=["Buyer"],
        )


class FakeDraftsGenerator:
    def generate(self, request: OutreachDraftsRequest) -> OutreachDrafts:
        return OutreachDrafts(
            email_subject="Your townhouse search",
            email_body="Hi Ada, when would you like to talk?",
            sms_body="Hi Ada, when would you like to talk?",
        )


class FakePlanGenerator:
    def generate(self, request: FollowUpPlanRequest) -> FollowUpPlan:
        return FollowUpPlan(
            next_best_action="Call Ada.",
            follow_up_steps=["Review the lead.", "Call Ada."],
            recommended_timing="Within one business day.",
            rationale="Ada is actively looking.",
        )


def lead_payload() -> dict[str, str]:
    return {
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.com",
        "notes": "Interested in a townhouse.",
    }


def app_client(
    database_path: Path,
    analyzer: FakeAnalyzer | None = None,
) -> TestClient:
    return TestClient(
        create_app(
            database_path,
            analyzer=analyzer or FakeAnalyzer(),
            relationship_brief_generator=FakeBriefGenerator(),
            outreach_drafts_generator=FakeDraftsGenerator(),
            follow_up_plan_generator=FakePlanGenerator(),
        )
    )


def create_lead_and_review(
    client: TestClient,
    reviewer_notes: str | None = None,
) -> tuple[dict[str, object], dict[str, object]]:
    lead_response = client.post("/api/v1/leads", json=lead_payload())
    lead = lead_response.json()
    body = {"reviewer_notes": reviewer_notes} if reviewer_notes is not None else None
    review_response = client.post(
        f"/api/v1/leads/{lead['id']}/processing-package-reviews",
        json=body,
    )
    assert lead_response.status_code == 201
    assert review_response.status_code == 201
    return lead, review_response.json()


def test_api_creates_reads_edits_and_approves_review(tmp_path: Path) -> None:
    analyzer = FakeAnalyzer()
    with app_client(tmp_path / "reviews.db", analyzer) as client:
        lead, created = create_lead_and_review(client, "Check timing.")
        review_id = created["review_id"]

        read_response = client.get(f"/api/v1/processing-package-reviews/{review_id}")
        replacement = copy.deepcopy(created["package_snapshot"])
        assert isinstance(replacement, dict)
        drafts = replacement["outreach_drafts"]
        assert isinstance(drafts, dict)
        drafts["email_subject"] = "Updated subject"
        edit_response = client.patch(
            f"/api/v1/processing-package-reviews/{review_id}",
            json={"package_snapshot": replacement, "reviewer_notes": None},
        )
        approve_response = client.post(
            f"/api/v1/processing-package-reviews/{review_id}/approve"
        )

    assert created["lead_id"] == lead["id"]
    assert created["status"] == "pending"
    assert created["reviewer_notes"] == "Check timing."
    assert read_response.status_code == 200
    assert read_response.json() == created
    assert edit_response.status_code == 200
    assert (
        edit_response.json()["package_snapshot"]["outreach_drafts"]["email_subject"]
        == "Updated subject"
    )
    assert edit_response.json()["reviewer_notes"] is None
    assert approve_response.status_code == 200
    assert approve_response.json()["status"] == "approved"
    assert (
        approve_response.json()["package_snapshot"]
        == edit_response.json()["package_snapshot"]
    )
    assert len(analyzer.requests) == 1


def test_api_rejects_review_without_regenerating_package(tmp_path: Path) -> None:
    analyzer = FakeAnalyzer()
    with app_client(tmp_path / "reviews.db", analyzer) as client:
        _, created = create_lead_and_review(client)
        response = client.post(
            f"/api/v1/processing-package-reviews/{created['review_id']}/reject"
        )

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert response.json()["package_snapshot"] == created["package_snapshot"]
    assert len(analyzer.requests) == 1


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_api_repeated_finalization_returns_conflict(
    tmp_path: Path,
    action: str,
) -> None:
    with app_client(tmp_path / "reviews.db") as client:
        _, created = create_lead_and_review(client)
        url = f"/api/v1/processing-package-reviews/{created['review_id']}/{action}"
        first_response = client.post(url)
        repeated_response = client.post(url)

    assert first_response.status_code == 200
    assert repeated_response.status_code == 409
    assert repeated_response.json() == {"detail": "Review has already been finalized"}


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_api_finalized_review_cannot_be_edited(
    tmp_path: Path,
    action: str,
) -> None:
    with app_client(tmp_path / "reviews.db") as client:
        _, created = create_lead_and_review(client)
        review_url = f"/api/v1/processing-package-reviews/{created['review_id']}"
        client.post(f"{review_url}/{action}")
        response = client.patch(review_url, json={"reviewer_notes": "Too late"})

    assert response.status_code == 409
    assert response.json() == {"detail": "Finalized review cannot be edited"}


def test_api_review_survives_application_recreation(tmp_path: Path) -> None:
    database_path = tmp_path / "reviews.db"
    with app_client(database_path) as first_client:
        _, created = create_lead_and_review(first_client)

    with app_client(database_path) as recreated_client:
        response = recreated_client.get(
            f"/api/v1/processing-package-reviews/{created['review_id']}"
        )

    assert response.status_code == 200
    assert response.json() == created


def test_api_returns_not_found_for_missing_lead_and_review(tmp_path: Path) -> None:
    with app_client(tmp_path / "reviews.db") as client:
        lead_response = client.post(
            f"/api/v1/leads/{uuid4()}/processing-package-reviews"
        )
        review_response = client.get(f"/api/v1/processing-package-reviews/{uuid4()}")

    assert lead_response.status_code == 404
    assert lead_response.json() == {"detail": "Lead not found"}
    assert review_response.status_code == 404
    assert review_response.json() == {"detail": "Review not found"}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/v1/leads/not-a-uuid/processing-package-reviews"),
        ("get", "/api/v1/processing-package-reviews/not-a-uuid"),
        ("patch", "/api/v1/processing-package-reviews/not-a-uuid"),
        ("post", "/api/v1/processing-package-reviews/not-a-uuid/approve"),
        ("post", "/api/v1/processing-package-reviews/not-a-uuid/reject"),
    ],
)
def test_api_returns_422_for_malformed_uuid(
    tmp_path: Path,
    method: str,
    path: str,
) -> None:
    with app_client(tmp_path / "reviews.db") as client:
        response = client.request(method, path, json={"reviewer_notes": "Note"})

    assert response.status_code == 422


def test_api_rejects_invalid_edit_payload(tmp_path: Path) -> None:
    with app_client(tmp_path / "reviews.db") as client:
        _, created = create_lead_and_review(client)
        response = client.patch(
            f"/api/v1/processing-package-reviews/{created['review_id']}",
            json={"package_snapshot": None},
        )

    assert response.status_code == 422


def test_api_generation_failure_is_sanitized_and_not_persisted(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    provider_details = "provider failure containing secret-key and request payload"
    analyzer = FakeAnalyzer(LeadAnalysisError(provider_details))
    database_path = tmp_path / "reviews.db"

    with (
        caplog.at_level(
            logging.ERROR,
            logger="growth_assistant.processing_package.service",
        ),
        app_client(database_path, analyzer) as client,
    ):
        lead_response = client.post("/api/v1/leads", json=lead_payload())
        response = client.post(
            f"/api/v1/leads/{lead_response.json()['id']}/processing-package-reviews"
        )

    assert response.status_code == 502
    assert response.json() == {
        "detail": "Lead processing package is temporarily unavailable"
    }
    assert provider_details not in response.text
    assert "Lead processing package generation failed" in caplog.text
    assert provider_details in caplog.text

    SQLiteReviewRepository(database_path).get(uuid4())
    with sqlite3.connect(database_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM processing_package_reviews"
        ).fetchone()
    assert count == (0,)
