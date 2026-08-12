import sqlite3
from pathlib import Path
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import LeadRepository
from growth_assistant.leads.sqlite_repository import SQLiteLeadRepository
from growth_assistant.main import create_app


def test_sqlite_repository_saves_and_gets_all_lead_fields(tmp_path: Path) -> None:
    database_path = tmp_path / "leads.db"
    repository: LeadRepository = SQLiteLeadRepository(database_path)
    lead_id = UUID("f9e7f029-69e5-49cf-a692-4dcd3617b915")
    lead = LeadResponse(
        id=lead_id,
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        phone="+1 555 0100",
        source="Referral",
        notes="Interested in a townhouse.",
    )

    saved_lead = repository.save(lead)

    assert saved_lead == lead
    assert repository.get(lead_id) == lead
    with sqlite3.connect(database_path) as connection:
        stored_id = connection.execute(
            "SELECT id FROM leads WHERE id = ?",
            (str(lead_id),),
        ).fetchone()
    assert stored_id == (str(lead_id),)


def test_sqlite_repository_preserves_nullable_fields(tmp_path: Path) -> None:
    repository = SQLiteLeadRepository(tmp_path / "leads.db")
    lead = LeadResponse(
        id=uuid4(),
        first_name="Ada",
        last_name="Lovelace",
        email=None,
        phone="+1 555 0100",
        source=None,
        notes="Interested in a townhouse.",
    )

    repository.save(lead)

    assert repository.get(lead.id) == lead


def test_sqlite_repository_returns_none_for_missing_lead(tmp_path: Path) -> None:
    repository = SQLiteLeadRepository(tmp_path / "leads.db")

    assert repository.get(uuid4()) is None


def test_sqlite_repository_persists_across_repository_instances(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "nested" / "leads.db"
    lead = LeadResponse(
        id=uuid4(),
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        phone=None,
        source="Referral",
        notes="Interested in a townhouse.",
    )
    first_repository = SQLiteLeadRepository(database_path)
    first_repository.save(lead)

    recreated_repository = SQLiteLeadRepository(database_path)

    assert recreated_repository.get(lead.id) == lead


def test_lead_persists_across_application_instances(tmp_path: Path) -> None:
    database_path = tmp_path / "leads.db"
    payload = {
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.com",
        "phone": "+1 555 0100",
        "source": "Referral",
        "notes": "Interested in a townhouse.",
    }
    with TestClient(create_app(database_path)) as first_client:
        create_response = first_client.post("/api/v1/leads", json=payload)
    assert create_response.status_code == 201
    created_lead = create_response.json()

    with TestClient(create_app(database_path)) as recreated_client:
        get_response = recreated_client.get(f"/api/v1/leads/{created_lead['id']}")

    assert get_response.status_code == 200
    assert get_response.json() == created_lead
