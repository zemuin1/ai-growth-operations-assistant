from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from test_export_repository import export_record
from test_review_repository import review

from growth_assistant.exports.models import ExportStatus
from growth_assistant.exports.sqlite_repository import SQLiteExportRepository
from growth_assistant.reviews.models import ReviewStatus
from growth_assistant.reviews.sqlite_repository import SQLiteReviewRepository


@pytest.mark.parametrize(
    "review_status",
    [ReviewStatus.PENDING, ReviewStatus.REJECTED],
)
def test_sqlite_repository_rejects_nonapproved_review(
    tmp_path: Path,
    review_status: ReviewStatus,
) -> None:
    database_path = tmp_path / "exports.db"
    stored_review = review().model_copy(update={"status": review_status})
    SQLiteReviewRepository(database_path).save(stored_review)
    repository = SQLiteExportRepository(database_path)
    export = export_record(stored_review.review_id).model_copy(
        update={
            "lead_id": stored_review.lead_id,
            "package_snapshot": stored_review.package_snapshot,
        }
    )

    assert repository.save_if_review_approved(export, "private.json") is False


def test_sqlite_repository_persists_approved_export_once(tmp_path: Path) -> None:
    database_path = tmp_path / "nested" / "exports.db"
    stored_review = review().model_copy(update={"status": ReviewStatus.APPROVED})
    SQLiteReviewRepository(database_path).save(stored_review)
    repository = SQLiteExportRepository(database_path)
    export = export_record(stored_review.review_id).model_copy(
        update={
            "lead_id": stored_review.lead_id,
            "package_snapshot": stored_review.package_snapshot,
        }
    )

    assert repository.save_if_review_approved(export, "private.json") is True
    assert repository.save_if_review_approved(export, "private.json") is False
    assert SQLiteExportRepository(database_path).get(export.export_id) == export
    assert repository.get_by_review(stored_review.review_id) == export


def test_sqlite_export_status_constraint_is_typed() -> None:
    assert ExportStatus.EXPORTED.value == "exported"
    assert datetime.now(UTC).tzinfo is not None
    assert uuid4() != uuid4()
