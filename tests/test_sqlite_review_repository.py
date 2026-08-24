import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from test_review_repository import review

from growth_assistant.reviews.models import ReviewStatus
from growth_assistant.reviews.repository import ReviewRepository
from growth_assistant.reviews.sqlite_repository import SQLiteReviewRepository


def test_sqlite_repository_persists_complete_typed_snapshot(tmp_path: Path) -> None:
    repository: ReviewRepository = SQLiteReviewRepository(tmp_path / "reviews.db")
    pending_review = review()

    repository.save(pending_review)
    restored = repository.get(pending_review.review_id)

    assert restored == pending_review
    assert restored is not None
    assert type(restored.package_snapshot) is type(pending_review.package_snapshot)


def test_review_survives_repository_recreation(tmp_path: Path) -> None:
    database_path = tmp_path / "nested" / "reviews.db"
    pending_review = review()
    SQLiteReviewRepository(database_path).save(pending_review)

    recreated_repository = SQLiteReviewRepository(database_path)

    assert recreated_repository.get(pending_review.review_id) == pending_review


def test_sqlite_conditional_update_keeps_finalized_review_immutable(
    tmp_path: Path,
) -> None:
    repository = SQLiteReviewRepository(tmp_path / "reviews.db")
    pending_review = repository.save(review())
    approved = pending_review.model_copy(update={"status": ReviewStatus.APPROVED})
    rejected = pending_review.model_copy(update={"status": ReviewStatus.REJECTED})

    assert repository.update_pending(approved) is True
    assert repository.update_pending(rejected) is False
    assert repository.get(pending_review.review_id) == approved


def test_sqlite_table_rejects_unknown_status(tmp_path: Path) -> None:
    database_path = tmp_path / "reviews.db"
    repository = SQLiteReviewRepository(database_path)
    pending_review = review()
    repository.save(pending_review)

    with (
        sqlite3.connect(database_path) as connection,
        pytest.raises(sqlite3.IntegrityError),
    ):
        connection.execute(
            "UPDATE processing_package_reviews SET status = ? WHERE review_id = ?",
            ("in_progress", str(pending_review.review_id)),
        )


def test_sqlite_repository_returns_none_for_missing_review(tmp_path: Path) -> None:
    repository = SQLiteReviewRepository(tmp_path / "reviews.db")

    assert repository.get(uuid4()) is None
