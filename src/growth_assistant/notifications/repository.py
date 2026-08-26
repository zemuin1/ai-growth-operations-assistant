from typing import Protocol
from uuid import UUID

from .models import AgentNotification


class NotificationRepository(Protocol):
    def save_if_export_successful(self, notification: AgentNotification) -> bool: ...

    def get(self, notification_id: UUID) -> AgentNotification | None: ...

    def get_by_export(self, export_id: UUID) -> AgentNotification | None: ...


class InMemoryNotificationRepository:
    def __init__(self, successful_export_ids: set[UUID] | None = None) -> None:
        self._successful_export_ids = successful_export_ids or set()
        self._notifications: dict[UUID, AgentNotification] = {}
        self._notifications_by_export: dict[UUID, UUID] = {}

    def save_if_export_successful(self, notification: AgentNotification) -> bool:
        if notification.export_id not in self._successful_export_ids:
            return False
        if notification.export_id in self._notifications_by_export:
            return False
        stored = notification.model_copy(deep=True)
        self._notifications[notification.notification_id] = stored
        self._notifications_by_export[notification.export_id] = (
            notification.notification_id
        )
        return True

    def get(self, notification_id: UUID) -> AgentNotification | None:
        notification = self._notifications.get(notification_id)
        return notification.model_copy(deep=True) if notification is not None else None

    def get_by_export(self, export_id: UUID) -> AgentNotification | None:
        notification_id = self._notifications_by_export.get(export_id)
        return self.get(notification_id) if notification_id is not None else None
