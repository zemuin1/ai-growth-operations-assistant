from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .generator import FollowUpPlanGenerationError
from .models import FollowUpPlan
from .service import FollowUpPlanLeadNotFoundError, FollowUpPlanService


def create_follow_up_plan_router(service: FollowUpPlanService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/leads/{lead_id}/follow-up-plan",
        response_model=FollowUpPlan,
    )
    def generate_follow_up_plan(lead_id: UUID) -> FollowUpPlan:
        try:
            return service.generate_for_lead(lead_id)
        except FollowUpPlanLeadNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead not found",
            ) from error
        except FollowUpPlanGenerationError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Follow-up plan is temporarily unavailable",
            ) from error

    return router
