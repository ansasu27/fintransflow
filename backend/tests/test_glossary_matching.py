"""Glossary substring matching stub."""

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
            "document_text": (
                "Chapter 1\n\nIntro paragraph one.\n\nIntro paragraph two.\n\n"
                "Chapter 2\n\nMore body here."
            ),
            "client_external_id": "gloss@example.com",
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


def test_glossary_match_summary_and_idempotency(client: TestClient) -> None:
    tjid = _job_with_parse(client)

    sm = client.get(f"/api/v1/translation/jobs/{tjid}/glossary-summary")
    assert sm.status_code == 404
    assert sm.json()["detail"]["error"] == "glossary_match_not_run"

    gm = client.post(f"/api/v1/translation/jobs/{tjid}/glossary-match")
    assert gm.status_code == 200
    body = gm.json()["data"]
    assert body["translation_job_id"] == tjid
    assert len(body["segments"]) >= 1
    match_counts = [len(s["matches"]) for s in body["segments"]]
    assert sum(match_counts) >= 1

    gm2 = client.post(f"/api/v1/translation/jobs/{tjid}/glossary-match")
    assert gm2.json() == gm.json()

    sm2 = client.get(f"/api/v1/translation/jobs/{tjid}/glossary-summary")
    assert sm2.status_code == 200
    s = sm2.json()["data"]
    assert s["translation_job_id"] == tjid
    assert s["segment_count"] >= 1
    assert s["segments_with_matches"] >= 1
    assert s["total_matches"] >= 1
    assert s["section_specific_match_count"] >= 1


def test_glossary_segment_matches(client: TestClient) -> None:
    tjid = _job_with_parse(client)
    seg_id = client.post(f"/api/v1/translation/jobs/{tjid}/glossary-match").json()["data"]["segments"][0][
        "segment_id"
    ]
    r = client.get(f"/api/v1/segments/{seg_id}/glossary-matches")
    assert r.status_code == 200
    data = r.json()["data"]
    assert isinstance(data, list)
    if data:
        assert "forbidden_target_terms" in data[0]
        assert "preferred_target" in data[0]


def test_glossary_matches_before_run(client: TestClient) -> None:
    tjid = _job_with_parse(client)
    doc_id = client.post(f"/api/v1/translation/jobs/{tjid}/parse").json()["data"]["documents"][0]["id"]
    seg_id = client.get(f"/api/v1/documents/{doc_id}/segments").json()["data"][0]["id"]
    r = client.get(f"/api/v1/segments/{seg_id}/glossary-matches")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "glossary_match_not_run"


def test_glossary_match_unknown_job(client: TestClient) -> None:
    r = client.post("/api/v1/translation/jobs/missing/glossary-match")
    assert r.status_code == 404


def test_glossary_match_no_segments(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "a b",
            "client_external_id": "gloss2@example.com",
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
    g = client.post(f"/api/v1/translation/jobs/{tjid}/glossary-match")
    assert g.status_code == 400
    assert g.json()["detail"]["error"] == "no_segments_for_glossary_match"


def test_glossary_company_specific_preference(client: TestClient) -> None:
    """When client matches TSMC, company-specific glossary row wins over generic for the same term."""
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Chapter 1\n\nTSMC paragraph about wafers.\n\n",
            "client_name": "TSMC",
            "client_external_id": "tsmc-gloss@example.com",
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

    res = client.post(f"/api/v1/translation/jobs/{tjid}/glossary-match")
    assert res.status_code == 200
    found_tsmc = False
    found_paragraph_company = False
    for seg in res.json()["data"]["segments"]:
        for m in seg["matches"]:
            if m["source_term"] == "TSMC":
                assert m["company_specific"] is True
                assert m["glossary_entry_id"] == "gl-0002"
                found_tsmc = True
            if m["source_term"] == "paragraph":
                assert m["glossary_entry_id"] == "gl-0004"
                assert m["preferred_target"] == "段落（公司）"
                found_paragraph_company = True
    assert found_tsmc
    assert found_paragraph_company

    summary = client.get(f"/api/v1/translation/jobs/{tjid}/glossary-summary").json()["data"]
    assert summary["company_specific_match_count"] >= 2
