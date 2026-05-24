"""Intake metadata prefix must not leak into translation pipeline text."""

import json

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_operations_repository
from app.main import app
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.intake_metadata import INTAKE_META_END, INTAKE_META_START, strip_intake_metadata_block


def test_strip_removes_well_formed_intake_block() -> None:
    meta = {
        "company_name": "Acme",
        "contact_name": "Pat",
        "contact_email": "pat@acme.test",
        "deadline": "2026-01-01T00:00:00.000Z",
        "file_name": "report.pdf",
        "notes": "secret",
    }
    body = "Chapter 1\n\nOnly this should remain."
    raw = f"{INTAKE_META_START}{json.dumps(meta)}{INTAKE_META_END}{body}"
    assert strip_intake_metadata_block(raw) == body


def test_strip_noop_without_markers() -> None:
    plain = "Hello world\n\nSecond paragraph."
    assert strip_intake_metadata_block(plain) is plain


def test_strip_noop_when_end_marker_missing() -> None:
    broken = f"{INTAKE_META_START}{json.dumps({'x': 1})}\n(no end marker)"
    assert strip_intake_metadata_block(broken) is broken


@pytest.fixture
def client() -> TestClient:
    repo = MemoryOperationsRepository()
    app.dependency_overrides[get_operations_repository] = lambda: repo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def test_parse_segments_exclude_intake_json(client: TestClient) -> None:
    """POST /parse must not create segments containing the embedded intake JSON."""
    meta = {
        "company_name": "LeakTestCo",
        "contact_name": "Alex",
        "contact_email": "alex@leak.test",
        "deadline": "2026-06-01T00:00:00.000Z",
        "file_name": "annual.pdf",
        "notes": "internal only",
    }
    doc_body = "Real chapter\n\nReal segment for translation."
    document_text = f"{INTAKE_META_START}{json.dumps(meta)}{INTAKE_META_END}{doc_body}"

    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": document_text,
            "client_name": "LeakTestCo · Alex",
            "client_external_id": "alex@leak.test",
        },
    )
    assert r.status_code in (200, 201), r.text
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
    tjid = client.get(f"/api/v1/projects/{pid}/translation-job").json()["data"]["id"]

    p1 = client.post(f"/api/v1/translation/jobs/{tjid}/parse")
    assert p1.status_code == 200, p1.text
    doc_id = p1.json()["data"]["documents"][0]["id"]

    seg = client.get(f"/api/v1/documents/{doc_id}/segments")
    assert seg.status_code == 200
    segments = seg.json()["data"]
    combined = "\n".join(s["text"] for s in segments)
    assert "FINTRANSFLOW_INTAKE" not in combined
    assert "LeakTestCo" not in combined
    assert "internal only" not in combined
    assert "Real chapter" in combined or "Real segment" in combined
