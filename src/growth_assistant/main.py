import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from growth_assistant.analysis.analyzer import LeadAnalyzer
from growth_assistant.analysis.openai_analyzer import OpenAILeadAnalyzer
from growth_assistant.analysis.routes import create_analysis_router
from growth_assistant.analysis.service import LeadAnalysisService
from growth_assistant.exports.exporter import CRMExporter
from growth_assistant.exports.mock_crm_exporter import MockCRMExporter
from growth_assistant.exports.routes import create_export_router
from growth_assistant.exports.service import ExportService
from growth_assistant.exports.sqlite_repository import SQLiteExportRepository
from growth_assistant.follow_up.generator import FollowUpPlanGenerator
from growth_assistant.follow_up.openai_generator import OpenAIFollowUpPlanGenerator
from growth_assistant.follow_up.routes import create_follow_up_plan_router
from growth_assistant.follow_up.service import FollowUpPlanService
from growth_assistant.leads.routes import create_lead_router
from growth_assistant.leads.service import LeadService
from growth_assistant.leads.sqlite_repository import SQLiteLeadRepository
from growth_assistant.notifications.local_email_notifier import LocalEmailNotifier
from growth_assistant.notifications.notifier import AgentNotifier
from growth_assistant.notifications.routes import create_notification_router
from growth_assistant.notifications.service import NotificationService
from growth_assistant.notifications.sqlite_repository import (
    SQLiteNotificationRepository,
)
from growth_assistant.outreach_drafts.generator import OutreachDraftsGenerator
from growth_assistant.outreach_drafts.openai_generator import (
    OpenAIOutreachDraftsGenerator,
)
from growth_assistant.outreach_drafts.routes import create_outreach_drafts_router
from growth_assistant.outreach_drafts.service import OutreachDraftsService
from growth_assistant.processing_package.routes import (
    create_processing_package_router,
)
from growth_assistant.processing_package.service import (
    LeadProcessingPackageService,
)
from growth_assistant.relationship_brief.generator import RelationshipBriefGenerator
from growth_assistant.relationship_brief.openai_generator import (
    OpenAIRelationshipBriefGenerator,
)
from growth_assistant.relationship_brief.routes import (
    create_relationship_brief_router,
)
from growth_assistant.relationship_brief.service import RelationshipBriefService
from growth_assistant.reviews.routes import create_review_router
from growth_assistant.reviews.service import ReviewService
from growth_assistant.reviews.sqlite_repository import SQLiteReviewRepository
from growth_assistant.ui.routes import UI_DIRECTORY, create_ui_router

DEFAULT_DATABASE_PATH = Path("data/growth_assistant.db")
DEFAULT_EXPORT_DIRECTORY = Path("data/exports")
DEFAULT_NOTIFICATION_DIRECTORY = Path("data/notifications")


def create_app(
    database_path: str | Path = DEFAULT_DATABASE_PATH,
    analyzer: LeadAnalyzer | None = None,
    relationship_brief_generator: RelationshipBriefGenerator | None = None,
    outreach_drafts_generator: OutreachDraftsGenerator | None = None,
    follow_up_plan_generator: FollowUpPlanGenerator | None = None,
    export_directory: str | Path = DEFAULT_EXPORT_DIRECTORY,
    crm_exporter: CRMExporter | None = None,
    agent_notification_recipient: str | None = None,
    notification_directory: str | Path = DEFAULT_NOTIFICATION_DIRECTORY,
    notifier: AgentNotifier | None = None,
) -> FastAPI:
    app = FastAPI(
        title="AI Growth Operations Assistant",
        version="0.1.0",
        description="AI-powered Lead Processing Assistant for Real Estate Agents",
    )

    repository = SQLiteLeadRepository(database_path)
    lead_service = LeadService(repository)
    analysis_service = LeadAnalysisService(
        repository,
        analyzer if analyzer is not None else OpenAILeadAnalyzer(),
    )
    relationship_brief_service = RelationshipBriefService(
        repository,
        relationship_brief_generator
        if relationship_brief_generator is not None
        else OpenAIRelationshipBriefGenerator(),
    )
    outreach_drafts_service = OutreachDraftsService(
        repository,
        outreach_drafts_generator
        if outreach_drafts_generator is not None
        else OpenAIOutreachDraftsGenerator(),
    )
    follow_up_plan_service = FollowUpPlanService(
        repository,
        follow_up_plan_generator
        if follow_up_plan_generator is not None
        else OpenAIFollowUpPlanGenerator(),
    )
    processing_package_service = LeadProcessingPackageService(
        lead_service,
        analysis_service,
        relationship_brief_service,
        outreach_drafts_service,
        follow_up_plan_service,
    )
    review_repository = SQLiteReviewRepository(database_path)
    review_service = ReviewService(review_repository, processing_package_service)
    export_repository = SQLiteExportRepository(database_path)
    export_service = ExportService(
        review_repository,
        export_repository,
        crm_exporter if crm_exporter is not None else MockCRMExporter(export_directory),
    )
    notification_repository = SQLiteNotificationRepository(database_path)
    notification_service = NotificationService(
        export_repository,
        notification_repository,
        notifier
        if notifier is not None
        else LocalEmailNotifier(notification_directory),
        agent_notification_recipient
        if agent_notification_recipient is not None
        else os.getenv("AGENT_NOTIFICATION_RECIPIENT"),
    )
    app.include_router(
        create_lead_router(lead_service),
        prefix="/api/v1",
        tags=["Leads"],
    )
    app.include_router(
        create_analysis_router(analysis_service),
        prefix="/api/v1",
        tags=["Leads"],
    )
    app.include_router(
        create_relationship_brief_router(relationship_brief_service),
        prefix="/api/v1",
        tags=["Leads"],
    )
    app.include_router(
        create_outreach_drafts_router(outreach_drafts_service),
        prefix="/api/v1",
        tags=["Leads"],
    )
    app.include_router(
        create_follow_up_plan_router(follow_up_plan_service),
        prefix="/api/v1",
        tags=["Leads"],
    )
    app.include_router(
        create_processing_package_router(processing_package_service),
        prefix="/api/v1",
        tags=["Leads"],
    )
    app.include_router(
        create_review_router(review_service),
        prefix="/api/v1",
        tags=["Reviews"],
    )
    app.include_router(
        create_export_router(export_service),
        prefix="/api/v1",
        tags=["Exports"],
    )
    app.include_router(
        create_notification_router(notification_service),
        prefix="/api/v1",
        tags=["Notifications"],
    )
    app.mount(
        "/review-ui-assets",
        StaticFiles(directory=UI_DIRECTORY),
        name="review-ui-assets",
    )
    app.include_router(create_ui_router())

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "message": "AI Growth Operations Assistant API",
            "status": "running",
        }

    return app


app = create_app()
