import sqlite3
from pathlib import Path
from uuid import UUID

from .models import LeadResponse


class SQLiteLeadRepository:
    def __init__(self, database_path: str | Path) -> None:
        self._database_path = Path(database_path)
        self._database_path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, lead: LeadResponse) -> LeadResponse:
        with self._connect() as connection:
            self._create_table(connection)
            connection.execute(
                """
                INSERT OR REPLACE INTO leads (
                    id,
                    first_name,
                    last_name,
                    email,
                    phone,
                    source,
                    notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(lead.id),
                    lead.first_name,
                    lead.last_name,
                    lead.email,
                    lead.phone,
                    lead.source,
                    lead.notes,
                ),
            )

        return lead

    def get(self, lead_id: UUID) -> LeadResponse | None:
        with self._connect() as connection:
            self._create_table(connection)
            row = connection.execute(
                """
                SELECT id, first_name, last_name, email, phone, source, notes
                FROM leads
                WHERE id = ?
                """,
                (str(lead_id),),
            ).fetchone()

        if row is None:
            return None

        return LeadResponse(
            id=row[0],
            first_name=row[1],
            last_name=row[2],
            email=row[3],
            phone=row[4],
            source=row[5],
            notes=row[6],
        )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._database_path)

    @staticmethod
    def _create_table(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id TEXT PRIMARY KEY,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                source TEXT,
                notes TEXT NOT NULL
            )
            """
        )
