import sqlite3
from pathlib import Path
from uuid import UUID

from .models import AgentNotification


class SQLiteNotificationRepository:
    def __init__(self, database_path: str | Path) -> None:
        self._database_path = Path(database_path)
        self._database_path.parent.mkdir(parents=True, exist_ok=True)

    def save_if_export_successful(self, notification: AgentNotification) -> bool:
        with self._connect() as connection:
            self._create_table(connection)
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO agent_notifications (
                    notification_id,
                    export_id,
                    review_id,
                    lead_id,
                    channel,
                    provider,
                    recipient,
                    subject,
                    body,
                    created_at,
                    status
                )
                SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                FROM crm_exports
                WHERE export_id = ? AND status = 'exported'
                """,
                (
                    str(notification.notification_id),
                    str(notification.export_id),
                    str(notification.review_id),
                    str(notification.lead_id),
                    notification.channel.value,
                    notification.provider,
                    str(notification.recipient),
                    notification.subject,
                    notification.body,
                    notification.created_at.isoformat(),
                    notification.status.value,
                    str(notification.export_id),
                ),
            )
            return cursor.rowcount == 1

    def get(self, notification_id: UUID) -> AgentNotification | None:
        return self._get_by("notification_id", notification_id)

    def get_by_export(self, export_id: UUID) -> AgentNotification | None:
        return self._get_by("export_id", export_id)

    def _get_by(self, column: str, identifier: UUID) -> AgentNotification | None:
        if column not in {"notification_id", "export_id"}:
            raise ValueError("unsupported notification lookup")
        with self._connect() as connection:
            self._create_table(connection)
            row = connection.execute(
                f"""
                SELECT
                    notification_id,
                    export_id,
                    review_id,
                    lead_id,
                    channel,
                    provider,
                    recipient,
                    subject,
                    body,
                    created_at,
                    status
                FROM agent_notifications
                WHERE {column} = ?
                """,
                (str(identifier),),
            ).fetchone()
        if row is None:
            return None
        return AgentNotification(
            notification_id=row[0],
            export_id=row[1],
            review_id=row[2],
            lead_id=row[3],
            channel=row[4],
            provider=row[5],
            recipient=row[6],
            subject=row[7],
            body=row[8],
            created_at=row[9],
            status=row[10],
        )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._database_path)

    @staticmethod
    def _create_table(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_notifications (
                notification_id TEXT PRIMARY KEY,
                export_id TEXT NOT NULL UNIQUE,
                review_id TEXT NOT NULL,
                lead_id TEXT NOT NULL,
                channel TEXT NOT NULL CHECK (channel = 'email'),
                provider TEXT NOT NULL,
                recipient TEXT NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status = 'sent')
            )
            """
        )
