from fastapi import FastAPI

from growth_assistant.leads.routes import router as lead_router

app = FastAPI(
    title="AI Growth Operations Assistant",
    version="0.1.0",
    description="AI-powered Lead Processing Assistant for Real Estate Agents",
)

app.include_router(
    lead_router,
    prefix="/api/v1",
    tags=["Leads"],
)


@app.get("/")
def root():
    return {
        "message": "AI Growth Operations Assistant API",
        "status": "running",
    }
