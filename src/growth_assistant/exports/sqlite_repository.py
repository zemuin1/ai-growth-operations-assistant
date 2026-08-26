import sqlite3
from pathlib import Path
from uuid import UUID

from growth_assistant.processing_package.models import LeadProcessingPackage

from .models import CRMExport


class SQLiteExportRepository:
    def __init__(self, database_path: str | Path) -> None:
        self._database_path = Path(database_path)
        self._database_path.parent.mkdir(parents=True, exist_ok=True)

    def save_if_review_approved(
        self,
        export: CRMExport,
        file_location: str,
    ) -> bool:
        with self._connect() as connection:
            self._create_table(connection)
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO crm_exports (
                    export_id,
                    review_id,
                    lead_id,
                    provider,
                    exported_at,
                    package_snapshot,
                    file_location,
                    status
                )
                SELECT ?, ?, ?, ?, ?, ?, ?, ?
                FROM processing_package_reviews
                WHERE review_id = ? AND status = 'approved'
                """,
                (
                    str(export.export_id),
                    str(export.review_id),
                    str(export.lead_id),
                    export.provider,
                    export.exported_at.isoformat(),
                    export.package_snapshot.model_dump_json(),
                    file_location,
                    export.status.value,
                    str(export.review_id),
                ),
            )
            return cursor.rowcount == 1

    def get(self, export_id: UUID) -> CRMExport | None:
        return self._get_by("export_id", export_id)

    def get_by_review(self, review_id: UUID) -> CRMExport | None:
        return self._get_by("review_id", review_id)

    def _get_by(self, column: str, identifier: UUID) -> CRMExport | None:
        if column not in {"export_id", "review_id"}:
            raise ValueError("unsupported export lookup")
        with self._connect() as connection:
            self._create_table(connection)
            row = connection.execute(
                f"""
                SELECT
                    export_id,
                    review_id,
                    lead_id,
                    provider,
                    exported_at,
                    status,
                    package_snapshot
                FROM crm_exports
                WHERE {column} = ?
                """,
                (str(identifier),),
            ).fetchone()
        if row is None:
            return None
        return CRMExport(
            export_id=row[0],
            review_id=row[1],
            lead_id=row[2],
            provider=row[3],
            exported_at=row[4],
            status=row[5],
            package_snapshot=LeadProcessingPackage.model_validate_json(row[6]),
        )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._database_path)

    @staticmethod
    def _create_table(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS crm_exports (
                export_id TEXT PRIMARY KEY,
                review_id TEXT NOT NULL UNIQUE,
                lead_id TEXT NOT NULL,
                provider TEXT NOT NULL,
                exported_at TEXT NOT NULL,
                package_snapshot TEXT NOT NULL,
                file_location TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status = 'exported')
            )
            """
        )
