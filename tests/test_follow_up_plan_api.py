from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from growth_assistant.follow_up.generator import FollowUpPlanGenerationError
from growth_assistant.follow_up.models import FollowUpPlan, FollowUpPlanRequest
from growth_assistant.main import create_app


class FakeFollowUpPlanGenerator:
    def __init__(
        self,
        result: FollowUpPlan | None = None,
        error: FollowUpPlanGenerationError | None = None,
    ) -> None:
        self._result = result
        self._error = error
        self.requests: list[FollowUpPlanRequest] = []

    def generate(self, request: FollowUpPlanRequest) -> FollowUpPlan:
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
        "notes": "Would like to discuss selling a home in Albany.",
    }


def plan() -> FollowUpPlan:
    return FollowUpPlan(
        next_best_action="Call Ada to discuss the home she may sell.",
        follow_up_steps=["Review the lead.", "Call Ada."],
        recommended_timing="Within one business day.",
        rationale="Ada would like to discuss selling a home in Albany.",
    )


def test_generate_follow_up_plan_for_stored_sqlite_lead(tmp_path: Path) -> None:
    expected = plan()
    generator = FakeFollowUpPlanGenerator(result=expected)

    with TestClient(
        create_app(tmp_path / "leads.db", follow_up_plan_generator=generator)
    ) as client:
        create_response = client.post("/api/v1/leads", json=valid_lead_payload())
        lead_id = create_response.json()["id"]
        response = client.post(f"/api/v1/leads/{lead_id}/follow-up-plan")

    assert create_response.status_code == 201
    assert response.status_code == 200
    assert response.json() == expected.model_dump(mode="json")
    assert len(generator.requests) == 1
    assert generator.requests[0].lead.id.hex == lead_id.replace("-", "")
    assert generator.requests[0].lead.notes == valid_lead_payload()["notes"]


def test_missing_lead_returns_not_found(tmp_path: Path) -> None:
    generator = FakeFollowUpPlanGenerator(result=plan())

    with TestClient(
        create_app(tmp_path / "leads.db", follow_up_plan_generator=generator)
    ) as client:
        response = client.post(f"/api/v1/leads/{uuid4()}/follow-up-plan")

    assert response.status_code == 404
    assert response.json() == {"detail": "Lead not found"}
    assert generator.requests == []


def test_malformed_uuid_returns_unprocessable_entity(tmp_path: Path) -> None:
    generator = FakeFollowUpPlanGenerator(result=plan())

    with TestClient(
        create_app(tmp_path / "leads.db", follow_up_plan_generator=generator)
    ) as client:
        response = client.post("/api/v1/leads/not-a-uuid/follow-up-plan")

    assert response.status_code == 422
    assert generator.requests == []


def test_generation_failure_returns_sanitized_bad_gateway(tmp_path: Path) -> None:
    provider_details = "raw provider failure with secret-key and payload"
    generator = FakeFollowUpPlanGenerator(
        error=FollowUpPlanGenerationError(provider_details)
    )

    with TestClient(
        create_app(tmp_path / "leads.db", follow_up_plan_generator=generator)
    ) as client:
        create_response = client.post("/api/v1/leads", json=valid_lead_payload())
        lead_id = create_response.json()["id"]
        response = client.post(f"/api/v1/leads/{lead_id}/follow-up-plan")

    assert create_response.status_code == 201
    assert response.status_code == 502
    assert response.json() == {"detail": "Follow-up plan is temporarily unavailable"}
    assert provider_details not in response.text
