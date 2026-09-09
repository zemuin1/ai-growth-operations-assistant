from pathlib import Path
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import FileResponse

UI_DIRECTORY = Path(__file__).parent


def create_ui_router() -> APIRouter:
    router = APIRouter(include_in_schema=False)

    @router.get("/reviews/{review_id}", response_class=FileResponse)
    def review_page(review_id: UUID) -> FileResponse:
        return FileResponse(UI_DIRECTORY / "review.html", media_type="text/html")

    return router
