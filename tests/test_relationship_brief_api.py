from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from growth_assistant.main import create_app
from growth_assistant.relationship_brief.generator import (
    RelationshipBriefGenerationError,
)
from growth_assistant.relationship_brief.models import (
    RelationshipBrief,
    RelationshipBriefRequest,
)


class FakeRelationshipBriefGenerator:
    def __init__(
        self,
        result: RelationshipBrief | None = None,
        error: RelationshipBriefGenerationError | None = None,
    ) -> None:
        self._result = result
        self._error = error
        self.requests: list[RelationshipBriefRequest] = []

    def generate(self, request: RelationshipBriefRequest) -> RelationshipBrief:
        self.requests.append(request)
        if self._error is not None:
            raise self._error
        assert self._result is not None
        return self._result


def valid_lead_payload() -> dict[str, str]:
    return {
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.com",
        "phone": "+1 555 0100",
        "source": "Referral",
        "notes": "Interested in a townhouse in Albany.",
    }


def brief() -> RelationshipBrief:
    return RelationshipBrief(
        summary="Ada is interested in a townhouse in Albany.",
        known_facts=["Interested in a townhouse.", "Albany is the stated location."],
        missing_information=["What is the desired timeline?"],
        tags=["Buyer", "Townhouse", "Albany"],
    )


def test_generate_brief_for_stored_sqlite_lead(tmp_path: Path) -> None:
    expected = brief()
    generator = FakeRelationshipBriefGenerator(result=expected)

    with TestClient(
        create_app(
            tmp_path / "leads.db",
            relationship_brief_generator=generator,
        )
    ) as client:
        create_response = client.post("/api/v1/leads", json=valid_lead_payload())
        lead_id = create_response.json()["id"]
        response = client.post(f"/api/v1/leads/{lead_id}/relationship-brief")

    assert create_response.status_code == 201
    assert response.status_code == 200
    assert response.json() == expected.model_dump(mode="json")
    assert len(generator.requests) == 1
    assert generator.requests[0].lead.id.hex == lead_id.replace("-", "")
    assert generator.requests[0].lead.notes == valid_lead_payload()["notes"]


def test_missing_lead_returns_not_found(tmp_path: Path) -> None:
    generator = FakeRelationshipBriefGenerator(result=brief())

    with TestClient(
        create_app(
            tmp_path / "leads.db",
            relationship_brief_generator=generator,
        )
    ) as client:
        response = client.post(f"/api/v1/leads/{uuid4()}/relationship-brief")

    assert response.status_code == 404
    assert response.json() == {"detail": "Lead not found"}
    assert generator.requests == []


def test_malformed_uuid_returns_unprocessable_entity(tmp_path: Path) -> None:
    generator = FakeRelationshipBriefGenerator(result=brief())

    with TestClient(
        create_app(
            tmp_path / "leads.db",
            relationship_brief_generator=generator,
        )
    ) as client:
        response = client.post("/api/v1/leads/not-a-uuid/relationship-brief")

    assert response.status_code == 422
    assert generator.requests == []


def test_generation_failure_returns_sanitized_bad_gateway(tmp_path: Path) -> None:
    provider_details = "raw provider failure with secret-key and payload"
    generator = FakeRelationshipBriefGenerator(
        error=RelationshipBriefGenerationError(provider_details)
    )

    with TestClient(
        create_app(
            tmp_path / "leads.db",
            relationship_brief_generator=generator,
        )
    ) as client:
        create_response = client.post("/api/v1/leads", json=valid_lead_payload())
        lead_id = create_response.json()["id"]
        response = client.post(f"/api/v1/leads/{lead_id}/relationship-brief")

    assert create_response.status_code == 201
    assert response.status_code == 502
    assert response.json() == {
        "detail": "Relationship brief is temporarily unavailable"
    }
    assert provider_details not in response.text
