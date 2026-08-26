from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from .models import AgentNotification
from .service import (
    NotificationConfigurationError,
    NotificationDeliveryError,
    NotificationExportNotFoundError,
    NotificationNotFoundError,
    NotificationService,
)


def create_notification_router(service: NotificationService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/exports/{export_id}/notifications",
        response_model=AgentNotification,
    )
    def notify_agent(export_id: UUID) -> AgentNotification:
        try:
            return service.notify_for_export(export_id)
        except NotificationExportNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Export not found",
            ) from error
        except NotificationConfigurationError as error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Agent notification is not configured",
            ) from error
        except NotificationDeliveryError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Agent notification is temporarily unavailable",
            ) from error

    @router.get(
        "/notifications/{notification_id}",
        response_model=AgentNotification,
    )
    def get_notification(notification_id: UUID) -> AgentNotification:
        try:
            return service.get(notification_id)
        except NotificationNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found",
            ) from error

    return router
