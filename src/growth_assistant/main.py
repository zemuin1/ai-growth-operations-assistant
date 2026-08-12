from pathlib import Path

from fastapi import FastAPI

from growth_assistant.leads.routes import create_lead_router
from growth_assistant.leads.service import LeadService
from growth_assistant.leads.sqlite_repository import SQLiteLeadRepository

DEFAULT_DATABASE_PATH = Path("data/growth_assistant.db")


def create_app(database_path: str | Path = DEFAULT_DATABASE_PATH) -> FastAPI:
    app = FastAPI(
        title="AI Growth Operations Assistant",
        version="0.1.0",
        description="AI-powered Lead Processing Assistant for Real Estate Agents",
    )

    repository = SQLiteLeadRepository(database_path)
    service = LeadService(repository)
    app.include_router(
        create_lead_router(service),
        prefix="/api/v1",
        tags=["Leads"],
    )

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "message": "AI Growth Operations Assistant API",
            "status": "running",
        }

    return app


app = create_app()
