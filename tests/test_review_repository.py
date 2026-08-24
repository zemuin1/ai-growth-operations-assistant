from datetime import UTC, datetime
from uuid import uuid4

from test_review_models import package

from growth_assistant.reviews.models import ProcessingPackageReview, ReviewStatus
from growth_assistant.reviews.repository import (
    InMemoryReviewRepository,
    ReviewRepository,
)


def review() -> ProcessingPackageReview:
    snapshot = package()
    now = datetime.now(UTC)
    return ProcessingPackageReview(
        review_id=uuid4(),
        lead_id=snapshot.lead.id,
        status=ReviewStatus.PENDING,
        package_snapshot=snapshot,
        reviewer_notes="Please verify timing.",
        created_at=now,
        updated_at=now,
    )


def test_in_memory_repository_saves_and_gets_complete_review() -> None:
    repository: ReviewRepository = InMemoryReviewRepository()
    pending_review = review()

    assert repository.save(pending_review) == pending_review
    assert repository.get(pending_review.review_id) == pending_review


def test_in_memory_repository_returns_none_for_missing_review() -> None:
    repository = InMemoryReviewRepository()

    assert repository.get(uuid4()) is None


def test_in_memory_repository_updates_only_pending_reviews() -> None:
    repository = InMemoryReviewRepository()
    pending_review = repository.save(review())
    approved = pending_review.model_copy(update={"status": ReviewStatus.APPROVED})

    assert repository.update_pending(approved) is True
    assert (
        repository.update_pending(
            approved.model_copy(update={"status": ReviewStatus.REJECTED})
        )
        is False
    )
    assert repository.get(approved.review_id) == approved
