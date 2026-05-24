"""Translation job enqueue, review resolution, and operations summary."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_operations_repository
from app.main import app
from app.operations_core.repositories.memory import MemoryOperationsRepository


@pytest.fixture
def client() -> TestClient:
    repo = MemoryOperationsRepository()
    app.dependency_overrides[get_operations_repository] = lambda: repo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _project_ready_for_translation(client: TestClient) -> str:
    """Full ops slice through classification with a clean DOCX (no OCR)."""
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "one two three four five",
            "client_external_id": "tj@example.com",
        },
    )
    qr_id = r.json()["data"]["id"]
    quote_id = client.post("/api/v1/quotes/generate", json={"quote_request_id": qr_id}).json()["data"]["id"]
    client.post(f"/api/v1/quotes/{quote_id}/approve")
    pay = client.post("/api/v1/payments/mock-checkout", json={"quote_id": quote_id}).json()["data"]
    client.post(f"/api/v1/payments/{pay['id']}/confirm", json={"success": True})
    order_id = client.post(f"/api/v1/orders/from-quote/{quote_id}").json()["data"]["id"]
    pid = client.post(f"/api/v1/projects/from-order/{order_id}", json={}).json()["data"]["id"]
    client.post(
        f"/api/v1/projects/{pid}/files",
        json={"file_name": "a.docx", "mime_type": DOCX_MIME, "source_type": "client_upload"},
    )
    client.post(f"/api/v1/projects/{pid}/classify-files")
    return pid


def _project_blocked_on_review(client: TestClient) -> str:
    """Scanned PDF -> review_required preprocessing, project stays preprocessing."""
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "one two three four five",
            "client_external_id": "ocr@example.com",
        },
    )
    qr_id = r.json()["data"]["id"]
    quote_id = client.post("/api/v1/quotes/generate", json={"quote_request_id": qr_id}).json()["data"]["id"]
    client.post(f"/api/v1/quotes/{quote_id}/approve")
    pay = client.post("/api/v1/payments/mock-checkout", json={"quote_id": quote_id}).json()["data"]
    client.post(f"/api/v1/payments/{pay['id']}/confirm", json={"success": True})
    order_id = client.post(f"/api/v1/orders/from-quote/{quote_id}").json()["data"]["id"]
    pid = client.post(f"/api/v1/projects/from-order/{order_id}", json={}).json()["data"]["id"]
    client.post(
        f"/api/v1/projects/{pid}/files",
        json={
            "file_name": "scan.pdf",
            "mime_type": "application/pdf",
            "text_extractable": False,
            "source_type": "client_upload",
        },
    )
    client.post(f"/api/v1/projects/{pid}/classify-files")
    return pid


def test_get_translation_job_404_before_enqueue(client: TestClient) -> None:
    pid = _project_ready_for_translation(client)
    r = client.get(f"/api/v1/projects/{pid}/translation-job")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "translation_job_not_found"


def test_enqueue_translation_happy_path_and_idempotent(client: TestClient) -> None:
    pid = _project_ready_for_translation(client)
    assert client.get(f"/api/v1/projects/{pid}").json()["data"]["status"] == "ready_for_translation"

    eq = client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    assert eq.status_code == 200
    tj = eq.json()["data"]
    assert tj["status"] == "queued"
    assert client.get(f"/api/v1/projects/{pid}").json()["data"]["status"] == "in_translation"

    eq2 = client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    assert eq2.status_code == 200
    assert eq2.json()["data"]["id"] == tj["id"]

    g = client.get(f"/api/v1/projects/{pid}/translation-job")
    assert g.status_code == 200
    assert g.json()["data"]["id"] == tj["id"]


def test_enqueue_blocked_when_review_required(client: TestClient) -> None:
    pid = _project_blocked_on_review(client)
    st = client.get(f"/api/v1/projects/{pid}/operations-summary").json()["data"]
    assert st["preprocessing_job"]["status"] == "review_required"
    assert st["project"]["status"] == "preprocessing"

    r = client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "review_block_unresolved"


def test_resolve_review_then_enqueue(client: TestClient) -> None:
    pid = _project_blocked_on_review(client)
    ok = client.post(f"/api/v1/projects/{pid}/resolve-review-block")
    assert ok.status_code == 200
    res = ok.json()["data"]
    assert res["preprocessing_job"]["status"] == "completed"
    assert res["project"]["status"] == "ready_for_translation"

    eq = client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    assert eq.status_code == 200
    assert client.get(f"/api/v1/projects/{pid}").json()["data"]["status"] == "in_translation"


def test_resolve_review_fails_when_not_blocked(client: TestClient) -> None:
    pid = _project_ready_for_translation(client)
    r = client.post(f"/api/v1/projects/{pid}/resolve-review-block")
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "no_review_block_to_resolve"


def test_enqueue_fails_when_not_ready_for_translation(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "a b c",
            "client_external_id": "nr@example.com",
        },
    )
    qr_id = r.json()["data"]["id"]
    quote_id = client.post("/api/v1/quotes/generate", json={"quote_request_id": qr_id}).json()["data"]["id"]
    client.post(f"/api/v1/quotes/{quote_id}/approve")
    pay = client.post("/api/v1/payments/mock-checkout", json={"quote_id": quote_id}).json()["data"]
    client.post(f"/api/v1/payments/{pay['id']}/confirm", json={"success": True})
    order_id = client.post(f"/api/v1/orders/from-quote/{quote_id}").json()["data"]["id"]
    pid = client.post(f"/api/v1/projects/from-order/{order_id}", json={}).json()["data"]["id"]
    client.post(
        f"/api/v1/projects/{pid}/files",
        json={"file_name": "a.docx", "mime_type": DOCX_MIME, "source_type": "client_upload"},
    )
    # preprocessing job exists; project still in preprocessing before classify advances it
    r2 = client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    assert r2.status_code == 400
    assert r2.json()["detail"]["error"] == "project_not_ready_for_translation"


def test_operations_summary_shape(client: TestClient) -> None:
    pid = _project_ready_for_translation(client)
    client.post(f"/api/v1/projects/{pid}/enqueue-translation")

    s = client.get(f"/api/v1/projects/{pid}/operations-summary")
    assert s.status_code == 200
    data = s.json()["data"]
    assert data["project"]["id"] == pid
    assert len(data["files"]) == 1
    assert len(data["classifications"]) == 1
    assert data["preprocessing_job"]["status"] == "completed"
    assert data["translation_job"]["status"] == "queued"


def test_operations_summary_unknown_project(client: TestClient) -> None:
    r = client.get("/api/v1/projects/nope/operations-summary")
    assert r.status_code == 404
