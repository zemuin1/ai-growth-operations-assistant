from typing import Protocol
from uuid import UUID

from .models import ProcessingPackageReview, ReviewStatus


class ReviewRepository(Protocol):
    def save(self, review: ProcessingPackageReview) -> ProcessingPackageReview: ...

    def get(self, review_id: UUID) -> ProcessingPackageReview | None: ...

    def update_pending(self, review: ProcessingPackageReview) -> bool: ...


class InMemoryReviewRepository:
    def __init__(self) -> None:
        self._reviews: dict[UUID, ProcessingPackageReview] = {}

    def save(self, review: ProcessingPackageReview) -> ProcessingPackageReview:
        stored_review = review.model_copy(deep=True)
        self._reviews[review.review_id] = stored_review
        return stored_review.model_copy(deep=True)

    def get(self, review_id: UUID) -> ProcessingPackageReview | None:
        review = self._reviews.get(review_id)
        return review.model_copy(deep=True) if review is not None else None

    def update_pending(self, review: ProcessingPackageReview) -> bool:
        current = self._reviews.get(review.review_id)
        if current is None or current.status is not ReviewStatus.PENDING:
            return False
        self._reviews[review.review_id] = review.model_copy(deep=True)
        return True
