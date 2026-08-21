from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .generator import OutreachDraftsGenerationError
from .models import OutreachDrafts
from .service import OutreachDraftsLeadNotFoundError, OutreachDraftsService


def create_outreach_drafts_router(service: OutreachDraftsService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/leads/{lead_id}/outreach-drafts",
        response_model=OutreachDrafts,
    )
    def generate_outreach_drafts(lead_id: UUID) -> OutreachDrafts:
        try:
            return service.generate_for_lead(lead_id)
        except OutreachDraftsLeadNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead not found",
            ) from error
        except OutreachDraftsGenerationError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Outreach drafts are temporarily unavailable",
            ) from error

    return router
