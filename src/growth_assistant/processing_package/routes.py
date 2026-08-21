from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .models import LeadProcessingPackage
from .service import (
    LeadProcessingPackageService,
    ProcessingPackageGenerationError,
    ProcessingPackageLeadNotFoundError,
)


def create_processing_package_router(
    service: LeadProcessingPackageService,
) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/leads/{lead_id}/processing-package",
        response_model=LeadProcessingPackage,
    )
    def generate_processing_package(lead_id: UUID) -> LeadProcessingPackage:
        try:
            return service.generate_for_lead(lead_id)
        except ProcessingPackageLeadNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead not found",
            ) from error
        except ProcessingPackageGenerationError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Lead processing package is temporarily unavailable",
            ) from error

    return router
