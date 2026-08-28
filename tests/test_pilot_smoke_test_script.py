import copy
import io
from collections.abc import Mapping
from email.message import Message
from typing import Any, Self
from urllib.request import Request

import pytest

from scripts import pilot_smoke_test

LEAD_ID = "11111111-1111-4111-8111-111111111111"
REVIEW_ID = "22222222-2222-4222-8222-222222222222"
EXPORT_ID = "33333333-3333-4333-8333-333333333333"
NOTIFICATION_ID = "44444444-4444-4444-8444-444444444444"


def package_snapshot(action: str = "Generated action") -> dict[str, Any]:
    return {
        "lead": {"id": LEAD_ID, "first_name": "Jordan", "last_name": "Lee"},
        "analysis": {"priority": "high", "signals": ["tour"]},
        "relationship_brief": {"summary": "Townhouse buyer"},
        "outreach_drafts": {
            "email": {"subject": "Tour", "body": "Hello"},
            "sms": "Hello Jordan",
        },
        "follow_up_plan": {
            "next_best_action": action,
            "steps": ["Confirm availability", "Schedule tour"],
        },
    }


def review(
    *,
    status: str = "pending",
    action: str = "Generated action",
    notes: str | None = "Initial notes",
) -> dict[str, Any]:
    return {
        "review_id": REVIEW_ID,
        "lead_id": LEAD_ID,
        "status": status,
        "package_snapshot": package_snapshot(action),
        "reviewer_notes": notes,
        "created_at": "2026-08-28T12:00:00+00:00",
        "updated_at": "2026-08-28T12:01:00+00:00",
    }


def export() -> dict[str, Any]:
    return {
        "export_id": EXPORT_ID,
        "review_id": REVIEW_ID,
        "lead_id": LEAD_ID,
        "provider": "mock_crm",
        "exported_at": "2026-08-28T12:02:00+00:00",
        "status": "exported",
        "package_snapshot": package_snapshot(pilot_smoke_test.EDITED_NEXT_BEST_ACTION),
    }


def notification() -> dict[str, Any]:
    return {
        "notification_id": NOTIFICATION_ID,
        "export_id": EXPORT_ID,
        "review_id": REVIEW_ID,
        "lead_id": LEAD_ID,
        "channel": "email",
        "provider": "local_email",
        "recipient": "agent@example.com",
        "subject": "Jordan Lee follow-up",
        "body": f"Next action: {pilot_smoke_test.EDITED_NEXT_BEST_ACTION}",
        "created_at": "2026-08-28T12:03:00+00:00",
        "status": "sent",
    }


class StubClient:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, str, int, Mapping[str, Any] | None]] = []

    def request(
        self,
        method: str,
        path: str,
        *,
        expected_status: int,
        json_body: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.calls.append((method, path, expected_status, json_body))
        return self.responses.pop(0)


def continue_responses() -> list[dict[str, Any]]:
    edited_review = review(
        action=pilot_smoke_test.EDITED_NEXT_BEST_ACTION,
        notes=pilot_smoke_test.EDITED_REVIEWER_NOTES,
    )
    approved_review = copy.deepcopy(edited_review)
    approved_review["status"] = "approved"
    created_export = export()
    created_notification = notification()
    return [
        review(),
        edited_review,
        edited_review,
        approved_review,
        created_export,
        created_export,
        created_export,
        created_notification,
        created_notification,
        created_notification,
    ]


def test_create_review_phase_succeeds_and_requires_pending_export_conflict() -> None:
    client = StubClient(
        [
            {"status": "running"},
            {"id": LEAD_ID},
            review(),
            {"detail": "Review must be approved before export"},
        ]
    )

    result = pilot_smoke_test.create_review_phase(client)

    assert result == {"lead_id": LEAD_ID, "review_id": REVIEW_ID}
    assert client.calls[-1] == (
        "POST",
        f"/api/v1/processing-package-reviews/{REVIEW_ID}/exports",
        409,
        None,
    )


def test_create_review_phase_rejects_non_pending_review() -> None:
    client = StubClient(
        [{"status": "running"}, {"id": LEAD_ID}, review(status="approved")]
    )

    with pytest.raises(pilot_smoke_test.SmokeTestError, match="pending status"):
        pilot_smoke_test.create_review_phase(client)

    assert len(client.calls) == 3


def test_continue_phase_succeeds_and_patch_preserves_complete_snapshot() -> None:
    original = review()
    responses = continue_responses()
    responses[0] = original
    client = StubClient(responses)

    result = pilot_smoke_test.continue_phase(client, REVIEW_ID)

    assert result == {
        "review_id": REVIEW_ID,
        "export_id": EXPORT_ID,
        "notification_id": NOTIFICATION_ID,
    }
    patch_call = client.calls[1]
    assert patch_call[:3] == (
        "PATCH",
        f"/api/v1/processing-package-reviews/{REVIEW_ID}",
        200,
    )
    assert patch_call[3] == {
        "package_snapshot": package_snapshot(pilot_smoke_test.EDITED_NEXT_BEST_ACTION),
        "reviewer_notes": pilot_smoke_test.EDITED_REVIEWER_NOTES,
    }
    assert original == review()
    forbidden_paths = (
        "/analysis",
        "/relationship-brief",
        "/outreach-drafts",
        "/follow-up-plan",
        "/processing-package",
        f"/api/v1/leads/{LEAD_ID}/processing-package-reviews",
    )
    assert all(
        not any(path.endswith(forbidden) for forbidden in forbidden_paths)
        for _, path, _, _ in client.calls
    )


def test_continue_phase_detects_export_idempotency_failure() -> None:
    responses = continue_responses()
    responses[5] = {**export(), "export_id": LEAD_ID}
    client = StubClient(responses)

    with pytest.raises(pilot_smoke_test.SmokeTestError, match="export.*idempotent"):
        pilot_smoke_test.continue_phase(client, REVIEW_ID)


def test_continue_phase_detects_notification_idempotency_failure() -> None:
    responses = continue_responses()
    responses[8] = {**notification(), "notification_id": LEAD_ID}
    client = StubClient(responses)

    with pytest.raises(
        pilot_smoke_test.SmokeTestError, match="notification.*idempotent"
    ):
        pilot_smoke_test.continue_phase(client, REVIEW_ID)


def test_verify_phase_succeeds_with_get_only_requests() -> None:
    client = StubClient(
        [
            review(
                status="approved",
                action=pilot_smoke_test.EDITED_NEXT_BEST_ACTION,
                notes=pilot_smoke_test.EDITED_REVIEWER_NOTES,
            ),
            export(),
            notification(),
        ]
    )

    result = pilot_smoke_test.verify_phase(
        client, REVIEW_ID, EXPORT_ID, NOTIFICATION_ID
    )

    assert result["notification_id"] == NOTIFICATION_ID
    assert {method for method, _, _, _ in client.calls} == {"GET"}


def test_verify_phase_detects_incorrect_persisted_action() -> None:
    client = StubClient([review(status="approved"), export(), notification()])

    with pytest.raises(
        pilot_smoke_test.SmokeTestError, match="persisted next-best action"
    ):
        pilot_smoke_test.verify_phase(client, REVIEW_ID, EXPORT_ID, NOTIFICATION_ID)


class FakeResponse:
    def __init__(self, status: int, body: bytes = b"{}") -> None:
        self.status = status
        self._body = body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def test_parser_uses_default_timeout() -> None:
    args = pilot_smoke_test.build_parser().parse_args(["create-review"])

    assert args.timeout_seconds == 120


def test_parser_accepts_custom_timeout() -> None:
    args = pilot_smoke_test.build_parser().parse_args(
        ["--timeout-seconds", "45.5", "create-review"]
    )

    assert args.timeout_seconds == 45.5


@pytest.mark.parametrize("value", ["0", "-1", "not-a-number", "nan", "inf"])
def test_parser_rejects_invalid_timeout(value: str) -> None:
    with pytest.raises(SystemExit):
        pilot_smoke_test.build_parser().parse_args(
            ["--timeout-seconds", value, "create-review"]
        )


def test_http_client_passes_configured_timeout_to_opener() -> None:
    def opener(request: Request, timeout: float) -> FakeResponse:
        assert timeout == 75.5
        return FakeResponse(200)

    client = pilot_smoke_test.HttpClient(
        "http://example.test", timeout_seconds=75.5, opener=opener
    )

    assert client.request("GET", "/", expected_status=200) == {}


def test_http_client_reports_unexpected_status_without_dumping_body() -> None:
    def opener(request: Request, timeout: float) -> FakeResponse:
        assert timeout == 120
        return FakeResponse(500, b'{"secret":"must not appear"}')

    client = pilot_smoke_test.HttpClient("http://example.test", opener=opener)

    with pytest.raises(pilot_smoke_test.SmokeTestError) as raised:
        client.request("GET", "/api/v1/example", expected_status=200)

    assert str(raised.value) == ("GET /api/v1/example: expected HTTP 200, received 500")
    assert "secret" not in str(raised.value)


def test_http_client_accepts_expected_http_error_status() -> None:
    def opener(request: Request, timeout: int) -> FakeResponse:
        raise pilot_smoke_test.HTTPError(
            request.full_url,
            409,
            "Conflict",
            hdrs=Message(),
            fp=io.BytesIO(b'{"detail":"blocked"}'),
        )

    client = pilot_smoke_test.HttpClient("http://example.test", opener=opener)

    assert client.request("POST", "/exports", expected_status=409) == {
        "detail": "blocked"
    }
