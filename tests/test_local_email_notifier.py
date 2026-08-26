import json
from pathlib import Path

import pytest
from test_notification_models import valid_notification

from growth_assistant.notifications.local_email_notifier import LocalEmailNotifier
from growth_assistant.notifications.models import NotificationChannel
from growth_assistant.notifications.notifier import AgentNotifierError


def test_local_notifier_records_deterministic_structured_json(tmp_path: Path) -> None:
    notifier = LocalEmailNotifier(tmp_path)
    notification = valid_notification()

    first = notifier.send(notification)
    file_location = tmp_path / "local_email" / f"{notification.notification_id}.json"
    first_content = file_location.read_text(encoding="utf-8")
    second = notifier.send(notification)

    assert first.channel is NotificationChannel.EMAIL
    assert first.provider == "local_email"
    assert second == first
    assert file_location.read_text(encoding="utf-8") == first_content
    assert json.loads(first_content) == notification.model_dump(mode="json")


def test_local_notifier_wraps_file_failure(tmp_path: Path) -> None:
    blocked_directory = tmp_path / "blocked"
    blocked_directory.write_text("not a directory", encoding="utf-8")

    with pytest.raises(AgentNotifierError):
        LocalEmailNotifier(blocked_directory).send(valid_notification())
