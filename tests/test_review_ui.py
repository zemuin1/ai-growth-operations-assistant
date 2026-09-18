from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from growth_assistant.main import create_app


def test_review_ui_route_serves_page_and_required_structure(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path / "review-ui.db")) as client:
        response = client.get(f"/reviews/{uuid4()}")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    for section in (
        "Lead Information",
        "Lead Analysis",
        "Relationship Brief",
        "Outreach Drafts",
        "Follow-Up Plan",
        "Review Information",
    ):
        assert section in response.text
    assert 'href="/review-ui-assets/review.css"' in response.text
    assert 'src="/review-ui-assets/review.js"' in response.text
    assert "Save Changes" in response.text
    assert "Approve" in response.text
    assert "Reject" in response.text


def test_review_ui_assets_are_served(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path / "review-ui.db")) as client:
        css_response = client.get("/review-ui-assets/review.css")
        javascript_response = client.get("/review-ui-assets/review.js")

    assert css_response.status_code == 200
    assert css_response.headers["content-type"].startswith("text/css")
    assert javascript_response.status_code == 200
    assert "processing-package-reviews" in javascript_response.text
    assert 'method: "PATCH"' in javascript_response.text
    assert 'method: "POST"' in javascript_response.text
    assert (
        'document.querySelector("#actions").hidden = !pending;'
        in javascript_response.text
    )
    assert "render(review);" in javascript_response.text
    assert ".actions[hidden] { display: none; }" in css_response.text


def test_review_ui_route_rejects_malformed_review_id(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path / "review-ui.db")) as client:
        response = client.get("/reviews/not-a-uuid")

    assert response.status_code == 422
