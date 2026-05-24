"""Revision / post-edit stub (after QA)."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_operations_repository
from app.main import app
from app.operations_core.repositories.memory import MemoryOperationsRepository, _SegmentTranslationRow

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
def client() -> TestClient:
    repo = MemoryOperationsRepository()
    app.dependency_overrides[get_operations_repository] = lambda: repo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _job_through_qa(client: TestClient) -> str:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": (
                "Chapter 1\n\nIntro paragraph one.\n\nChapter 2\n\nMore body here."
            ),
            "client_external_id": "rev@example.com",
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
    return tjid


def test_revision_run_summary_segment_and_idempotency(client: TestClient) -> None:
    tjid = _job_through_qa(client)

    sm = client.get(f"/api/v1/translation/jobs/{tjid}/revision-summary")
    assert sm.status_code == 404
    assert sm.json()["detail"]["error"] == "revision_not_run"

    rv = client.post(f"/api/v1/translation/jobs/{tjid}/revise")
    assert rv.status_code == 200
    body = rv.json()["data"]
    assert body["translation_job_id"] == tjid
    assert len(body["segments"]) >= 1

    rv2 = client.post(f"/api/v1/translation/jobs/{tjid}/revise")
    assert rv2.json() == rv.json()

    sm2 = client.get(f"/api/v1/translation/jobs/{tjid}/revision-summary")
    assert sm2.status_code == 200
    s = sm2.json()["data"]
    assert s["translation_job_id"] == tjid
    assert s["segment_count"] == s["revised_count"] + s["unchanged_count"]
    assert s["high_risk_left_untouched_count"] >= 0

    seg_id = body["segments"][0]["segment_id"]
    sr = client.get(f"/api/v1/segments/{seg_id}/revision")
    assert sr.status_code == 200
    row = sr.json()["data"]
    assert row["segment_id"] == seg_id
    assert "revised_translation" in row
    assert isinstance(row["revision_actions"], list)
    assert isinstance(row["revision_notes"], list)


def test_revision_requires_qa(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Ch\n\nHello.",
            "client_external_id": "rev2@example.com",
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
    res = client.post(f"/api/v1/translation/jobs/{tjid}/revise")
    assert res.status_code == 404
    assert res.json()["detail"]["error"] == "qa_not_run"


def test_revision_requires_generation(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Ch\n\nHello.",
            "client_external_id": "rev3@example.com",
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
    res = client.post(f"/api/v1/translation/jobs/{tjid}/revise")
    assert res.status_code == 404
    assert res.json()["detail"]["error"] == "translation_generation_not_run"


def test_segment_revision_before_run(client: TestClient) -> None:
    tjid = _job_through_qa(client)
    doc_id = client.post(f"/api/v1/translation/jobs/{tjid}/parse").json()["data"]["documents"][0]["id"]
    seg_id = client.get(f"/api/v1/documents/{doc_id}/segments").json()["data"][0]["id"]
    r = client.get(f"/api/v1/segments/{seg_id}/revision")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "revision_not_run"


def test_revision_unknown_job(client: TestClient) -> None:
    r = client.post("/api/v1/translation/jobs/missing/revise")
    assert r.status_code == 404


def test_high_risk_segment_skipped() -> None:
    repo = MemoryOperationsRepository()
    app.dependency_overrides[get_operations_repository] = lambda: repo
    try:
        with TestClient(app) as client:
            r = client.post(
                "/api/v1/quote-requests",
                json={
                    "source_lang": "zh",
                    "target_lang": "en",
                    "document_text": "S\n\nCount 7777 in 2024.",
                    "client_external_id": "rev4@example.com",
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
                json={"file_name": "z.docx", "mime_type": DOCX_MIME, "source_type": "client_upload"},
            )
            client.post(f"/api/v1/projects/{pid}/classify-files")
            client.post(f"/api/v1/projects/{pid}/enqueue-translation")
            tjid = client.get(f"/api/v1/projects/{pid}/translation-job").json()["data"]["id"]
            client.post(f"/api/v1/translation/jobs/{tjid}/parse")
            client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
            client.post(f"/api/v1/translation/jobs/{tjid}/generate")

            doc_id = client.post(f"/api/v1/translation/jobs/{tjid}/parse").json()["data"]["documents"][0]["id"]
            segs = client.get(f"/api/v1/documents/{doc_id}/segments").json()["data"]
            sid = next(s["id"] for s in segs if "7777" in s["text"])
            tr = repo.translation_get_for_segment(sid)
            assert tr is not None
            repo.translation_store_for_segment(
                sid,
                _SegmentTranslationRow(
                    segment_id=tr.segment_id,
                    target_text=tr.target_text.replace("7777", "1"),
                    generation_mode=tr.generation_mode,
                    provider_name=tr.provider_name,
                    used_tm_entry_id=tr.used_tm_entry_id,
                    applied_glossary_term_ids=list(tr.applied_glossary_term_ids),
                    result_source=tr.result_source,
                ),
            )
            client.post(f"/api/v1/translation/jobs/{tjid}/qa")

            client.post(f"/api/v1/translation/jobs/{tjid}/revise")
            rev = client.get(f"/api/v1/segments/{sid}/revision").json()["data"]
            assert rev["revision_applied"] is False
            assert "skipped_high_risk_qa" in rev["revision_actions"]
            summary = client.get(f"/api/v1/translation/jobs/{tjid}/revision-summary").json()["data"]
            assert summary["high_risk_left_untouched_count"] >= 1
    finally:
        app.dependency_overrides.clear()
