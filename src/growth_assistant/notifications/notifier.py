from dataclasses import dataclass
from typing import Protocol

from .models import AgentNotification, NotificationChannel


class AgentNotifierError(Exception):
    """Raised when a notification adapter cannot accept a notification."""


@dataclass(frozen=True)
class NotificationReceipt:
    channel: NotificationChannel
    provider: str


class AgentNotifier(Protocol):
    channel: NotificationChannel
    provider: str

    def send(self, notification: AgentNotification) -> NotificationReceipt: ...
