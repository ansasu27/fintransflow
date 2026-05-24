"""Project file intake, classification, preprocessing job, and workflow routing."""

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


def _project_id_from_order(client: TestClient) -> str:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "one two three four five",
            "client_external_id": "files@example.com",
        },
    )
    qr_id = r.json()["data"]["id"]
    quote_id = client.post("/api/v1/quotes/generate", json={"quote_request_id": qr_id}).json()["data"]["id"]
    client.post(f"/api/v1/quotes/{quote_id}/approve")
    pay = client.post("/api/v1/payments/mock-checkout", json={"quote_id": quote_id}).json()["data"]
    client.post(f"/api/v1/payments/{pay['id']}/confirm", json={"success": True})
    order_id = client.post(f"/api/v1/orders/from-quote/{quote_id}").json()["data"]["id"]
    return client.post(f"/api/v1/projects/from-order/{order_id}", json={}).json()["data"]["id"]


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def test_preprocessing_get_404_until_job_exists(client: TestClient) -> None:
    pid = _project_id_from_order(client)
    r = client.get(f"/api/v1/projects/{pid}/preprocessing")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "preprocessing_job_not_found"

    sp = client.post(f"/api/v1/projects/{pid}/start-preprocessing")
    assert sp.status_code == 200
    assert sp.json()["data"]["status"] == "in_progress"

    g = client.get(f"/api/v1/projects/{pid}/preprocessing")
    assert g.status_code == 200
    assert g.json()["data"]["status"] == "in_progress"


def test_file_intake_moves_created_to_preprocessing_and_lists_files(client: TestClient) -> None:
    pid = _project_id_from_order(client)
    assert client.get(f"/api/v1/projects/{pid}").json()["data"]["status"] == "created"

    up = client.post(
        f"/api/v1/projects/{pid}/files",
        json={
            "file_name": "report.docx",
            "mime_type": DOCX_MIME,
            "source_type": "client_upload",
        },
    )
    assert up.status_code == 201
    fid = up.json()["data"]["id"]
    assert up.json()["data"]["file_name"] == "report.docx"

    proj = client.get(f"/api/v1/projects/{pid}").json()["data"]
    assert proj["status"] == "preprocessing"

    ls = client.get(f"/api/v1/projects/{pid}/files")
    assert ls.status_code == 200
    assert len(ls.json()["data"]) == 1
    assert ls.json()["data"][0]["id"] == fid


def test_classify_requires_files(client: TestClient) -> None:
    pid = _project_id_from_order(client)
    r = client.post(f"/api/v1/projects/{pid}/classify-files")
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "no_files_to_classify"


def test_classify_docx_advances_to_ready_for_translation(client: TestClient) -> None:
    pid = _project_id_from_order(client)
    client.post(
        f"/api/v1/projects/{pid}/files",
        json={"file_name": "a.docx", "mime_type": DOCX_MIME, "source_type": "client_upload"},
    )
    assert client.get(f"/api/v1/projects/{pid}").json()["data"]["status"] == "preprocessing"

    cl = client.post(f"/api/v1/projects/{pid}/classify-files")
    assert cl.status_code == 200
    body = cl.json()["data"]
    assert body["classified"][0]["kind"] == "docx"
    assert body["classified"][0]["ocr_required"] is False
    assert body["preprocessing_job"]["status"] == "completed"
    assert body["project"]["status"] == "ready_for_translation"


def test_classify_scanned_pdf_requires_review_and_keeps_preprocessing(client: TestClient) -> None:
    pid = _project_id_from_order(client)
    client.post(
        f"/api/v1/projects/{pid}/files",
        json={
            "file_name": "scan.pdf",
            "mime_type": "application/pdf",
            "source_type": "client_upload",
            "text_extractable": False,
        },
    )
    cl = client.post(f"/api/v1/projects/{pid}/classify-files")
    assert cl.status_code == 200
    body = cl.json()["data"]
    assert body["classified"][0]["kind"] == "pdf_scanned"
    assert body["classified"][0]["ocr_required"] is True
    assert body["preprocessing_job"]["status"] == "review_required"
    assert body["project"]["status"] == "preprocessing"


def test_register_file_unknown_project(client: TestClient) -> None:
    r = client.post(
        "/api/v1/projects/does-not-exist/files",
        json={"file_name": "x.bin", "mime_type": "application/octet-stream", "source_type": "api"},
    )
    assert r.status_code == 404


def test_list_files_unknown_project(client: TestClient) -> None:
    r = client.get("/api/v1/projects/does-not-exist/files")
    assert r.status_code == 404


def test_classify_unknown_project(client: TestClient) -> None:
    r = client.post("/api/v1/projects/does-not-exist/classify-files")
    assert r.status_code == 404
