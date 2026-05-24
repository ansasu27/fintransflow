"""Translation memory retrieval stub (exact + fuzzy)."""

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


def _job_with_parse(client: TestClient) -> str:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Chapter 1\n\nIntro paragraph one.\n\nIntro paragraph two.\n\nChapter 2\n\nMore body here.",
            "client_external_id": "tm@example.com",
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
    return tjid


def test_tm_search_and_summary(client: TestClient) -> None:
    tjid = _job_with_parse(client)

    sm = client.get(f"/api/v1/translation/jobs/{tjid}/tm-summary")
    assert sm.status_code == 404
    assert sm.json()["detail"]["error"] == "tm_search_not_run"

    ts = client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
    assert ts.status_code == 200
    body = ts.json()["data"]
    assert body["translation_job_id"] == tjid
    assert len(body["segments"]) >= 1

    ts2 = client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
    assert ts2.json() == ts.json()

    sm2 = client.get(f"/api/v1/translation/jobs/{tjid}/tm-summary")
    assert sm2.status_code == 200
    s = sm2.json()["data"]
    assert s["translation_job_id"] == tjid
    assert s["segment_count"] >= 1
    assert s["segments_with_matches"] >= 1
    assert s["exact_match_count"] + s["fuzzy_match_count"] + s["semantic_match_count"] >= 1
    assert s["semantic_match_count"] == 0


def test_tm_segment_candidates(client: TestClient) -> None:
    tjid = _job_with_parse(client)
    seg_id = client.post(f"/api/v1/translation/jobs/{tjid}/tm-search").json()["data"]["segments"][0][
        "segment_id"
    ]
    r = client.get(f"/api/v1/segments/{seg_id}/tm-candidates")
    assert r.status_code == 200
    assert isinstance(r.json()["data"], list)


def test_tm_candidates_before_search(client: TestClient) -> None:
    tjid = _job_with_parse(client)
    doc_id = client.post(f"/api/v1/translation/jobs/{tjid}/parse").json()["data"]["documents"][0]["id"]
    seg_id = client.get(f"/api/v1/documents/{doc_id}/segments").json()["data"][0]["id"]
    r = client.get(f"/api/v1/segments/{seg_id}/tm-candidates")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "tm_search_not_run"


def test_tm_search_unknown_job(client: TestClient) -> None:
    r = client.post("/api/v1/translation/jobs/missing/tm-search")
    assert r.status_code == 404


def test_tm_search_no_segments(client: TestClient) -> None:
    """Translation job exists but parse was never run — no segment graph yet."""
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "a b",
            "client_external_id": "ns@example.com",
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
        json={"file_name": "x.docx", "mime_type": DOCX_MIME, "source_type": "client_upload"},
    )
    client.post(f"/api/v1/projects/{pid}/classify-files")
    client.post(f"/api/v1/projects/{pid}/enqueue-translation")
    tjid = client.get(f"/api/v1/projects/{pid}/translation-job").json()["data"]["id"]
    r = client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "no_segments_for_tm_search"
