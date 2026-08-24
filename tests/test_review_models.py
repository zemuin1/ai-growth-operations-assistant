from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from growth_assistant.analysis.models import LeadAnalysis, LeadCategory, LeadPriority
from growth_assistant.follow_up.models import FollowUpPlan
from growth_assistant.leads.models import LeadResponse
from growth_assistant.outreach_drafts.models import OutreachDrafts
from growth_assistant.processing_package.models import LeadProcessingPackage
from growth_assistant.relationship_brief.models import RelationshipBrief
from growth_assistant.reviews.models import (
    PendingReviewUpdate,
    ProcessingPackageReview,
    ReviewStatus,
)


def package(lead_id: UUID | None = None) -> LeadProcessingPackage:
    return LeadProcessingPackage(
        lead=LeadResponse(
            id=lead_id or uuid4(),
            first_name="Ada",
            last_name="Lovelace",
            email="ada@example.com",
            notes="Interested in a townhouse.",
        ),
        analysis=LeadAnalysis(
            category=LeadCategory.BUYER,
            confidence=0.9,
            priority=LeadPriority.HIGH,
            reasoning="Ada is actively looking.",
            recommended_action="Schedule a consultation.",
        ),
        relationship_brief=RelationshipBrief(
            summary="Ada is interested in a townhouse.",
            known_facts=["Interested in a townhouse."],
            missing_information=["Preferred location?"],
            tags=["Buyer"],
        ),
        outreach_drafts=OutreachDrafts(
            email_subject="Your townhouse search",
            email_body="Hi Ada, when would you like to talk?",
            sms_body="Hi Ada, when would you like to talk?",
        ),
        follow_up_plan=FollowUpPlan(
            next_best_action="Call Ada.",
            follow_up_steps=["Review the lead.", "Call Ada."],
            recommended_timing="Within one business day.",
            rationale="Ada is actively looking.",
        ),
    )


@pytest.mark.parametrize("status", list(ReviewStatus))
def test_review_accepts_each_supported_status(status: ReviewStatus) -> None:
    snapshot = package()
    now = datetime.now(UTC)

    review = ProcessingPackageReview(
        review_id=uuid4(),
        lead_id=snapshot.lead.id,
        status=status,
        package_snapshot=snapshot,
        created_at=now,
        updated_at=now,
    )

    assert review.status is status


def test_review_rejects_unknown_status() -> None:
    snapshot = package()
    now = datetime.now(UTC)

    with pytest.raises(ValidationError):
        ProcessingPackageReview.model_validate(
            {
                "review_id": uuid4(),
                "lead_id": snapshot.lead.id,
                "status": "in_progress",
                "package_snapshot": snapshot,
                "created_at": now,
                "updated_at": now,
            }
        )


def test_review_rejects_snapshot_for_another_lead() -> None:
    snapshot = package()
    now = datetime.now(UTC)

    with pytest.raises(ValidationError, match="package snapshot lead id"):
        ProcessingPackageReview(
            review_id=uuid4(),
            lead_id=uuid4(),
            status=ReviewStatus.PENDING,
            package_snapshot=snapshot,
            created_at=now,
            updated_at=now,
        )


def test_pending_update_requires_a_field_and_rejects_null_snapshot() -> None:
    with pytest.raises(ValidationError, match="at least one"):
        PendingReviewUpdate()
    with pytest.raises(ValidationError, match="cannot be null"):
        PendingReviewUpdate(package_snapshot=None)


def test_pending_update_allows_notes_to_be_explicitly_cleared() -> None:
    update = PendingReviewUpdate(reviewer_notes=None)

    assert "reviewer_notes" in update.model_fields_set
    assert update.reviewer_notes is None
