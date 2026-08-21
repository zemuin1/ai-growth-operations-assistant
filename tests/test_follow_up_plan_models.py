import pytest
from pydantic import ValidationError

from growth_assistant.follow_up.models import FollowUpPlan


def create_plan(**overrides: object) -> FollowUpPlan:
    values: dict[str, object] = {
        "next_best_action": "Call Ada to clarify her real estate needs.",
        "follow_up_steps": [
            "Review the facts recorded in the lead.",
            "Call Ada and ask what kind of help she is seeking.",
        ],
        "recommended_timing": "Contact Ada within one business day.",
        "rationale": "Ada asked to discuss a real estate need.",
    }
    values.update(overrides)
    return FollowUpPlan.model_validate(values)


def test_follow_up_plan_accepts_valid_output_and_trims_whitespace() -> None:
    plan = create_plan(
        next_best_action="  Call Ada.  ",
        follow_up_steps=["  Review the lead.  ", "  Call Ada.  "],
        recommended_timing="  Within one business day.  ",
        rationale="  Ada requested a conversation.  ",
    )

    assert plan.next_best_action == "Call Ada."
    assert plan.follow_up_steps == ["Review the lead.", "Call Ada."]
    assert plan.recommended_timing == "Within one business day."
    assert plan.rationale == "Ada requested a conversation."


@pytest.mark.parametrize(
    "field", ["next_best_action", "recommended_timing", "rationale"]
)
def test_follow_up_plan_rejects_blank_text_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        create_plan(**{field: "   "})


@pytest.mark.parametrize("steps", [[], ["   "], ["Step"] * 6])
def test_follow_up_plan_rejects_invalid_step_lists(steps: list[str]) -> None:
    with pytest.raises(ValidationError):
        create_plan(follow_up_steps=steps)


def test_follow_up_plan_preserves_step_order() -> None:
    steps = ["First step", "Second step", "Third step"]

    plan = create_plan(follow_up_steps=steps)

    assert plan.follow_up_steps == steps
