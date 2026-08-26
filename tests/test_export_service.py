from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from test_review_repository import review

from growth_assistant.exports.exporter import CRMExporterError, ExportReceipt
from growth_assistant.exports.repository import InMemoryExportRepository
from growth_assistant.exports.service import (
    ExportFailureError,
    ExportNotFoundError,
    ExportReviewNotFoundError,
    ExportService,
    ReviewNotApprovedForExportError,
)
from growth_assistant.reviews.models import ReviewStatus
from growth_assistant.reviews.repository import InMemoryReviewRepository


class FakeExporter:
    provider = "mock_crm"

    def __init__(self, error: bool = False) -> None:
        self.error = error
        self.exports = []  # type: ignore[var-annotated]

    def export(self, export):  # type: ignore[no-untyped-def]
        self.exports.append(export)
        if self.error:
            raise CRMExporterError
        return ExportReceipt(self.provider, Path("private/export.json"))


def configured_service(
    status: ReviewStatus,
    *,
    exporter: FakeExporter | None = None,
):  # type: ignore[no-untyped-def]
    review_repository = InMemoryReviewRepository()
    stored_review = review().model_copy(update={"status": status})
    review_repository.save(stored_review)
    fake = exporter or FakeExporter()
    approved_ids = (
        {stored_review.review_id} if status is ReviewStatus.APPROVED else set()
    )
    export_repository = InMemoryExportRepository(approved_ids)
    return (
        ExportService(review_repository, export_repository, fake),
        stored_review,
        fake,
    )


def test_missing_review_and_export_fail() -> None:
    service = ExportService(
        InMemoryReviewRepository(),
        InMemoryExportRepository(),
        FakeExporter(),
    )

    with pytest.raises(ExportReviewNotFoundError):
        service.export_review(uuid4())
    with pytest.raises(ExportNotFoundError):
        service.get(uuid4())


@pytest.mark.parametrize("status", [ReviewStatus.PENDING, ReviewStatus.REJECTED])
def test_nonapproved_review_cannot_be_exported(status: ReviewStatus) -> None:
    service, stored_review, exporter = configured_service(status)

    with pytest.raises(ReviewNotApprovedForExportError):
        service.export_review(stored_review.review_id)
    assert exporter.exports == []


def test_approved_review_exports_persisted_snapshot_without_regeneration() -> None:
    service, stored_review, exporter = configured_service(ReviewStatus.APPROVED)

    exported = service.export_review(stored_review.review_id)

    assert exported.package_snapshot == stored_review.package_snapshot
    assert exported.lead_id == stored_review.lead_id
    assert exported.exported_at <= datetime.now(UTC)
    assert exporter.exports == [exported]
    assert service.get(exported.export_id) == exported


def test_repeated_export_is_idempotent_and_skips_adapter() -> None:
    service, stored_review, exporter = configured_service(ReviewStatus.APPROVED)

    first = service.export_review(stored_review.review_id)
    second = service.export_review(stored_review.review_id)

    assert second == first
    assert len(exporter.exports) == 1


def test_adapter_failure_is_transport_independent() -> None:
    service, stored_review, _ = configured_service(
        ReviewStatus.APPROVED,
        exporter=FakeExporter(error=True),
    )

    with pytest.raises(ExportFailureError):
        service.export_review(stored_review.review_id)
