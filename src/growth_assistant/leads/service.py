from collections.abc import Callable
from uuid import UUID, uuid4

from .models import LeadCreate, LeadResponse
from .repository import LeadRepository


class LeadService:
    def __init__(
        self,
        repository: LeadRepository,
        uuid_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        self._repository = repository
        self._uuid_factory = uuid_factory

    def create_lead(self, lead: LeadCreate) -> LeadResponse:
        new_lead = LeadResponse(
            id=self._uuid_factory(),
            **lead.model_dump(),
        )
        return self._repository.save(new_lead)

    def get_lead(self, lead_id: UUID) -> LeadResponse | None:
        return self._repository.get(lead_id)
