import json
from pathlib import Path

from .models import AgentNotification, NotificationChannel
from .notifier import AgentNotifierError, NotificationReceipt


class LocalEmailNotifier:
    """Records email-style notifications locally without external delivery."""

    channel = NotificationChannel.EMAIL
    provider = "local_email"

    def __init__(self, notification_directory: str | Path) -> None:
        self._notification_directory = Path(notification_directory)

    def send(self, notification: AgentNotification) -> NotificationReceipt:
        destination = self._notification_directory / self.provider
        file_location = destination / f"{notification.notification_id}.json"
        temporary_location = destination / f".{notification.notification_id}.tmp"
        try:
            destination.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(
                notification.model_dump(mode="json"),
                indent=2,
                sort_keys=True,
            )
            temporary_location.write_text(f"{payload}\n", encoding="utf-8")
            temporary_location.replace(file_location)
        except (OSError, TypeError, ValueError) as error:
            raise AgentNotifierError from error
        return NotificationReceipt(channel=self.channel, provider=self.provider)
