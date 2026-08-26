from uuid import uuid4

from test_notification_models import valid_notification

from growth_assistant.notifications.repository import (
    InMemoryNotificationRepository,
    NotificationRepository,
)


def test_in_memory_repository_saves_successful_export_once() -> None:
    export_id = uuid4()
    repository: NotificationRepository = InMemoryNotificationRepository({export_id})
    first = valid_notification(export_id)
    duplicate = valid_notification(export_id)

    assert repository.save_if_export_successful(first) is True
    assert repository.save_if_export_successful(duplicate) is False
    assert repository.get(first.notification_id) == first
    assert repository.get_by_export(export_id) == first


def test_in_memory_repository_rejects_missing_export() -> None:
    repository = InMemoryNotificationRepository()
    notification = valid_notification()

    assert repository.save_if_export_successful(notification) is False
    assert repository.get(notification.notification_id) is None
