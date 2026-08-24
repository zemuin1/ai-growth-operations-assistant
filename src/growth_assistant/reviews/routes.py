from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .models import PendingReviewUpdate, ProcessingPackageReview, ReviewCreate
from .service import (
    FinalizedReviewEditError,
    InvalidReviewStateTransitionError,
    ReviewLeadNotFoundError,
    ReviewNotFoundError,
    ReviewPackageGenerationError,
    ReviewPackageLeadMismatchError,
    ReviewService,
)


def create_review_router(service: ReviewService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/leads/{lead_id}/processing-package-reviews",
        response_model=ProcessingPackageReview,
        status_code=status.HTTP_201_CREATED,
    )
    def create_review(
        lead_id: UUID,
        request: ReviewCreate | None = None,
    ) -> ProcessingPackageReview:
        try:
            reviewer_notes = request.reviewer_notes if request is not None else None
            return service.create_for_lead(lead_id, reviewer_notes)
        except ReviewLeadNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead not found",
            ) from error
        except ReviewPackageGenerationError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Lead processing package is temporarily unavailable",
            ) from error

    @router.get(
        "/processing-package-reviews/{review_id}",
        response_model=ProcessingPackageReview,
    )
    def get_review(review_id: UUID) -> ProcessingPackageReview:
        try:
            return service.get(review_id)
        except ReviewNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Review not found",
            ) from error

    @router.patch(
        "/processing-package-reviews/{review_id}",
        response_model=ProcessingPackageReview,
    )
    def edit_review(
        review_id: UUID,
        update: PendingReviewUpdate,
    ) -> ProcessingPackageReview:
        try:
            return service.edit(review_id, update)
        except ReviewNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Review not found",
            ) from error
        except FinalizedReviewEditError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Finalized review cannot be edited",
            ) from error
        except ReviewPackageLeadMismatchError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Package snapshot lead does not match the review lead",
            ) from error

    @router.post(
        "/processing-package-reviews/{review_id}/approve",
        response_model=ProcessingPackageReview,
    )
    def approve_review(review_id: UUID) -> ProcessingPackageReview:
        return _finalize_review(service, review_id, approve=True)

    @router.post(
        "/processing-package-reviews/{review_id}/reject",
        response_model=ProcessingPackageReview,
    )
    def reject_review(review_id: UUID) -> ProcessingPackageReview:
        return _finalize_review(service, review_id, approve=False)

    return router


def _finalize_review(
    service: ReviewService,
    review_id: UUID,
    *,
    approve: bool,
) -> ProcessingPackageReview:
    try:
        return service.approve(review_id) if approve else service.reject(review_id)
    except ReviewNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found",
        ) from error
    except InvalidReviewStateTransitionError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Review has already been finalized",
        ) from error
