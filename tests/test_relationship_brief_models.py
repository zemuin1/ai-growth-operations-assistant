import pytest
from pydantic import ValidationError

from growth_assistant.relationship_brief.models import RelationshipBrief


def create_brief(**overrides: object) -> RelationshipBrief:
    values: dict[str, object] = {
        "summary": "Ada is interested in buying a townhouse.",
        "known_facts": ["Interested in a townhouse."],
        "missing_information": ["What is the desired location?"],
        "tags": ["Buyer", "Townhouse"],
    }
    values.update(overrides)
    return RelationshipBrief.model_validate(values)


def test_relationship_brief_accepts_valid_output_and_empty_missing_information() -> (
    None
):
    brief = create_brief(missing_information=[])

    assert brief.missing_information == []


def test_relationship_brief_trims_text_and_list_items() -> None:
    brief = create_brief(
        summary="  Ada is interested in a townhouse.  ",
        known_facts=["  Interested in a townhouse.  "],
        missing_information=["  What is the desired location?  "],
        tags=["  Buyer  "],
    )

    assert brief.summary == "Ada is interested in a townhouse."
    assert brief.known_facts == ["Interested in a townhouse."]
    assert brief.missing_information == ["What is the desired location?"]
    assert brief.tags == ["Buyer"]


@pytest.mark.parametrize("field", ["known_facts", "missing_information", "tags"])
def test_relationship_brief_rejects_blank_list_items(field: str) -> None:
    with pytest.raises(ValidationError):
        create_brief(**{field: ["   "]})


@pytest.mark.parametrize(
    ("field", "maximum"),
    [("known_facts", 10), ("missing_information", 8), ("tags", 10)],
)
def test_relationship_brief_rejects_lists_over_maximum(
    field: str, maximum: int
) -> None:
    with pytest.raises(ValidationError):
        create_brief(**{field: [f"Item {index}" for index in range(maximum + 1)]})


def test_relationship_brief_rejects_more_than_three_sentences() -> None:
    with pytest.raises(ValidationError):
        create_brief(summary="One. Two. Three. Four.")


def test_relationship_brief_deduplicates_simple_near_duplicate_tags() -> None:
    brief = create_brief(tags=["Pre-Approved", "pre approved", "Buyer", "buyer"])

    assert brief.tags == ["Pre-Approved", "Buyer"]
