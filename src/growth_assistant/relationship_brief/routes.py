from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .generator import RelationshipBriefGenerationError
from .models import RelationshipBrief
from .service import RelationshipBriefLeadNotFoundError, RelationshipBriefService


def create_relationship_brief_router(service: RelationshipBriefService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/leads/{lead_id}/relationship-brief",
        response_model=RelationshipBrief,
    )
    def generate_relationship_brief(lead_id: UUID) -> RelationshipBrief:
        try:
            return service.generate_for_lead(lead_id)
        except RelationshipBriefLeadNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead not found",
            ) from error
        except RelationshipBriefGenerationError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Relationship brief is temporarily unavailable",
            ) from error

    return router
