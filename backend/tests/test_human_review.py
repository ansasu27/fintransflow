"""Human review queue and translation job finalization."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_operations_repository
from app.main import app
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import ProjectWorkflowStatus

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture
def client() -> TestClient:
    repo = MemoryOperationsRepository()
    app.dependency_overrides[get_operations_repository] = lambda: repo
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _through_routing(client: TestClient) -> str:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "Chapter 1\n\nIntro paragraph one.\n\nChapter 2\n\nMore body here.",
            "client_external_id": "hr@example.com",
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
    client.post(f"/api/v1/translation/jobs/{tjid}/route")
    return tjid


def test_review_queue_and_summary(client: TestClient) -> None:
    tjid = _through_routing(client)

    q = client.get(f"/api/v1/translation/jobs/{tjid}/review-queue")
    assert q.status_code == 200
    body = q.json()["data"]
    assert body["translation_job_id"] == tjid
    for item in body["items"]:
        assert item["routing_label"] in ("review", "high_risk")

    sm = client.get(f"/api/v1/translation/jobs/{tjid}/review-summary")
    assert sm.status_code == 200
    s = sm.json()["data"]
    assert s["total_review_items"] == len(body["items"])
    assert s["pending_count"] == s["total_review_items"]


def test_finalize_blocked_until_submissions(client: TestClient) -> None:
    tjid = _through_routing(client)
    queue = client.get(f"/api/v1/translation/jobs/{tjid}/review-queue").json()["data"]["items"]
    assert len(queue) >= 1

    fin = client.post(f"/api/v1/translation/jobs/{tjid}/finalize")
    assert fin.status_code == 400
    assert fin.json()["detail"]["error"] == "reviews_incomplete"

    for item in queue:
        r = client.post(
            f"/api/v1/segments/{item['segment_id']}/review",
            json={"final_translation": item["revised_translation"], "review_notes": "ok", "approved": True},
        )
        assert r.status_code == 200

    fin2 = client.post(f"/api/v1/translation/jobs/{tjid}/finalize")
    assert fin2.status_code == 200
    out = fin2.json()["data"]
    assert out["translation_job"]["status"] == "completed"
    assert out["project"]["status"] == ProjectWorkflowStatus.READY_FOR_DELIVERY.value

    fin3 = client.post(f"/api/v1/translation/jobs/{tjid}/finalize")
    assert fin3.json() == fin2.json()


def test_segment_final_and_submission_errors(client: TestClient) -> None:
    tjid = _through_routing(client)
    route = client.post(f"/api/v1/translation/jobs/{tjid}/route").json()["data"]["segments"]
    rev_seg = next(s["segment_id"] for s in route if s["routing_label"] in ("review", "high_risk"))
    pass_seg = next((s["segment_id"] for s in route if s["routing_label"] == "pass"), None)

    if pass_seg is not None:
        bad = client.post(
            f"/api/v1/segments/{pass_seg}/review",
            json={"final_translation": "x", "review_notes": "", "approved": True},
        )
        assert bad.status_code == 400
        assert bad.json()["detail"]["error"] == "segment_not_in_review_queue"

        f0 = client.get(f"/api/v1/segments/{pass_seg}/final")
        assert f0.status_code == 200
        assert f0.json()["data"]["finalized"] is False

    f1 = client.get(f"/api/v1/segments/{rev_seg}/final")
    assert f1.status_code == 404
    assert f1.json()["detail"]["error"] == "review_not_submitted"

    client.post(
        f"/api/v1/segments/{rev_seg}/review",
        json={"final_translation": "edited text for review", "review_notes": "note", "approved": True},
    )
    f2 = client.get(f"/api/v1/segments/{rev_seg}/final")
    assert f2.status_code == 200
    assert f2.json()["data"]["final_translation"] == "edited text for review"


def test_review_queue_requires_routing(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "A\n\nB.",
            "client_external_id": "hr2@example.com",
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
    client.post(f"/api/v1/translation/jobs/{tjid}/parse")
    client.post(f"/api/v1/translation/jobs/{tjid}/tm-search")
    client.post(f"/api/v1/translation/jobs/{tjid}/generate")
    client.post(f"/api/v1/translation/jobs/{tjid}/qa")
    client.post(f"/api/v1/translation/jobs/{tjid}/revise")

    q = client.get(f"/api/v1/translation/jobs/{tjid}/review-queue")
    assert q.status_code == 404
    assert q.json()["detail"]["error"] == "routing_not_run"
