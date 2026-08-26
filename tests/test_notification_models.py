from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from growth_assistant.notifications.models import (
    AgentNotification,
    NotificationChannel,
    NotificationStatus,
)


def valid_notification(export_id=None):  # type: ignore[no-untyped-def]
    return AgentNotification(
        notification_id=uuid4(),
        export_id=export_id or uuid4(),
        review_id=uuid4(),
        lead_id=uuid4(),
        channel=NotificationChannel.EMAIL,
        provider="local_email",
        recipient="agent@example.com",
        subject="Lead package ready",
        body="An approved lead package was exported.",
        created_at=datetime.now(UTC),
        status=NotificationStatus.SENT,
    )


def test_notification_accepts_complete_valid_model() -> None:
    notification = valid_notification()

    assert notification.status is NotificationStatus.SENT
    assert notification.channel is NotificationChannel.EMAIL


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"provider": "  "}, "nonblank"),
        ({"subject": ""}, "nonblank"),
        ({"recipient": "not-an-email"}, "email address"),
        ({"created_at": datetime.now(UTC).replace(tzinfo=None)}, "timezone-aware"),
    ],
)
def test_notification_rejects_invalid_values(
    changes: dict[str, object],
    message: str,
) -> None:
    values = valid_notification().model_dump()
    values.update(changes)

    with pytest.raises(ValidationError, match=message):
        AgentNotification.model_validate(values)


def test_sent_means_adapter_acceptance_not_external_delivery() -> None:
    assert "not external email delivery" in (NotificationStatus.__doc__ or "")
