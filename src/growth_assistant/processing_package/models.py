from pydantic import BaseModel

from growth_assistant.analysis.models import LeadAnalysis
from growth_assistant.follow_up.models import FollowUpPlan
from growth_assistant.leads.models import LeadResponse
from growth_assistant.outreach_drafts.models import OutreachDrafts
from growth_assistant.relationship_brief.models import RelationshipBrief


class LeadProcessingPackage(BaseModel):
    lead: LeadResponse
    analysis: LeadAnalysis
    relationship_brief: RelationshipBrief
    outreach_drafts: OutreachDrafts
    follow_up_plan: FollowUpPlan
