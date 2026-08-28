"""HTTP-only smoke-test helper for the local pilot workflow."""

from __future__ import annotations

import argparse
import copy
import json
import math
import sys
from collections.abc import Callable, Mapping
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import UUID

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT_SECONDS = 120.0
EDITED_NEXT_BEST_ACTION = "Call Jordan to schedule a townhouse tour within two weeks."
EDITED_REVIEWER_NOTES = "Manual review complete; townhouse tour action confirmed."
SAMPLE_LEAD = {
    "first_name": "Jordan",
    "last_name": "Lee",
    "email": "jordan.lee@example.com",
    "phone": None,
    "source": "Open house",
    "notes": (
        "Looking for a three-bedroom townhouse near downtown. Wants to tour "
        "within two weeks and asked about properties under $650,000."
    ),
}


class SmokeTestError(RuntimeError):
    """A concise, user-facing smoke-test failure."""


class JsonClient(Protocol):
    def request(
        self,
        method: str,
        path: str,
        *,
        expected_status: int,
        json_body: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]: ...


class HttpClient:
    """Minimal JSON client whose only boundary is the public HTTP API."""

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        opener: Callable[..., Any] = urlopen,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._opener = opener

    def request(
        self,
        method: str,
        path: str,
        *,
        expected_status: int,
        json_body: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        data = None
        headers = {"Accept": "application/json"}
        if json_body is not None:
            data = json.dumps(json_body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = Request(
            f"{self.base_url}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with self._opener(request, timeout=self.timeout_seconds) as response:
                status = response.status
                raw_body = response.read()
        except HTTPError as error:
            if error.code == expected_status:
                status = error.code
                raw_body = error.read()
            else:
                raise SmokeTestError(
                    f"{method} {path}: expected HTTP {expected_status}, "
                    f"received {error.code}"
                ) from None
        except (URLError, TimeoutError, OSError):
            raise SmokeTestError(f"{method} {path}: HTTP request failed") from None

        if status != expected_status:
            raise SmokeTestError(
                f"{method} {path}: expected HTTP {expected_status}, received {status}"
            )
        if not raw_body:
            return {}
        try:
            payload = json.loads(raw_body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise SmokeTestError(f"{method} {path}: invalid JSON response") from None
        if not isinstance(payload, dict):
            raise SmokeTestError(f"{method} {path}: expected a JSON object")
        return payload


def require_string(payload: Mapping[str, Any], field: str, resource: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value:
        raise SmokeTestError(f"{resource}: missing or invalid {field}")
    return value


def require_uuid(payload: Mapping[str, Any], field: str, resource: str) -> str:
    value = require_string(payload, field, resource)
    try:
        UUID(value)
    except ValueError:
        raise SmokeTestError(f"{resource}: invalid {field}") from None
    return value


def require_snapshot(review: Mapping[str, Any]) -> dict[str, Any]:
    snapshot = review.get("package_snapshot")
    if not isinstance(snapshot, dict):
        raise SmokeTestError("review: missing or invalid package_snapshot")
    return snapshot


def snapshot_action(snapshot: Mapping[str, Any], resource: str) -> str:
    follow_up_plan = snapshot.get("follow_up_plan")
    if not isinstance(follow_up_plan, dict):
        raise SmokeTestError(f"{resource}: missing follow_up_plan")
    return require_string(follow_up_plan, "next_best_action", resource)


def create_review_phase(client: JsonClient) -> dict[str, str]:
    client.request("GET", "/", expected_status=200)
    lead = client.request(
        "POST", "/api/v1/leads", expected_status=201, json_body=SAMPLE_LEAD
    )
    lead_id = require_uuid(lead, "id", "lead")
    review = client.request(
        "POST",
        f"/api/v1/leads/{lead_id}/processing-package-reviews",
        expected_status=201,
        json_body={
            "reviewer_notes": "Confirm the recommended next action before approval."
        },
    )
    review_id = require_uuid(review, "review_id", "review")
    if review.get("status") != "pending":
        raise SmokeTestError("review: expected pending status")
    client.request(
        "POST",
        f"/api/v1/processing-package-reviews/{review_id}/exports",
        expected_status=409,
    )
    return {"lead_id": lead_id, "review_id": review_id}


def continue_phase(client: JsonClient, review_id: str) -> dict[str, str]:
    review_path = f"/api/v1/processing-package-reviews/{review_id}"
    review = client.request("GET", review_path, expected_status=200)
    edited_snapshot = copy.deepcopy(require_snapshot(review))
    follow_up_plan = edited_snapshot.get("follow_up_plan")
    if not isinstance(follow_up_plan, dict):
        raise SmokeTestError("review: missing follow_up_plan")
    follow_up_plan["next_best_action"] = EDITED_NEXT_BEST_ACTION

    client.request(
        "PATCH",
        review_path,
        expected_status=200,
        json_body={
            "package_snapshot": edited_snapshot,
            "reviewer_notes": EDITED_REVIEWER_NOTES,
        },
    )
    persisted_review = client.request("GET", review_path, expected_status=200)
    if require_snapshot(persisted_review) != edited_snapshot:
        raise SmokeTestError("review: edited package snapshot did not persist")
    if persisted_review.get("reviewer_notes") != EDITED_REVIEWER_NOTES:
        raise SmokeTestError("review: reviewer notes did not persist")

    approved = client.request("POST", f"{review_path}/approve", expected_status=200)
    if approved.get("status") != "approved":
        raise SmokeTestError("review: approval did not persist")
    if require_snapshot(approved) != edited_snapshot:
        raise SmokeTestError("review: approved snapshot does not contain the edit")

    export_path = f"{review_path}/exports"
    first_export = client.request("POST", export_path, expected_status=200)
    repeated_export = client.request("POST", export_path, expected_status=200)
    if repeated_export != first_export:
        raise SmokeTestError("export: repeated creation was not idempotent")
    export_id = require_uuid(first_export, "export_id", "export")
    retrieved_export = client.request(
        "GET", f"/api/v1/exports/{export_id}", expected_status=200
    )
    if retrieved_export != first_export:
        raise SmokeTestError("export: retrieved resource does not match creation")

    notification_path = f"/api/v1/exports/{export_id}/notifications"
    first_notification = client.request("POST", notification_path, expected_status=200)
    repeated_notification = client.request(
        "POST", notification_path, expected_status=200
    )
    if repeated_notification != first_notification:
        raise SmokeTestError("notification: repeated creation was not idempotent")
    notification_id = require_uuid(
        first_notification, "notification_id", "notification"
    )
    retrieved_notification = client.request(
        "GET",
        f"/api/v1/notifications/{notification_id}",
        expected_status=200,
    )
    if retrieved_notification != first_notification:
        raise SmokeTestError("notification: retrieved resource does not match creation")
    return {
        "review_id": review_id,
        "export_id": export_id,
        "notification_id": notification_id,
    }


def verify_phase(
    client: JsonClient,
    review_id: str,
    export_id: str,
    notification_id: str,
) -> dict[str, str]:
    review = client.request(
        "GET",
        f"/api/v1/processing-package-reviews/{review_id}",
        expected_status=200,
    )
    export = client.request("GET", f"/api/v1/exports/{export_id}", expected_status=200)
    notification = client.request(
        "GET",
        f"/api/v1/notifications/{notification_id}",
        expected_status=200,
    )

    if review.get("status") != "approved":
        raise SmokeTestError("review: expected approved status")
    if snapshot_action(require_snapshot(review), "review") != EDITED_NEXT_BEST_ACTION:
        raise SmokeTestError("review: persisted next-best action is incorrect")
    if export.get("review_id") != review_id:
        raise SmokeTestError("export: review_id does not match")
    if snapshot_action(require_snapshot(export), "export") != EDITED_NEXT_BEST_ACTION:
        raise SmokeTestError("export: persisted next-best action is incorrect")
    if notification.get("export_id") != export_id:
        raise SmokeTestError("notification: export_id does not match")
    if notification.get("review_id") != review_id:
        raise SmokeTestError("notification: review_id does not match")
    body = require_string(notification, "body", "notification")
    if EDITED_NEXT_BEST_ACTION not in body:
        raise SmokeTestError("notification: body does not contain edited action")
    return {
        "review_id": review_id,
        "export_id": export_id,
        "notification_id": notification_id,
    }


def uuid_argument(value: str) -> str:
    try:
        return str(UUID(value))
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a valid UUID") from error


def positive_number_argument(value: str) -> float:
    try:
        number = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive number") from error
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a positive number")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument(
        "--timeout-seconds",
        default=DEFAULT_TIMEOUT_SECONDS,
        type=positive_number_argument,
        help=f"HTTP request timeout in seconds (default: {DEFAULT_TIMEOUT_SECONDS:g})",
    )
    subparsers = parser.add_subparsers(dest="phase", required=True)
    subparsers.add_parser("create-review")

    continue_parser = subparsers.add_parser("continue")
    continue_parser.add_argument("--review-id", required=True, type=uuid_argument)

    verify_parser = subparsers.add_parser("verify")
    verify_parser.add_argument("--review-id", required=True, type=uuid_argument)
    verify_parser.add_argument("--export-id", required=True, type=uuid_argument)
    verify_parser.add_argument("--notification-id", required=True, type=uuid_argument)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    client = HttpClient(args.base_url, timeout_seconds=args.timeout_seconds)
    try:
        if args.phase == "create-review":
            identifiers = create_review_phase(client)
        elif args.phase == "continue":
            identifiers = continue_phase(client, args.review_id)
        else:
            identifiers = verify_phase(
                client, args.review_id, args.export_id, args.notification_id
            )
    except SmokeTestError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1

    print(f"PASS: {args.phase}")
    for name, value in identifiers.items():
        print(f"{name}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
