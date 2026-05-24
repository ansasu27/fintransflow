"""QA engine v1 (deterministic checks on segment translations)."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_operations_repository
from app.main import app
from app.operations_core.repositories.memory import MemoryOperationsRepository, _SegmentTranslationRow


@pytest.fixture
def client() -> TestClient:
    repo = MemoryOperationsRepository()
    app.dependency_overrides[get_operations_repository] = lambda: repo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _job_ready_for_qa(client: TestClient) -> str:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": (
                "Chapter 1\n\nIntro paragraph one.\n\nChapter 2\n\nRevenue 100 in 2023 was 50%.\n\n"
                "Chapter 3\n\nShort."
            ),
            "client_external_id": "qa@example.com",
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
    return tjid


def test_qa_run_summary_segment_and_idempotency(client: TestClient) -> None:
    tjid = _job_ready_for_qa(client)

    sm = client.get(f"/api/v1/translation/jobs/{tjid}/qa-summary")
    assert sm.status_code == 404
    assert sm.json()["detail"]["error"] == "qa_not_run"

    qa = client.post(f"/api/v1/translation/jobs/{tjid}/qa")
    assert qa.status_code == 200
    body = qa.json()["data"]
    assert body["translation_job_id"] == tjid
    assert len(body["segments"]) >= 1

    qa2 = client.post(f"/api/v1/translation/jobs/{tjid}/qa")
    assert qa2.json() == qa.json()

    sm2 = client.get(f"/api/v1/translation/jobs/{tjid}/qa-summary")
    assert sm2.status_code == 200
    s = sm2.json()["data"]
    assert s["translation_job_id"] == tjid
    assert s["segment_count"] == s["checked_count"]
    assert s["pass_count"] + s["review_count"] + s["high_risk_count"] == s["segment_count"]

    seg_id = body["segments"][0]["segment_id"]
    sq = client.get(f"/api/v1/segments/{seg_id}/qa")
    assert sq.status_code == 200
    row = sq.json()["data"]
    assert row["segment_id"] == seg_id
    assert "glossary_violation_count" in row
    assert row["status"] in ("pass", "review", "high_risk")


def test_qa_requires_translation_generation(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Chapter 1\n\nHello world.",
            "client_external_id": "qa2@example.com",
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
    q = client.post(f"/api/v1/translation/jobs/{tjid}/qa")
    assert q.status_code == 404
    assert q.json()["detail"]["error"] == "translation_generation_not_run"


def test_segment_qa_before_run(client: TestClient) -> None:
    tjid = _job_ready_for_qa(client)
    doc_id = client.post(f"/api/v1/translation/jobs/{tjid}/parse").json()["data"]["documents"][0]["id"]
    seg_id = client.get(f"/api/v1/documents/{doc_id}/segments").json()["data"][0]["id"]
    r = client.get(f"/api/v1/segments/{seg_id}/qa")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "qa_not_run"


def test_qa_unknown_job(client: TestClient) -> None:
    r = client.post("/api/v1/translation/jobs/missing/qa")
    assert r.status_code == 404


def test_glossary_violations_increase_when_preferred_missing(client: TestClient) -> None:
    """Glossary expects preferred_target substrings in target_text."""
    tjid = _job_ready_for_qa(client)
    client.post(f"/api/v1/translation/jobs/{tjid}/qa")
    summary = client.get(f"/api/v1/translation/jobs/{tjid}/qa-summary").json()["data"]
    assert summary["glossary_violation_count"] >= 1


def test_numeric_mismatch_flags_high_risk() -> None:
    """After tweaking stored target text, plain-number QA should mark high_risk."""
    repo = MemoryOperationsRepository()
    app.dependency_overrides[get_operations_repository] = lambda: repo
    try:
        with TestClient(app) as client:
            r = client.post(
                "/api/v1/quote-requests",
                json={
                    "source_lang": "zh",
                    "target_lang": "en",
                    "document_text": "Section\n\nCount 9999 items in 2024.",
                    "client_external_id": "qa3@example.com",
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
                json={"file_name": "n.docx", "mime_type": DOCX_MIME, "source_type": "client_upload"},
            )
            client.post(f"/api/v1/projects/{pid}/classify-files")
            client.post(f"/api/v1/projects/{pid}/enqueue-translation")
            tjid = client.get(f"/api/v1/projects/{pid}/translation-job").json()["data"]["id"]
            client.post(f"/api/v1/translation/jobs/{tjid}/parse")
            client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
            client.post(f"/api/v1/translation/jobs/{tjid}/generate")

            doc_id = client.post(f"/api/v1/translation/jobs/{tjid}/parse").json()["data"]["documents"][0]["id"]
            segs = client.get(f"/api/v1/documents/{doc_id}/segments").json()["data"]
            target_seg = next(s for s in segs if "9999" in s["text"])
            sid = target_seg["id"]
            tr = repo.translation_get_for_segment(sid)
            assert tr is not None
            repo.translation_store_for_segment(
                sid,
                _SegmentTranslationRow(
                    segment_id=tr.segment_id,
                    target_text=tr.target_text.replace("9999", "1"),
                    generation_mode=tr.generation_mode,
                    provider_name=tr.provider_name,
                    used_tm_entry_id=tr.used_tm_entry_id,
                    applied_glossary_term_ids=list(tr.applied_glossary_term_ids),
                    result_source=tr.result_source,
                ),
            )

            rows = client.post(f"/api/v1/translation/jobs/{tjid}/qa").json()["data"]["segments"]
            hit = next(s for s in rows if s["segment_id"] == sid)
            assert hit["number_mismatch"] is True
            assert hit["status"] == "high_risk"
    finally:
        app.dependency_overrides.clear()
