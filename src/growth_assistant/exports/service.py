from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from growth_assistant.reviews.models import ReviewStatus
from growth_assistant.reviews.repository import ReviewRepository

from .exporter import CRMExporter, CRMExporterError
from .models import CRMExport, ExportStatus
from .repository import ExportRepository


class ExportReviewNotFoundError(Exception):
    def __init__(self, review_id: UUID) -> None:
        self.review_id = review_id
        super().__init__(f"Review not found: {review_id}")


class ReviewNotApprovedForExportError(Exception):
    def __init__(self, review_id: UUID) -> None:
        self.review_id = review_id
        super().__init__(f"Review is not approved: {review_id}")


class ExportNotFoundError(Exception):
    def __init__(self, export_id: UUID) -> None:
        self.export_id = export_id
        super().__init__(f"Export not found: {export_id}")


class ExportFailureError(Exception):
    """Raised when an approved review cannot be exported."""


class ExportService:
    def __init__(
        self,
        review_repository: ReviewRepository,
        export_repository: ExportRepository,
        exporter: CRMExporter,
    ) -> None:
        self._review_repository = review_repository
        self._export_repository = export_repository
        self._exporter = exporter

    def export_review(self, review_id: UUID) -> CRMExport:
        review = self._review_repository.get(review_id)
        if review is None:
            raise ExportReviewNotFoundError(review_id)
        if review.status is not ReviewStatus.APPROVED:
            raise ReviewNotApprovedForExportError(review_id)

        existing = self._export_repository.get_by_review(review_id)
        if existing is not None:
            return existing

        export = CRMExport(
            export_id=uuid5(NAMESPACE_URL, f"growth-assistant-export:{review_id}"),
            review_id=review.review_id,
            lead_id=review.lead_id,
            provider=self._exporter.provider,
            exported_at=datetime.now(UTC),
            status=ExportStatus.EXPORTED,
            package_snapshot=review.package_snapshot.model_copy(deep=True),
        )
        try:
            receipt = self._exporter.export(export)
        except CRMExporterError as error:
            raise ExportFailureError from error

        if receipt.provider != export.provider:
            raise ExportFailureError

        try:
            saved = self._export_repository.save_if_review_approved(
                export,
                str(receipt.file_location),
            )
        except Exception as error:
            raise ExportFailureError from error
        if saved:
            return export

        existing = self._export_repository.get_by_review(review_id)
        if existing is not None:
            return existing
        raise ReviewNotApprovedForExportError(review_id)

    def get(self, export_id: UUID) -> CRMExport:
        export = self._export_repository.get(export_id)
        if export is None:
            raise ExportNotFoundError(export_id)
        return export
