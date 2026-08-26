from datetime import UTC, datetime
from uuid import uuid4

from test_review_models import package

from growth_assistant.exports.models import CRMExport, ExportStatus
from growth_assistant.exports.repository import (
    ExportRepository,
    InMemoryExportRepository,
)


def export_record(review_id=None):  # type: ignore[no-untyped-def]
    snapshot = package()
    return CRMExport(
        export_id=uuid4(),
        review_id=review_id or uuid4(),
        lead_id=snapshot.lead.id,
        provider="mock_crm",
        exported_at=datetime.now(UTC),
        status=ExportStatus.EXPORTED,
        package_snapshot=snapshot,
    )


def test_in_memory_repository_saves_only_approved_review_once() -> None:
    approved_review_id = uuid4()
    repository: ExportRepository = InMemoryExportRepository({approved_review_id})
    first = export_record(approved_review_id)
    duplicate = export_record(approved_review_id)

    assert repository.save_if_review_approved(first, "ignored.json") is True
    assert repository.save_if_review_approved(duplicate, "ignored.json") is False
    assert repository.get(first.export_id) == first
    assert repository.get_by_review(approved_review_id) == first


def test_in_memory_repository_rejects_nonapproved_review() -> None:
    repository = InMemoryExportRepository()
    export = export_record()

    assert repository.save_if_review_approved(export, "ignored.json") is False
    assert repository.get(export.export_id) is None
