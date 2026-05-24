"""Translation Intelligence parse pipeline (documents -> sections -> segments)."""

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


def _enqueue_translation_job_id(client: TestClient) -> tuple[str, str]:
    """Return (project_id, translation_job_id) after full ops flow + enqueue."""
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Chapter 1\n\nIntro paragraph one.\n\nIntro paragraph two.\n\nChapter 2\n\nMore body here.",
            "client_external_id": "intel@example.com",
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
        json={"file_name": "report.docx", "mime_type": DOCX_MIME, "source_type": "client_upload"},
    )
    client.post(f"/api/v1/projects/{pid}/classify-files")
    client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    tj = client.get(f"/api/v1/projects/{pid}/translation-job").json()["data"]
    return pid, tj["id"]


def test_parse_creates_documents_sections_segments(client: TestClient) -> None:
    _, tjid = _enqueue_translation_job_id(client)

    p1 = client.post(f"/api/v1/translation/jobs/{tjid}/parse")
    assert p1.status_code == 200
    pr = p1.json()["data"]
    assert pr["translation_job"]["id"] == tjid
    assert len(pr["documents"]) >= 1
    doc_id = pr["documents"][0]["id"]

    sec = client.get(f"/api/v1/documents/{doc_id}/sections")
    assert sec.status_code == 200
    sections = sec.json()["data"]
    assert len(sections) >= 1

    seg = client.get(f"/api/v1/documents/{doc_id}/segments")
    assert seg.status_code == 200
    segments = seg.json()["data"]
    assert len(segments) >= 1
    assert "segment_order" in segments[0]
    assert "text" in segments[0]
    assert "ocr_confidence" in segments[0]

    sm = client.get(f"/api/v1/translation/jobs/{tjid}/parse-summary")
    assert sm.status_code == 200
    s = sm.json()["data"]
    assert s["section_count"] == len(sections)
    assert s["segment_count"] == len(segments)


def test_parse_idempotent(client: TestClient) -> None:
    _, tjid = _enqueue_translation_job_id(client)
    a = client.post(f"/api/v1/translation/jobs/{tjid}/parse")
    b = client.post(f"/api/v1/translation/jobs/{tjid}/parse")
    assert a.json() == b.json()


def test_parse_unknown_job(client: TestClient) -> None:
    r = client.post("/api/v1/translation/jobs/missing-id/parse")
    assert r.status_code == 404


def test_parse_summary_requires_parse(client: TestClient) -> None:
    _, tjid = _enqueue_translation_job_id(client)
    r = client.get(f"/api/v1/translation/jobs/{tjid}/parse-summary")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "parse_not_found"


def test_document_sections_unknown(client: TestClient) -> None:
    r = client.get("/api/v1/documents/no-such-doc/sections")
    assert r.status_code == 404
