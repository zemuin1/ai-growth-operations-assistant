from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from test_export_api import app_client as export_app_client
from test_review_api import create_lead_and_review

from growth_assistant.main import create_app
from growth_assistant.notifications.models import NotificationChannel
from growth_assistant.notifications.notifier import AgentNotifierError


class FailingNotifier:
    channel = NotificationChannel.EMAIL
    provider = "private_email_provider"

    def send(self, notification):  # type: ignore[no-untyped-def]
        del notification
        raise AgentNotifierError("private file path and secret")


def exported_review(client: TestClient) -> dict[str, object]:
    _, review = create_lead_and_review(client)
    review_id = review["review_id"]
    client.post(f"/api/v1/processing-package-reviews/{review_id}/approve")
    return client.post(f"/api/v1/processing-package-reviews/{review_id}/exports").json()


def test_api_notifies_agent_idempotently_and_retrieves_persisted_record(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "growth.db"
    with export_app_client(database_path, tmp_path / "exports") as unconfigured_client:
        export = exported_review(unconfigured_client)

    with TestClient(
        create_app(
            database_path,
            agent_notification_recipient="agent@example.com",
            notification_directory=tmp_path / "notifications",
        )
    ) as client:
        first = client.post(f"/api/v1/exports/{export['export_id']}/notifications")
        repeated = client.post(f"/api/v1/exports/{export['export_id']}/notifications")
        retrieved = client.get(
            f"/api/v1/notifications/{first.json()['notification_id']}"
        )

    assert first.status_code == 200
    assert first.json()["recipient"] == "agent@example.com"
    assert first.json()["status"] == "sent"
    assert repeated.json() == first.json()
    assert retrieved.json() == first.json()
    assert "file_location" not in first.text

    with TestClient(
        create_app(
            database_path,
            agent_notification_recipient="agent@example.com",
            notification_directory=tmp_path / "notifications",
        )
    ) as recreated_client:
        persisted = recreated_client.get(
            f"/api/v1/notifications/{first.json()['notification_id']}"
        )
    assert persisted.json() == first.json()


def test_api_maps_missing_configuration_and_adapter_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("AGENT_NOTIFICATION_RECIPIENT", raising=False)
    database_path = tmp_path / "growth.db"
    with export_app_client(database_path, tmp_path / "exports") as client:
        export = exported_review(client)

    with TestClient(create_app(database_path)) as unconfigured:
        response = unconfigured.post(
            f"/api/v1/exports/{export['export_id']}/notifications"
        )
    assert response.status_code == 500
    assert response.json() == {"detail": "Agent notification is not configured"}

    with TestClient(
        create_app(
            database_path,
            agent_notification_recipient="agent@example.com",
            notifier=FailingNotifier(),
        )
    ) as failing:
        response = failing.post(f"/api/v1/exports/{export['export_id']}/notifications")
    assert response.status_code == 502
    assert response.json() == {
        "detail": "Agent notification is temporarily unavailable"
    }
    assert "private" not in response.text


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/v1/exports/not-a-uuid/notifications"),
        ("get", "/api/v1/notifications/not-a-uuid"),
    ],
)
def test_api_uuid_and_not_found_conventions(
    tmp_path: Path,
    method: str,
    path: str,
) -> None:
    with TestClient(
        create_app(
            tmp_path / "growth.db",
            agent_notification_recipient="agent@example.com",
        )
    ) as client:
        malformed = client.request(method, path)
        missing_export = client.post(f"/api/v1/exports/{uuid4()}/notifications")
        missing_notification = client.get(f"/api/v1/notifications/{uuid4()}")

    assert malformed.status_code == 422
    assert missing_export.status_code == 404
    assert missing_notification.status_code == 404
