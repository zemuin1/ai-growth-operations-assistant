from typing import cast
from uuid import UUID, uuid4

import pytest
from test_review_models import package

from growth_assistant.processing_package.service import (
    LeadProcessingPackageService,
    ProcessingPackageGenerationError,
    ProcessingPackageLeadNotFoundError,
)
from growth_assistant.reviews.models import PendingReviewUpdate, ReviewStatus
from growth_assistant.reviews.repository import InMemoryReviewRepository
from growth_assistant.reviews.service import (
    FinalizedReviewEditError,
    InvalidReviewStateTransitionError,
    ReviewLeadNotFoundError,
    ReviewNotFoundError,
    ReviewPackageGenerationError,
    ReviewService,
)


class FakeProcessingPackageService:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[UUID] = []

    def generate_for_lead(self, lead_id: UUID):  # type: ignore[no-untyped-def]
        self.calls.append(lead_id)
        if self.error is not None:
            raise self.error
        return package(lead_id)


def service_with_fake(
    error: Exception | None = None,
) -> tuple[ReviewService, FakeProcessingPackageService]:
    fake = FakeProcessingPackageService(error)
    service = ReviewService(
        InMemoryReviewRepository(),
        cast(LeadProcessingPackageService, fake),
    )
    return service, fake


def test_create_persists_pending_review_with_snapshot() -> None:
    service, fake = service_with_fake()
    lead_id = uuid4()

    created = service.create_for_lead(lead_id, "Check the draft.")

    assert created.status is ReviewStatus.PENDING
    assert created.lead_id == lead_id
    assert created.package_snapshot.lead.id == lead_id
    assert created.reviewer_notes == "Check the draft."
    assert created.created_at == created.updated_at
    assert service.get(created.review_id) == created
    assert fake.calls == [lead_id]


def test_create_maps_missing_lead_and_generation_failure() -> None:
    missing_id = uuid4()
    missing_service, _ = service_with_fake(
        ProcessingPackageLeadNotFoundError(missing_id)
    )
    failing_service, _ = service_with_fake(ProcessingPackageGenerationError())

    with pytest.raises(ReviewLeadNotFoundError):
        missing_service.create_for_lead(missing_id)
    with pytest.raises(ReviewPackageGenerationError):
        failing_service.create_for_lead(uuid4())


def test_get_missing_review_fails() -> None:
    service, _ = service_with_fake()

    with pytest.raises(ReviewNotFoundError):
        service.get(uuid4())


def test_pending_review_package_and_notes_can_be_edited_and_cleared() -> None:
    service, fake = service_with_fake()
    created = service.create_for_lead(uuid4(), "Initial note")
    replacement = created.package_snapshot.model_copy(deep=True)
    replacement.outreach_drafts.email_subject = "Updated subject"

    edited = service.edit(
        created.review_id,
        PendingReviewUpdate(
            package_snapshot=replacement,
            reviewer_notes=None,
        ),
    )

    assert edited.package_snapshot.outreach_drafts.email_subject == "Updated subject"
    assert edited.reviewer_notes is None
    assert edited.updated_at >= created.updated_at
    assert fake.calls == [created.lead_id]


@pytest.mark.parametrize("final_status", [ReviewStatus.APPROVED, ReviewStatus.REJECTED])
def test_finalized_review_cannot_be_edited(final_status: ReviewStatus) -> None:
    service, _ = service_with_fake()
    created = service.create_for_lead(uuid4())
    if final_status is ReviewStatus.APPROVED:
        service.approve(created.review_id)
    else:
        service.reject(created.review_id)

    with pytest.raises(FinalizedReviewEditError):
        service.edit(
            created.review_id,
            PendingReviewUpdate(reviewer_notes="Too late"),
        )


@pytest.mark.parametrize(
    ("first_action", "second_action"),
    [
        ("approve", "approve"),
        ("approve", "reject"),
        ("reject", "reject"),
        ("reject", "approve"),
    ],
)
def test_repeated_or_cross_finalization_fails(
    first_action: str,
    second_action: str,
) -> None:
    service, fake = service_with_fake()
    created = service.create_for_lead(uuid4())

    first = getattr(service, first_action)(created.review_id)
    with pytest.raises(InvalidReviewStateTransitionError):
        getattr(service, second_action)(created.review_id)

    expected_status = {
        "approve": ReviewStatus.APPROVED,
        "reject": ReviewStatus.REJECTED,
    }[first_action]
    assert first.status is expected_status
    assert first.package_snapshot == created.package_snapshot
    assert fake.calls == [created.lead_id]
