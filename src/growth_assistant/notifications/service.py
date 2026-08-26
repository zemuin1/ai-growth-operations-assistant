from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import EmailStr, TypeAdapter, ValidationError

from growth_assistant.exports.repository import ExportRepository

from .models import AgentNotification, NotificationStatus
from .notifier import AgentNotifier, AgentNotifierError
from .repository import NotificationRepository


class NotificationExportNotFoundError(Exception):
    def __init__(self, export_id: UUID) -> None:
        self.export_id = export_id
        super().__init__(f"Export not found: {export_id}")


class NotificationNotFoundError(Exception):
    def __init__(self, notification_id: UUID) -> None:
        self.notification_id = notification_id
        super().__init__(f"Notification not found: {notification_id}")


class NotificationConfigurationError(Exception):
    """Raised when agent notification configuration is missing or invalid."""


class NotificationDeliveryError(Exception):
    """Raised when an agent notification cannot be accepted and recorded."""


class NotificationService:
    def __init__(
        self,
        export_repository: ExportRepository,
        notification_repository: NotificationRepository,
        notifier: AgentNotifier,
        recipient: str | None,
    ) -> None:
        self._export_repository = export_repository
        self._notification_repository = notification_repository
        self._notifier = notifier
        self._recipient = recipient

    def notify_for_export(self, export_id: UUID) -> AgentNotification:
        export = self._export_repository.get(export_id)
        if export is None:
            raise NotificationExportNotFoundError(export_id)

        existing = self._notification_repository.get_by_export(export_id)
        if existing is not None:
            return existing

        recipient = self._configured_recipient()
        lead = export.package_snapshot.lead
        notification = AgentNotification(
            notification_id=uuid5(
                NAMESPACE_URL,
                f"growth-assistant-notification:{export_id}",
            ),
            export_id=export.export_id,
            review_id=export.review_id,
            lead_id=export.lead_id,
            channel=self._notifier.channel,
            provider=self._notifier.provider,
            recipient=recipient,
            subject=f"Lead package ready: {lead.first_name} {lead.last_name}",
            body=(
                f"Lead processing package for {lead.first_name} {lead.last_name} "
                "has been approved and exported.\n"
                f"Lead ID: {export.lead_id}\n"
                f"Review ID: {export.review_id}\n"
                f"Export ID: {export.export_id}\n"
                "Next best action: "
                f"{export.package_snapshot.follow_up_plan.next_best_action}"
            ),
            created_at=datetime.now(UTC),
            status=NotificationStatus.SENT,
        )
        try:
            receipt = self._notifier.send(notification)
        except AgentNotifierError as error:
            raise NotificationDeliveryError from error
        if (
            receipt.channel is not notification.channel
            or receipt.provider != notification.provider
        ):
            raise NotificationDeliveryError

        try:
            saved = self._notification_repository.save_if_export_successful(
                notification
            )
        except Exception as error:
            raise NotificationDeliveryError from error
        if saved:
            return notification

        existing = self._notification_repository.get_by_export(export_id)
        if existing is not None:
            return existing
        raise NotificationExportNotFoundError(export_id)

    def get(self, notification_id: UUID) -> AgentNotification:
        notification = self._notification_repository.get(notification_id)
        if notification is None:
            raise NotificationNotFoundError(notification_id)
        return notification

    def _configured_recipient(self) -> EmailStr:
        if self._recipient is None:
            raise NotificationConfigurationError
        try:
            return TypeAdapter(EmailStr).validate_python(self._recipient)
        except ValidationError as error:
            raise NotificationConfigurationError from error
