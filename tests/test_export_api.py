from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from test_review_api import (
    FakeAnalyzer,
    FakeBriefGenerator,
    FakeDraftsGenerator,
    FakePlanGenerator,
    create_lead_and_review,
)

from growth_assistant.exports.exporter import CRMExporterError
from growth_assistant.main import create_app


class FailingExporter:
    provider = "mock_crm"

    def export(self, export):  # type: ignore[no-untyped-def]
        del export
        raise CRMExporterError("private provider path and secret")


def app_client(
    database_path: Path,
    export_directory: Path,
    *,
    analyzer: FakeAnalyzer | None = None,
    crm_exporter=None,  # type: ignore[no-untyped-def]
) -> TestClient:
    return TestClient(
        create_app(
            database_path,
            analyzer=analyzer or FakeAnalyzer(),
            relationship_brief_generator=FakeBriefGenerator(),
            outreach_drafts_generator=FakeDraftsGenerator(),
            follow_up_plan_generator=FakePlanGenerator(),
            export_directory=export_directory,
            crm_exporter=crm_exporter,
        )
    )


def test_api_exports_approved_review_and_retrieves_persisted_export(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "growth.db"
    export_directory = tmp_path / "exports"
    analyzer = FakeAnalyzer()
    with app_client(database_path, export_directory, analyzer=analyzer) as client:
        _, review = create_lead_and_review(client)
        review_id = review["review_id"]
        client.post(f"/api/v1/processing-package-reviews/{review_id}/approve")

        first = client.post(f"/api/v1/processing-package-reviews/{review_id}/exports")
        repeated = client.post(
            f"/api/v1/processing-package-reviews/{review_id}/exports"
        )
        retrieved = client.get(f"/api/v1/exports/{first.json()['export_id']}")

    assert first.status_code == 200
    assert first.json()["provider"] == "mock_crm"
    assert first.json()["status"] == "exported"
    assert first.json()["package_snapshot"] == review["package_snapshot"]
    assert "file_location" not in first.json()
    assert repeated.json() == first.json()
    assert retrieved.json() == first.json()
    assert len(analyzer.requests) == 1
    assert len(list((export_directory / "mock_crm").glob("*.json"))) == 1

    with app_client(database_path, export_directory) as recreated_client:
        persisted = recreated_client.get(f"/api/v1/exports/{first.json()['export_id']}")
    assert persisted.json() == first.json()


@pytest.mark.parametrize("action", [None, "reject"])
def test_api_rejects_nonapproved_review(
    tmp_path: Path,
    action: str | None,
) -> None:
    with app_client(tmp_path / "growth.db", tmp_path / "exports") as client:
        _, review = create_lead_and_review(client)
        if action is not None:
            client.post(
                f"/api/v1/processing-package-reviews/{review['review_id']}/{action}"
            )
        response = client.post(
            f"/api/v1/processing-package-reviews/{review['review_id']}/exports"
        )

    assert response.status_code == 409
    assert response.json() == {"detail": "Review must be approved before export"}


def test_api_returns_not_found_for_missing_review_and_export(tmp_path: Path) -> None:
    with app_client(tmp_path / "growth.db", tmp_path / "exports") as client:
        review_response = client.post(
            f"/api/v1/processing-package-reviews/{uuid4()}/exports"
        )
        export_response = client.get(f"/api/v1/exports/{uuid4()}")

    assert review_response.status_code == 404
    assert review_response.json() == {"detail": "Review not found"}
    assert export_response.status_code == 404
    assert export_response.json() == {"detail": "Export not found"}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/v1/processing-package-reviews/not-a-uuid/exports"),
        ("get", "/api/v1/exports/not-a-uuid"),
    ],
)
def test_api_returns_422_for_malformed_uuid(
    tmp_path: Path,
    method: str,
    path: str,
) -> None:
    with app_client(tmp_path / "growth.db", tmp_path / "exports") as client:
        response = client.request(method, path)

    assert response.status_code == 422


def test_api_adapter_failure_is_sanitized(tmp_path: Path) -> None:
    private_details = "private provider path and secret"
    with app_client(
        tmp_path / "growth.db",
        tmp_path / "exports",
        crm_exporter=FailingExporter(),
    ) as client:
        _, review = create_lead_and_review(client)
        client.post(f"/api/v1/processing-package-reviews/{review['review_id']}/approve")
        response = client.post(
            f"/api/v1/processing-package-reviews/{review['review_id']}/exports"
        )

    assert response.status_code == 502
    assert response.json() == {"detail": "CRM export is temporarily unavailable"}
    assert private_details not in response.text
