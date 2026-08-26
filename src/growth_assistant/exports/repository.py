from typing import Protocol
from uuid import UUID

from .models import CRMExport


class ExportRepository(Protocol):
    def save_if_review_approved(
        self,
        export: CRMExport,
        file_location: str,
    ) -> bool: ...

    def get(self, export_id: UUID) -> CRMExport | None: ...

    def get_by_review(self, review_id: UUID) -> CRMExport | None: ...


class InMemoryExportRepository:
    def __init__(self, approved_review_ids: set[UUID] | None = None) -> None:
        self._approved_review_ids = approved_review_ids or set()
        self._exports: dict[UUID, CRMExport] = {}
        self._exports_by_review: dict[UUID, UUID] = {}

    def save_if_review_approved(
        self,
        export: CRMExport,
        file_location: str,
    ) -> bool:
        del file_location
        if export.review_id not in self._approved_review_ids:
            return False
        if export.review_id in self._exports_by_review:
            return False
        stored = export.model_copy(deep=True)
        self._exports[export.export_id] = stored
        self._exports_by_review[export.review_id] = export.export_id
        return True

    def get(self, export_id: UUID) -> CRMExport | None:
        export = self._exports.get(export_id)
        return export.model_copy(deep=True) if export is not None else None

    def get_by_review(self, review_id: UUID) -> CRMExport | None:
        export_id = self._exports_by_review.get(review_id)
        return self.get(export_id) if export_id is not None else None
