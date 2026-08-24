import sqlite3
from pathlib import Path
from typing import TypeAlias
from uuid import UUID

from growth_assistant.processing_package.models import LeadProcessingPackage

from .models import ProcessingPackageReview

ReviewValues: TypeAlias = tuple[str, str, str, str, str | None, str, str]


class SQLiteReviewRepository:
    def __init__(self, database_path: str | Path) -> None:
        self._database_path = Path(database_path)
        self._database_path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, review: ProcessingPackageReview) -> ProcessingPackageReview:
        with self._connect() as connection:
            self._create_table(connection)
            connection.execute(
                """
                INSERT INTO processing_package_reviews (
                    review_id,
                    lead_id,
                    status,
                    package_snapshot,
                    reviewer_notes,
                    created_at,
                    updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                self._review_values(review),
            )
        return review

    def get(self, review_id: UUID) -> ProcessingPackageReview | None:
        with self._connect() as connection:
            self._create_table(connection)
            row = connection.execute(
                """
                SELECT
                    review_id,
                    lead_id,
                    status,
                    package_snapshot,
                    reviewer_notes,
                    created_at,
                    updated_at
                FROM processing_package_reviews
                WHERE review_id = ?
                """,
                (str(review_id),),
            ).fetchone()

        if row is None:
            return None
        return ProcessingPackageReview(
            review_id=row[0],
            lead_id=row[1],
            status=row[2],
            package_snapshot=LeadProcessingPackage.model_validate_json(row[3]),
            reviewer_notes=row[4],
            created_at=row[5],
            updated_at=row[6],
        )

    def update_pending(self, review: ProcessingPackageReview) -> bool:
        with self._connect() as connection:
            self._create_table(connection)
            cursor = connection.execute(
                """
                UPDATE processing_package_reviews
                SET status = ?,
                    package_snapshot = ?,
                    reviewer_notes = ?,
                    updated_at = ?
                WHERE review_id = ? AND status = 'pending'
                """,
                (
                    review.status.value,
                    review.package_snapshot.model_dump_json(),
                    review.reviewer_notes,
                    review.updated_at.isoformat(),
                    str(review.review_id),
                ),
            )
            return cursor.rowcount == 1

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._database_path)

    @staticmethod
    def _review_values(review: ProcessingPackageReview) -> ReviewValues:
        return (
            str(review.review_id),
            str(review.lead_id),
            review.status.value,
            review.package_snapshot.model_dump_json(),
            review.reviewer_notes,
            review.created_at.isoformat(),
            review.updated_at.isoformat(),
        )

    @staticmethod
    def _create_table(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS processing_package_reviews (
                review_id TEXT PRIMARY KEY,
                lead_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('pending', 'approved', 'rejected')
                ),
                package_snapshot TEXT NOT NULL,
                reviewer_notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
