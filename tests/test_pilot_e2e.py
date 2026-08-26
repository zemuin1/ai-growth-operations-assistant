import copy
from pathlib import Path

from fastapi.testclient import TestClient
from test_review_api import (
    FakeAnalyzer,
    FakeBriefGenerator,
    FakeDraftsGenerator,
    FakePlanGenerator,
    lead_payload,
)

from growth_assistant.exports.exporter import ExportReceipt
from growth_assistant.main import create_app
from growth_assistant.notifications.models import NotificationChannel
from growth_assistant.notifications.notifier import NotificationReceipt


class CountingBriefGenerator(FakeBriefGenerator):
    def __init__(self) -> None:
        self.calls = 0

    def generate(self, request):  # type: ignore[no-untyped-def]
        self.calls += 1
        return super().generate(request)


class CountingDraftsGenerator(FakeDraftsGenerator):
    """Generates lead-facing drafts but never sends lead-facing communication."""

    def __init__(self) -> None:
        self.calls = 0

    def generate(self, request):  # type: ignore[no-untyped-def]
        self.calls += 1
        return super().generate(request)


class CountingPlanGenerator(FakePlanGenerator):
    def __init__(self) -> None:
        self.calls = 0

    def generate(self, request):  # type: ignore[no-untyped-def]
        self.calls += 1
        return super().generate(request)


class RecordingCRMExporter:
    provider = "recording_crm"

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.exports = []  # type: ignore[var-annotated]

    def export(self, export):  # type: ignore[no-untyped-def]
        self.exports.append(export)
        return ExportReceipt(self.provider, self.directory / f"{export.export_id}.json")


class RecordingAgentNotifier:
    channel = NotificationChannel.EMAIL
    provider = "recording_email"

    def __init__(self) -> None:
        self.notifications = []  # type: ignore[var-annotated]

    def send(self, notification):  # type: ignore[no-untyped-def]
        self.notifications.append(notification)
        return NotificationReceipt(self.channel, self.provider)


def generator_counts(
    analyzer: FakeAnalyzer,
    brief: CountingBriefGenerator,
    drafts: CountingDraftsGenerator,
    plan: CountingPlanGenerator,
) -> tuple[int, int, int, int]:
    return len(analyzer.requests), brief.calls, drafts.calls, plan.calls


def test_complete_pilot_workflow_is_persisted_idempotent_and_network_free(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "pilot.db"
    configured_recipient = "agent@example.com"
    analyzer = FakeAnalyzer()
    brief = CountingBriefGenerator()
    drafts = CountingDraftsGenerator()
    plan = CountingPlanGenerator()
    crm_exporter = RecordingCRMExporter(tmp_path / "exports")
    notifier = RecordingAgentNotifier()
    with TestClient(
        create_app(
            database_path,
            analyzer=analyzer,
            relationship_brief_generator=brief,
            outreach_drafts_generator=drafts,
            follow_up_plan_generator=plan,
            crm_exporter=crm_exporter,
            notifier=notifier,
            agent_notification_recipient=configured_recipient,
        )
    ) as client:
        lead_response = client.post("/api/v1/leads", json=lead_payload())
        lead = lead_response.json()
        review_response = client.post(
            f"/api/v1/leads/{lead['id']}/processing-package-reviews",
            json={"reviewer_notes": "Check the initial recommendation."},
        )
        created_review = review_response.json()
        review_id = created_review["review_id"]
        assert generator_counts(analyzer, brief, drafts, plan) == (1, 1, 1, 1)

        edited_snapshot = copy.deepcopy(created_review["package_snapshot"])
        edited_snapshot["follow_up_plan"]["next_best_action"] = (
            "Call Ada about the approved townhouse plan."
        )
        edit_response = client.patch(
            f"/api/v1/processing-package-reviews/{review_id}",
            json={
                "package_snapshot": edited_snapshot,
                "reviewer_notes": "Approved recommendation verified.",
            },
        )
        assert generator_counts(analyzer, brief, drafts, plan) == (1, 1, 1, 1)

        approve_response = client.post(
            f"/api/v1/processing-package-reviews/{review_id}/approve"
        )
        assert generator_counts(analyzer, brief, drafts, plan) == (1, 1, 1, 1)

        first_export = client.post(
            f"/api/v1/processing-package-reviews/{review_id}/exports"
        )
        repeated_export = client.post(
            f"/api/v1/processing-package-reviews/{review_id}/exports"
        )
        export = first_export.json()
        assert generator_counts(analyzer, brief, drafts, plan) == (1, 1, 1, 1)

        first_notification = client.post(
            f"/api/v1/exports/{export['export_id']}/notifications"
        )
        repeated_notification = client.post(
            f"/api/v1/exports/{export['export_id']}/notifications"
        )
        notification = first_notification.json()
        assert generator_counts(analyzer, brief, drafts, plan) == (1, 1, 1, 1)

        retrieved_review = client.get(f"/api/v1/processing-package-reviews/{review_id}")
        retrieved_export = client.get(f"/api/v1/exports/{export['export_id']}")
        retrieved_notification = client.get(
            f"/api/v1/notifications/{notification['notification_id']}"
        )

        for action in (None, "reject"):
            other_review = client.post(
                f"/api/v1/leads/{lead['id']}/processing-package-reviews"
            ).json()
            if action is not None:
                client.post(
                    "/api/v1/processing-package-reviews/"
                    f"{other_review['review_id']}/{action}"
                )
            blocked = client.post(
                "/api/v1/processing-package-reviews/"
                f"{other_review['review_id']}/exports"
            )
            assert blocked.status_code == 409
        assert generator_counts(analyzer, brief, drafts, plan) == (3, 3, 3, 3)

    assert lead_response.status_code == 201
    assert review_response.status_code == 201
    assert edit_response.status_code == 200
    assert approve_response.status_code == 200
    assert approve_response.json()["package_snapshot"] == edited_snapshot
    assert first_export.status_code == 200
    assert repeated_export.json() == export
    assert len(crm_exporter.exports) == 1
    assert export["package_snapshot"] == edited_snapshot
    assert first_notification.status_code == 200
    assert repeated_notification.json() == notification
    assert len(notifier.notifications) == 1
    assert notification["recipient"] == configured_recipient
    assert notification["recipient"] not in {lead["email"], lead.get("phone")}
    assert edited_snapshot["lead"]["first_name"] in notification["subject"]
    assert edited_snapshot["follow_up_plan"]["next_best_action"] in notification["body"]
    assert retrieved_review.json() == approve_response.json()
    assert retrieved_export.json() == export
    assert retrieved_notification.json() == notification
    assert drafts.calls == 3
    assert len(notifier.notifications) == 1

    with TestClient(
        create_app(
            database_path,
            agent_notification_recipient=configured_recipient,
        )
    ) as recreated_client:
        persisted_review = recreated_client.get(
            f"/api/v1/processing-package-reviews/{review_id}"
        )
        persisted_export = recreated_client.get(
            f"/api/v1/exports/{export['export_id']}"
        )
        persisted_notification = recreated_client.get(
            f"/api/v1/notifications/{notification['notification_id']}"
        )

    assert persisted_review.json() == approve_response.json()
    assert persisted_export.json() == export
    assert persisted_notification.json() == notification
