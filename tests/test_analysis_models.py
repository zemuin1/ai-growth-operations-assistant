import pytest
from pydantic import ValidationError

from growth_assistant.analysis.models import (
    LeadAnalysis,
    LeadCategory,
    LeadPriority,
)


def create_analysis(
    *,
    category: LeadCategory = LeadCategory.BUYER,
    confidence: float = 0.8,
    priority: LeadPriority = LeadPriority.HIGH,
    reasoning: str = "The lead is actively looking for a home.",
    recommended_action: str = "Schedule a buyer consultation.",
) -> LeadAnalysis:
    return LeadAnalysis(
        category=category,
        confidence=confidence,
        priority=priority,
        reasoning=reasoning,
        recommended_action=recommended_action,
    )


@pytest.mark.parametrize("category", list(LeadCategory))
def test_lead_analysis_accepts_supported_categories(category: LeadCategory) -> None:
    analysis = create_analysis(category=category)

    assert analysis.category is category


@pytest.mark.parametrize("priority", list(LeadPriority))
def test_lead_analysis_accepts_supported_priorities(priority: LeadPriority) -> None:
    analysis = create_analysis(priority=priority)

    assert analysis.priority is priority


@pytest.mark.parametrize("confidence", [0, 1])
def test_lead_analysis_accepts_confidence_boundaries(confidence: float) -> None:
    analysis = create_analysis(confidence=confidence)

    assert analysis.confidence == confidence


@pytest.mark.parametrize("confidence", [-0.01, 1.01])
def test_lead_analysis_rejects_confidence_outside_range(confidence: float) -> None:
    with pytest.raises(ValidationError):
        create_analysis(confidence=confidence)


@pytest.mark.parametrize("field", ["reasoning", "recommended_action"])
def test_lead_analysis_rejects_blank_text(field: str) -> None:
    with pytest.raises(ValidationError):
        if field == "reasoning":
            create_analysis(reasoning="   ")
        else:
            create_analysis(recommended_action="   ")
