import logging
from uuid import UUID

from growth_assistant.analysis.analyzer import LeadAnalysisError
from growth_assistant.analysis.service import LeadAnalysisService
from growth_assistant.follow_up.generator import FollowUpPlanGenerationError
from growth_assistant.follow_up.service import FollowUpPlanService
from growth_assistant.leads.service import LeadService
from growth_assistant.outreach_drafts.generator import OutreachDraftsGenerationError
from growth_assistant.outreach_drafts.service import OutreachDraftsService
from growth_assistant.relationship_brief.generator import (
    RelationshipBriefGenerationError,
)
from growth_assistant.relationship_brief.service import RelationshipBriefService

from .models import LeadProcessingPackage

logger = logging.getLogger(__name__)


class ProcessingPackageLeadNotFoundError(Exception):
    def __init__(self, lead_id: UUID) -> None:
        self.lead_id = lead_id
        super().__init__(f"Lead not found: {lead_id}")


class ProcessingPackageGenerationError(Exception):
    """Raised when a complete processing package cannot be generated."""


class LeadProcessingPackageService:
    def __init__(
        self,
        lead_service: LeadService,
        analysis_service: LeadAnalysisService,
        relationship_brief_service: RelationshipBriefService,
        outreach_drafts_service: OutreachDraftsService,
        follow_up_plan_service: FollowUpPlanService,
    ) -> None:
        self._lead_service = lead_service
        self._analysis_service = analysis_service
        self._relationship_brief_service = relationship_brief_service
        self._outreach_drafts_service = outreach_drafts_service
        self._follow_up_plan_service = follow_up_plan_service

    def generate_for_lead(self, lead_id: UUID) -> LeadProcessingPackage:
        lead = self._lead_service.get_lead(lead_id)
        if lead is None:
            raise ProcessingPackageLeadNotFoundError(lead_id)

        try:
            analysis = self._analysis_service.analyze(lead)
            relationship_brief = self._relationship_brief_service.generate(lead)
            outreach_drafts = self._outreach_drafts_service.generate(lead)
            follow_up_plan = self._follow_up_plan_service.generate(lead)
        except (
            LeadAnalysisError,
            RelationshipBriefGenerationError,
            OutreachDraftsGenerationError,
            FollowUpPlanGenerationError,
        ) as error:
            logger.exception("Lead processing package generation failed")
            raise ProcessingPackageGenerationError from error

        return LeadProcessingPackage(
            lead=lead,
            analysis=analysis,
            relationship_brief=relationship_brief,
            outreach_drafts=outreach_drafts,
            follow_up_plan=follow_up_plan,
        )
