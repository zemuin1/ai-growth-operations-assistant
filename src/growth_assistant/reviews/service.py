from datetime import UTC, datetime
from uuid import UUID, uuid4

from growth_assistant.processing_package.service import (
    LeadProcessingPackageService,
    ProcessingPackageGenerationError,
    ProcessingPackageLeadNotFoundError,
)

from .models import PendingReviewUpdate, ProcessingPackageReview, ReviewStatus
from .repository import ReviewRepository


class ReviewNotFoundError(Exception):
    def __init__(self, review_id: UUID) -> None:
        self.review_id = review_id
        super().__init__(f"Review not found: {review_id}")


class ReviewLeadNotFoundError(Exception):
    def __init__(self, lead_id: UUID) -> None:
        self.lead_id = lead_id
        super().__init__(f"Lead not found: {lead_id}")


class ReviewPackageGenerationError(Exception):
    """Raised when a package cannot be generated for initial review."""


class InvalidReviewStateTransitionError(Exception):
    def __init__(self, current: ReviewStatus, requested: ReviewStatus) -> None:
        self.current = current
        self.requested = requested
        super().__init__(f"Cannot transition review from {current} to {requested}")


class FinalizedReviewEditError(Exception):
    def __init__(self, status: ReviewStatus) -> None:
        self.status = status
        super().__init__(f"Cannot edit a {status} review")


class ReviewPackageLeadMismatchError(Exception):
    """Raised when an edit attempts to replace the review's lead."""


class ReviewService:
    def __init__(
        self,
        repository: ReviewRepository,
        processing_package_service: LeadProcessingPackageService,
    ) -> None:
        self._repository = repository
        self._processing_package_service = processing_package_service

    def create_for_lead(
        self,
        lead_id: UUID,
        reviewer_notes: str | None = None,
    ) -> ProcessingPackageReview:
        try:
            package = self._processing_package_service.generate_for_lead(lead_id)
        except ProcessingPackageLeadNotFoundError as error:
            raise ReviewLeadNotFoundError(lead_id) from error
        except ProcessingPackageGenerationError as error:
            raise ReviewPackageGenerationError from error

        now = datetime.now(UTC)
        return self._repository.save(
            ProcessingPackageReview(
                review_id=uuid4(),
                lead_id=lead_id,
                status=ReviewStatus.PENDING,
                package_snapshot=package,
                reviewer_notes=reviewer_notes,
                created_at=now,
                updated_at=now,
            )
        )

    def get(self, review_id: UUID) -> ProcessingPackageReview:
        review = self._repository.get(review_id)
        if review is None:
            raise ReviewNotFoundError(review_id)
        return review

    def approve(self, review_id: UUID) -> ProcessingPackageReview:
        return self._finalize(review_id, ReviewStatus.APPROVED)

    def reject(self, review_id: UUID) -> ProcessingPackageReview:
        return self._finalize(review_id, ReviewStatus.REJECTED)

    def edit(
        self,
        review_id: UUID,
        update: PendingReviewUpdate,
    ) -> ProcessingPackageReview:
        review = self.get(review_id)
        if review.status is not ReviewStatus.PENDING:
            raise FinalizedReviewEditError(review.status)

        changes: dict[str, object] = {"updated_at": datetime.now(UTC)}
        if "package_snapshot" in update.model_fields_set:
            assert update.package_snapshot is not None
            if update.package_snapshot.lead.id != review.lead_id:
                raise ReviewPackageLeadMismatchError
            changes["package_snapshot"] = update.package_snapshot
        if "reviewer_notes" in update.model_fields_set:
            changes["reviewer_notes"] = update.reviewer_notes

        edited = review.model_copy(update=changes)
        if self._repository.update_pending(edited):
            return edited

        current = self._repository.get(review_id)
        if current is None:
            raise ReviewNotFoundError(review_id)
        raise FinalizedReviewEditError(current.status)

    def _finalize(
        self,
        review_id: UUID,
        requested_status: ReviewStatus,
    ) -> ProcessingPackageReview:
        review = self.get(review_id)
        if review.status is not ReviewStatus.PENDING:
            raise InvalidReviewStateTransitionError(review.status, requested_status)

        finalized = review.model_copy(
            update={
                "status": requested_status,
                "updated_at": datetime.now(UTC),
            }
        )
        if self._repository.update_pending(finalized):
            return finalized

        current = self._repository.get(review_id)
        if current is None:
            raise ReviewNotFoundError(review_id)
        raise InvalidReviewStateTransitionError(current.status, requested_status)
