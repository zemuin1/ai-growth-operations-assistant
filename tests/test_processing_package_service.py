from collections.abc import Callable
from uuid import UUID, uuid4

import pytest

from growth_assistant.analysis.analyzer import LeadAnalysisError
from growth_assistant.analysis.models import (
    LeadAnalysis,
    LeadAnalysisRequest,
    LeadCategory,
    LeadPriority,
)
from growth_assistant.analysis.service import LeadAnalysisService
from growth_assistant.follow_up.generator import FollowUpPlanGenerationError
from growth_assistant.follow_up.models import FollowUpPlan, FollowUpPlanRequest
from growth_assistant.follow_up.service import FollowUpPlanService
from growth_assistant.leads.models import LeadResponse
from growth_assistant.leads.repository import InMemoryLeadRepository
from growth_assistant.leads.service import LeadService
from growth_assistant.outreach_drafts.generator import OutreachDraftsGenerationError
from growth_assistant.outreach_drafts.models import (
    OutreachDrafts,
    OutreachDraftsRequest,
)
from growth_assistant.outreach_drafts.service import OutreachDraftsService
from growth_assistant.processing_package.service import (
    LeadProcessingPackageService,
    ProcessingPackageGenerationError,
    ProcessingPackageLeadNotFoundError,
)
from growth_assistant.relationship_brief.generator import (
    RelationshipBriefGenerationError,
)
from growth_assistant.relationship_brief.models import (
    RelationshipBrief,
    RelationshipBriefRequest,
)
from growth_assistant.relationship_brief.service import RelationshipBriefService


class CountingRepository(InMemoryLeadRepository):
    def __init__(self) -> None:
        super().__init__()
        self.get_calls: list[UUID] = []

    def get(self, lead_id: UUID) -> LeadResponse | None:
        self.get_calls.append(lead_id)
        return super().get(lead_id)


class FakeAnalyzer:
    def __init__(self, result: LeadAnalysis, error: Exception | None = None) -> None:
        self.result = result
        self.error = error
        self.requests: list[LeadAnalysisRequest] = []

    def analyze(self, request: LeadAnalysisRequest) -> LeadAnalysis:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return self.result


class FakeGenerator:
    def __init__(self, result: object, error: Exception | None = None) -> None:
        self.result = result
        self.error = error
        self.requests: list[object] = []

    def generate(self, request: object) -> object:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return self.result


def lead() -> LeadResponse:
    return LeadResponse(
        id=uuid4(),
        first_name="Ada",
        last_name="Lovelace",
        email="ada@example.com",
        notes="Interested in a townhouse.",
    )


def analysis() -> LeadAnalysis:
    return LeadAnalysis(
        category=LeadCategory.BUYER,
        confidence=0.9,
        priority=LeadPriority.HIGH,
        reasoning="Ada is actively looking for a townhouse.",
        recommended_action="Schedule a buyer consultation.",
    )


def brief() -> RelationshipBrief:
    return RelationshipBrief(
        summary="Ada is interested in a townhouse.",
        known_facts=["Interested in a townhouse."],
        missing_information=["What location does Ada prefer?"],
        tags=["Buyer", "Townhouse"],
    )


def drafts() -> OutreachDrafts:
    return OutreachDrafts(
        email_subject="Your townhouse search",
        email_body="Hi Ada, when would you like to discuss your search?",
        sms_body="Hi Ada, when would be a good time to discuss your search?",
    )


def plan() -> FollowUpPlan:
    return FollowUpPlan(
        next_best_action="Call Ada about her townhouse search.",
        follow_up_steps=["Review the lead.", "Call Ada."],
        recommended_timing="Within one business day.",
        rationale="Ada is interested in a townhouse.",
    )


def build_service(
    repository: CountingRepository,
) -> tuple[
    LeadProcessingPackageService,
    FakeAnalyzer,
    FakeGenerator,
    FakeGenerator,
    FakeGenerator,
]:
    analyzer = FakeAnalyzer(analysis())
    brief_generator = FakeGenerator(brief())
    drafts_generator = FakeGenerator(drafts())
    plan_generator = FakeGenerator(plan())
    service = LeadProcessingPackageService(
        LeadService(repository),
        LeadAnalysisService(repository, analyzer),
        RelationshipBriefService(repository, brief_generator),  # type: ignore[arg-type]
        OutreachDraftsService(repository, drafts_generator),  # type: ignore[arg-type]
        FollowUpPlanService(repository, plan_generator),  # type: ignore[arg-type]
    )
    return service, analyzer, brief_generator, drafts_generator, plan_generator


def test_service_builds_complete_package_with_one_repository_lookup() -> None:
    repository = CountingRepository()
    saved_lead = repository.save(lead())
    service, analyzer, brief_generator, drafts_generator, plan_generator = (
        build_service(repository)
    )

    result = service.generate_for_lead(saved_lead.id)

    assert result.lead == saved_lead
    assert result.analysis == analysis()
    assert result.relationship_brief == brief()
    assert result.outreach_drafts == drafts()
    assert result.follow_up_plan == plan()
    assert repository.get_calls == [saved_lead.id]
    assert analyzer.requests == [LeadAnalysisRequest(lead=saved_lead)]
    assert brief_generator.requests == [RelationshipBriefRequest(lead=saved_lead)]
    assert drafts_generator.requests == [OutreachDraftsRequest(lead=saved_lead)]
    assert plan_generator.requests == [FollowUpPlanRequest(lead=saved_lead)]


def test_service_stops_before_generation_when_lead_is_missing() -> None:
    repository = CountingRepository()
    service, analyzer, brief_generator, drafts_generator, plan_generator = (
        build_service(repository)
    )
    missing_id = uuid4()

    with pytest.raises(ProcessingPackageLeadNotFoundError) as error:
        service.generate_for_lead(missing_id)

    assert error.value.lead_id == missing_id
    assert repository.get_calls == [missing_id]
    assert analyzer.requests == []
    assert brief_generator.requests == []
    assert drafts_generator.requests == []
    assert plan_generator.requests == []


@pytest.mark.parametrize(
    ("fake_index", "error_factory"),
    [
        (0, LeadAnalysisError),
        (1, RelationshipBriefGenerationError),
        (2, OutreachDraftsGenerationError),
        (3, FollowUpPlanGenerationError),
    ],
)
def test_service_fails_as_a_whole_for_component_generation_failure(
    fake_index: int,
    error_factory: Callable[[str], Exception],
) -> None:
    repository = CountingRepository()
    saved_lead = repository.save(lead())
    service, analyzer, brief_generator, drafts_generator, plan_generator = (
        build_service(repository)
    )
    fakes: list[FakeAnalyzer | FakeGenerator] = [
        analyzer,
        brief_generator,
        drafts_generator,
        plan_generator,
    ]
    provider_error = error_factory("provider details")
    fakes[fake_index].error = provider_error

    with pytest.raises(ProcessingPackageGenerationError) as error:
        service.generate_for_lead(saved_lead.id)

    assert error.value.__cause__ is provider_error
    assert repository.get_calls == [saved_lead.id]
    assert all(len(fake.requests) == 1 for fake in fakes[: fake_index + 1])
    assert all(fake.requests == [] for fake in fakes[fake_index + 1 :])
