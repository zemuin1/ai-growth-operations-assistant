from pathlib import Path
from uuid import uuid4

import pytest
from test_export_repository import export_record

from growth_assistant.exports.repository import InMemoryExportRepository
from growth_assistant.notifications.models import NotificationChannel
from growth_assistant.notifications.notifier import (
    AgentNotifierError,
    NotificationReceipt,
)
from growth_assistant.notifications.repository import InMemoryNotificationRepository
from growth_assistant.notifications.service import (
    NotificationConfigurationError,
    NotificationDeliveryError,
    NotificationExportNotFoundError,
    NotificationNotFoundError,
    NotificationService,
)


class FakeNotifier:
    channel = NotificationChannel.EMAIL
    provider = "fake_email"

    def __init__(self, error: bool = False) -> None:
        self.error = error
        self.notifications = []  # type: ignore[var-annotated]

    def send(self, notification):  # type: ignore[no-untyped-def]
        self.notifications.append(notification)
        if self.error:
            raise AgentNotifierError("private provider details")
        return NotificationReceipt(self.channel, self.provider)


def configured_service(
    *,
    recipient: str | None = "agent@example.com",
    notifier=None,  # type: ignore[no-untyped-def]
):  # type: ignore[no-untyped-def]
    export = export_record()
    exports = InMemoryExportRepository({export.review_id})
    assert exports.save_if_review_approved(export, str(Path("private.json")))
    notifications = InMemoryNotificationRepository({export.export_id})
    fake = notifier or FakeNotifier()
    return NotificationService(exports, notifications, fake, recipient), export, fake


def test_notification_uses_persisted_export_snapshot_and_is_idempotent() -> None:
    service, export, notifier = configured_service()

    first = service.notify_for_export(export.export_id)
    second = service.notify_for_export(export.export_id)

    assert second == first
    assert first.review_id == export.review_id
    assert first.lead_id == export.lead_id
    assert export.package_snapshot.lead.first_name in first.subject
    assert export.package_snapshot.follow_up_plan.next_best_action in first.body
    assert len(notifier.notifications) == 1
    assert service.get(first.notification_id) == first


def test_missing_export_and_notification_fail() -> None:
    service, _, _ = configured_service()

    with pytest.raises(NotificationExportNotFoundError):
        service.notify_for_export(uuid4())
    with pytest.raises(NotificationNotFoundError):
        service.get(uuid4())


@pytest.mark.parametrize("recipient", [None, "not-an-email"])
def test_missing_or_invalid_recipient_is_configuration_error(
    recipient: str | None,
) -> None:
    service, export, notifier = configured_service(recipient=recipient)

    with pytest.raises(NotificationConfigurationError):
        service.notify_for_export(export.export_id)
    assert notifier.notifications == []


def test_adapter_failure_is_transport_independent() -> None:
    service, export, _ = configured_service(notifier=FakeNotifier(error=True))

    with pytest.raises(NotificationDeliveryError):
        service.notify_for_export(export.export_id)
