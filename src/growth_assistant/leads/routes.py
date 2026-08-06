from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, status

from .models import LeadCreate, LeadResponse
from .repository import InMemoryLeadRepository

router = APIRouter()
repository = InMemoryLeadRepository()


@router.post(
    "/leads",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_lead(lead: LeadCreate) -> LeadResponse:
    new_lead = LeadResponse(
        id=uuid4(),
        **lead.model_dump(),
    )
    return repository.save(new_lead)


@router.get("/leads/{lead_id}", response_model=LeadResponse)
def get_lead(lead_id: UUID) -> LeadResponse:
    lead = repository.get(lead_id)

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found",
        )

    return lead
