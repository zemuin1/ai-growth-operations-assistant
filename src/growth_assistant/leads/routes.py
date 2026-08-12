from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .models import LeadCreate, LeadResponse
from .service import LeadService


def create_lead_router(service: LeadService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/leads",
        response_model=LeadResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_lead(lead: LeadCreate) -> LeadResponse:
        return service.create_lead(lead)

    @router.get("/leads/{lead_id}", response_model=LeadResponse)
    def get_lead(lead_id: UUID) -> LeadResponse:
        lead = service.get_lead(lead_id)

        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lead not found",
            )

        return lead

    return router
