from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .models import CRMExport
from .service import (
    ExportFailureError,
    ExportNotFoundError,
    ExportReviewNotFoundError,
    ExportService,
    ReviewNotApprovedForExportError,
)


def create_export_router(service: ExportService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/processing-package-reviews/{review_id}/exports",
        response_model=CRMExport,
    )
    def export_review(review_id: UUID) -> CRMExport:
        try:
            return service.export_review(review_id)
        except ExportReviewNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Review not found",
            ) from error
        except ReviewNotApprovedForExportError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Review must be approved before export",
            ) from error
        except ExportFailureError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="CRM export is temporarily unavailable",
            ) from error

    @router.get("/exports/{export_id}", response_model=CRMExport)
    def get_export(export_id: UUID) -> CRMExport:
        try:
            return service.get(export_id)
        except ExportNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Export not found",
            ) from error

    return router
