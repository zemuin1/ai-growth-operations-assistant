from pathlib import Path
from uuid import uuid4

from test_export_repository import export_record
from test_notification_models import valid_notification
from test_review_repository import review

from growth_assistant.exports.sqlite_repository import SQLiteExportRepository
from growth_assistant.notifications.sqlite_repository import (
    SQLiteNotificationRepository,
)
from growth_assistant.reviews.models import ReviewStatus
from growth_assistant.reviews.sqlite_repository import SQLiteReviewRepository


def test_sqlite_repository_requires_successful_export(tmp_path: Path) -> None:
    database_path = tmp_path / "notifications.db"
    SQLiteExportRepository(database_path).get(uuid4())
    repository = SQLiteNotificationRepository(database_path)
    notification = valid_notification()

    assert repository.save_if_export_successful(notification) is False


def test_sqlite_repository_persists_one_notification_per_export(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "nested" / "notifications.db"
    stored_review = review().model_copy(update={"status": ReviewStatus.APPROVED})
    SQLiteReviewRepository(database_path).save(stored_review)
    export = export_record(stored_review.review_id).model_copy(
        update={
            "lead_id": stored_review.lead_id,
            "package_snapshot": stored_review.package_snapshot,
        }
    )
    assert SQLiteExportRepository(database_path).save_if_review_approved(
        export, "private.json"
    )
    repository = SQLiteNotificationRepository(database_path)
    first = valid_notification(export.export_id).model_copy(
        update={
            "review_id": export.review_id,
            "lead_id": export.lead_id,
        }
    )
    duplicate = valid_notification(export.export_id).model_copy(
        update={
            "review_id": export.review_id,
            "lead_id": export.lead_id,
        }
    )

    assert repository.save_if_export_successful(first) is True
    assert repository.save_if_export_successful(duplicate) is False
    assert (
        SQLiteNotificationRepository(database_path).get(first.notification_id) == first
    )
    assert repository.get_by_export(export.export_id) == first
