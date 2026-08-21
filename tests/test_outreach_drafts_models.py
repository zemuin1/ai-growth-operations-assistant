import pytest
from pydantic import ValidationError

from growth_assistant.outreach_drafts.models import OutreachDrafts


def create_drafts(**overrides: object) -> OutreachDrafts:
    values: dict[str, object] = {
        "email_subject": "Your real estate inquiry",
        "email_body": "Hi Ada, thanks for reaching out. When would you like to talk?",
        "sms_body": "Hi Ada, thanks for reaching out. When would be a good time to talk?",
    }
    values.update(overrides)
    return OutreachDrafts.model_validate(values)


def test_outreach_drafts_accept_valid_output_and_trim_whitespace() -> None:
    drafts = create_drafts(
        email_subject="  Your real estate inquiry  ",
        email_body="  Hi Ada, thanks for reaching out.  ",
        sms_body="  Hi Ada, when would be a good time to talk?  ",
    )

    assert drafts.email_subject == "Your real estate inquiry"
    assert drafts.email_body == "Hi Ada, thanks for reaching out."
    assert drafts.sms_body == "Hi Ada, when would be a good time to talk?"


@pytest.mark.parametrize("field", ["email_subject", "email_body", "sms_body"])
def test_outreach_drafts_reject_blank_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        create_drafts(**{field: "   "})


@pytest.mark.parametrize(
    ("field", "maximum"),
    [("email_subject", 120), ("email_body", 1500), ("sms_body", 320)],
)
def test_outreach_drafts_reject_fields_over_maximum(field: str, maximum: int) -> None:
    with pytest.raises(ValidationError):
        create_drafts(**{field: "x" * (maximum + 1)})


@pytest.mark.parametrize(
    ("field", "maximum"),
    [("email_subject", 120), ("email_body", 1500), ("sms_body", 320)],
)
def test_outreach_drafts_accept_fields_at_maximum(field: str, maximum: int) -> None:
    drafts = create_drafts(**{field: "x" * maximum})

    assert len(getattr(drafts, field)) == maximum
