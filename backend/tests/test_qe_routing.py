"""QE / routing baseline (deterministic labels after revision)."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_operations_repository
from app.main import app
from app.operations_core.repositories.memory import MemoryOperationsRepository

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
def client() -> TestClient:
    repo = MemoryOperationsRepository()
    app.dependency_overrides[get_operations_repository] = lambda: repo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _job_through_revision(client: TestClient) -> str:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Chapter 1\n\nIntro paragraph one.\n\nChapter 2\n\nMore body here.",
            "client_external_id": "qe@example.com",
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
    tjid = client.get(f"/api/v1/projects/{pid}/translation-job").json()["data"]["id"]
    client.post(f"/api/v1/translation/jobs/{tjid}/parse")
    client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
    client.post(f"/api/v1/translation/jobs/{tjid}/glossary-match")
    client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    client.post(f"/api/v1/translation/jobs/{tjid}/qa")
    client.post(f"/api/v1/translation/jobs/{tjid}/revise")
    return tjid


def test_routing_run_summary_segment_and_idempotency(client: TestClient) -> None:
    tjid = _job_through_revision(client)

    sm = client.get(f"/api/v1/translation/jobs/{tjid}/routing-summary")
    assert sm.status_code == 404
    assert sm.json()["detail"]["error"] == "routing_not_run"

    rt = client.post(f"/api/v1/translation/jobs/{tjid}/route")
    assert rt.status_code == 200
    body = rt.json()["data"]
    assert body["translation_job_id"] == tjid
    assert len(body["segments"]) >= 1

    rt2 = client.post(f"/api/v1/translation/jobs/{tjid}/route")
    assert rt2.json() == rt.json()

    sm2 = client.get(f"/api/v1/translation/jobs/{tjid}/routing-summary")
    assert sm2.status_code == 200
    s = sm2.json()["data"]
    assert s["translation_job_id"] == tjid
    assert s["segment_count"] == s["pass_count"] + s["review_count"] + s["high_risk_count"]
    assert s["human_review_required_count"] == s["review_count"] + s["high_risk_count"]

    seg_id = body["segments"][0]["segment_id"]
    sr = client.get(f"/api/v1/segments/{seg_id}/routing")
    assert sr.status_code == 200
    row = sr.json()["data"]
    assert row["segment_id"] == seg_id
    assert row["routing_label"] in ("pass", "review", "high_risk")
    assert isinstance(row["routing_reasons"], list)
    assert "risk_score" in row


def test_routing_requires_revision(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "C\n\nHi.",
            "client_external_id": "qe2@example.com",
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
    client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    tjid = client.get(f"/api/v1/projects/{pid}/translation-job").json()["data"]["id"]
    client.post(f"/api/v1/translation/jobs/{tjid}/parse")
    client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
    client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    client.post(f"/api/v1/translation/jobs/{tjid}/qa")
    res = client.post(f"/api/v1/translation/jobs/{tjid}/route")
    assert res.status_code == 404
    assert res.json()["detail"]["error"] == "revision_not_run"


def test_routing_requires_qa(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "C\n\nHi.",
            "client_external_id": "qe3@example.com",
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
        json={"file_name": "b.docx", "mime_type": DOCX_MIME, "source_type": "client_upload"},
    )
    client.post(f"/api/v1/projects/{pid}/classify-files")
    client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    tjid = client.get(f"/api/v1/projects/{pid}/translation-job").json()["data"]["id"]
    client.post(f"/api/v1/translation/jobs/{tjid}/parse")
    client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
    client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    res = client.post(f"/api/v1/translation/jobs/{tjid}/route")
    assert res.status_code == 404
    assert res.json()["detail"]["error"] == "qa_not_run"


def test_segment_routing_before_run(client: TestClient) -> None:
    tjid = _job_through_revision(client)
    doc_id = client.post(f"/api/v1/translation/jobs/{tjid}/parse").json()["data"]["documents"][0]["id"]
    seg_id = client.get(f"/api/v1/documents/{doc_id}/segments").json()["data"][0]["id"]
    r = client.get(f"/api/v1/segments/{seg_id}/routing")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "routing_not_run"


def test_routing_unknown_job(client: TestClient) -> None:
    r = client.post("/api/v1/translation/jobs/missing/route")
    assert r.status_code == 404
