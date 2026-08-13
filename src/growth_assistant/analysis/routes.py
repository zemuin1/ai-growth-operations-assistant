from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .analyzer import LeadAnalysisError
from .models import LeadAnalysis
from .service import LeadAnalysisService, LeadNotFoundError


def create_analysis_router(service: LeadAnalysisService) -> APIRouter:
    router = APIRouter()

    @router.post("/leads/{lead_id}/analysis", response_model=LeadAnalysis)
    def analyze_lead(lead_id: UUID) -> LeadAnalysis:
        try:
            return service.analyze_lead(lead_id)
        except LeadNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead not found",
            ) from error
        except LeadAnalysisError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Lead analysis is temporarily unavailable",
            ) from error

    return router
