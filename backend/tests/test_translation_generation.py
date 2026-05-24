"""Initial translation generation stub (TM-first, then mock model)."""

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


def _job_with_parse_and_tm(client: TestClient) -> str:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": (
                "Chapter 1\n\nIntro paragraph one.\n\nIntro paragraph two.\n\n"
                "Chapter 2\n\nMore body here.\n\nChapter 3\n\nNo TM match segment xyzabc."
            ),
            "client_external_id": "gen@example.com",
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
    return tjid


def test_generate_summary_segment_and_idempotency(client: TestClient) -> None:
    tjid = _job_with_parse_and_tm(client)

    sm = client.get(f"/api/v1/translation/jobs/{tjid}/translation-summary")
    assert sm.status_code == 404
    assert sm.json()["detail"]["error"] == "translation_generation_not_run"

    gen = client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    assert gen.status_code == 200
    body = gen.json()["data"]
    assert body["translation_job_id"] == tjid
    assert len(body["segments"]) >= 1

    gen2 = client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    assert gen2.json() == gen.json()

    sm2 = client.get(f"/api/v1/translation/jobs/{tjid}/translation-summary")
    assert sm2.status_code == 200
    s = sm2.json()["data"]
    assert s["translation_job_id"] == tjid
    assert s["segment_count"] >= 1
    assert s["generated_count"] == s["segment_count"]
    assert s["missing_count"] == 0
    assert (
        s["tm_exact_used_count"] + s["tm_fuzzy_used_count"] + s["model_generated_count"]
        == s["segment_count"]
    )
    assert s["tm_exact_used_count"] >= 1
    assert s["model_generated_count"] >= 1

    seg_id = body["segments"][0]["segment_id"]
    tr = client.get(f"/api/v1/segments/{seg_id}/translation")
    assert tr.status_code == 200
    t0 = tr.json()["data"]
    assert t0["segment_id"] == seg_id
    assert "target_text" in t0
    assert t0["generation_mode"] in ("tm_exact", "tm_fuzzy", "model_generated")
    assert "provider_name" in t0
    assert t0["result_source"] in (
        "tm_exact",
        "tm_fuzzy",
        "openai_success",
        "mock_fallback",
        "invalid_live_output",
        "mock_deterministic",
    )


def test_segment_translation_before_generate(client: TestClient) -> None:
    tjid = _job_with_parse_and_tm(client)
    doc_id = client.post(f"/api/v1/translation/jobs/{tjid}/parse").json()["data"]["documents"][0]["id"]
    seg_id = client.get(f"/api/v1/documents/{doc_id}/segments").json()["data"][0]["id"]
    r = client.get(f"/api/v1/segments/{seg_id}/translation")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "translation_generation_not_run"


def test_generate_requires_tm_search(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Chapter 1\n\nHello.",
            "client_external_id": "gen2@example.com",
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
    g = client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    assert g.status_code == 404
    assert g.json()["detail"]["error"] == "tm_search_not_run"


def test_generate_unknown_job(client: TestClient) -> None:
    r = client.post("/api/v1/translation/jobs/missing/generate")
    assert r.status_code == 404


def test_generate_no_segments(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "a b",
            "client_external_id": "gen3@example.com",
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
    client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
    g = client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    assert g.status_code == 400
    assert g.json()["detail"]["error"] == "no_segments_for_translation"


def test_applied_glossary_term_ids_after_glossary_match(client: TestClient) -> None:
    tjid = _job_with_parse_and_tm(client)
    client.post(f"/api/v1/translation/jobs/{tjid}/glossary-match")
    gen = client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    assert gen.status_code == 200
    segments = gen.json()["data"]["segments"]
    assert any(len(s["applied_glossary_term_ids"]) > 0 for s in segments)
    for seg in segments:
        assert isinstance(seg["applied_glossary_term_ids"], list)
