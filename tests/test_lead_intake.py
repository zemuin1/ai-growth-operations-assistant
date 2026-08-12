from collections.abc import Iterator
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from growth_assistant.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(tmp_path / "leads.db")) as test_client:
        yield test_client


def valid_lead_payload() -> dict[str, str]:
    return {
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.com",
        "phone": "+1 555 0100",
        "source": "Referral",
        "notes": "Interested in a townhouse.",
    }


def test_create_and_get_lead(client: TestClient) -> None:
    create_response = client.post("/api/v1/leads", json=valid_lead_payload())

    assert create_response.status_code == 201
    created_lead = create_response.json()
    UUID(created_lead["id"])
    assert created_lead == {
        "id": created_lead["id"],
        **valid_lead_payload(),
    }

    get_response = client.get(f"/api/v1/leads/{created_lead['id']}")

    assert get_response.status_code == 200
    assert get_response.json() == created_lead


def test_create_lead_trims_strings_without_changing_name_capitalization(
    client: TestClient,
) -> None:
    payload = valid_lead_payload()
    payload.update(
        {
            "first_name": "  aDa  ",
            "last_name": "  loVELace  ",
            "email": "  ada@example.com  ",
            "phone": "  +1 555 0100  ",
            "source": "  Web Form  ",
            "notes": "  Ready to talk.  ",
        }
    )

    response = client.post("/api/v1/leads", json=payload)

    assert response.status_code == 201
    assert response.json() | {"id": None} == {
        "id": None,
        "first_name": "aDa",
        "last_name": "loVELace",
        "email": "ada@example.com",
        "phone": "+1 555 0100",
        "source": "Web Form",
        "notes": "Ready to talk.",
    }


@pytest.mark.parametrize("field", ["first_name", "last_name", "notes"])
def test_create_lead_rejects_blank_required_fields(
    client: TestClient,
    field: str,
) -> None:
    payload = valid_lead_payload()
    payload[field] = "   "

    response = client.post("/api/v1/leads", json=payload)

    assert response.status_code == 422


def test_create_lead_requires_email_or_phone(client: TestClient) -> None:
    payload = valid_lead_payload()
    payload["email"] = None  # type: ignore[assignment]
    payload["phone"] = "   "

    response = client.post("/api/v1/leads", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == (
        "Value error, At least one of email or phone is required"
    )


def test_create_lead_accepts_email_without_phone(client: TestClient) -> None:
    payload = valid_lead_payload()
    payload.pop("phone")

    response = client.post("/api/v1/leads", json=payload)

    assert response.status_code == 201
    assert response.json()["phone"] is None


def test_create_lead_accepts_phone_without_email(client: TestClient) -> None:
    payload = valid_lead_payload()
    payload.pop("email")

    response = client.post("/api/v1/leads", json=payload)

    assert response.status_code == 201
    assert response.json()["email"] is None


def test_create_lead_rejects_unknown_fields(client: TestClient) -> None:
    payload = valid_lead_payload()
    payload["unexpected"] = "value"

    response = client.post("/api/v1/leads", json=payload)

    assert response.status_code == 422


def test_get_missing_valid_uuid_returns_not_found(client: TestClient) -> None:
    response = client.get(f"/api/v1/leads/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Lead not found"}


def test_get_malformed_uuid_returns_unprocessable_entity(client: TestClient) -> None:
    response = client.get("/api/v1/leads/not-a-uuid")

    assert response.status_code == 422
