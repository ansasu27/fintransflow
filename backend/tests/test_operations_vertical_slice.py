"""End-to-end Operations Core slice (in-memory repository)."""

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


def _new_quote_and_id(client: TestClient, *, client_external_id: str) -> tuple[str, str]:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "zh",
            "target_lang": "en",
            "document_text": "one two three four five",
            "client_name": "Demo Co",
            "client_external_id": client_external_id,
        },
    )
    assert r.status_code == 201
    qr_id = r.json()["data"]["id"]
    g = client.post("/api/v1/quotes/generate", json={"quote_request_id": qr_id})
    assert g.status_code == 200
    quote_id = g.json()["data"]["id"]
    return qr_id, quote_id


def test_quote_zh_source_exposes_character_billing_units(client: TestClient) -> None:
    _, quote_id = _new_quote_and_id(client, client_external_id="zh-units@example.com")
    g = client.get(f"/api/v1/quotes/{quote_id}")
    assert g.status_code == 200
    data = g.json()["data"]
    assert data["unit_type"] == "character"
    assert data["unit_count"] == 5
    assert data["word_count"] == data["unit_count"]


def test_quote_en_source_exposes_word_billing_units(client: TestClient) -> None:
    r = client.post(
        "/api/v1/quote-requests",
        json={
            "source_lang": "en",
            "target_lang": "zh",
            "document_text": "alpha beta gamma",
            "client_name": "Demo Co",
            "client_external_id": "en-units@example.com",
        },
    )
    assert r.status_code == 201
    qr_id = r.json()["data"]["id"]
    g = client.post("/api/v1/quotes/generate", json={"quote_request_id": qr_id})
    assert g.status_code == 200
    data = g.json()["data"]
    assert data["unit_type"] == "word"
    assert data["unit_count"] == 3
    assert data["word_count"] == 3


def test_operations_vertical_slice_new_client_payment_then_order(client: TestClient) -> None:
    _, quote_id = _new_quote_and_id(client, client_external_id="newclient@example.com")

    ap = client.post(f"/api/v1/quotes/{quote_id}/approve")
    assert ap.status_code == 200
    assert ap.json()["data"]["status"] == "awaiting_payment"
    assert ap.json()["data"]["payment_required"] is True

    ap2 = client.post(f"/api/v1/quotes/{quote_id}/approve")
    assert ap2.status_code == 200
    assert ap2.json()["data"]["status"] == "awaiting_payment"

    co = client.post("/api/v1/payments/mock-checkout", json={"quote_id": quote_id})
    assert co.status_code == 200
    pay = co.json()["data"]
    assert pay["status"] == "pending"
    payment_id = pay["id"]

    co2 = client.post("/api/v1/payments/mock-checkout", json={"quote_id": quote_id})
    assert co2.status_code == 200
    assert co2.json()["data"]["id"] == payment_id

    bad_order = client.post(f"/api/v1/orders/from-quote/{quote_id}")
    assert bad_order.status_code == 400
    assert bad_order.json()["detail"]["error"] == "payment_required_unpaid"

    cf = client.post(f"/api/v1/payments/{payment_id}/confirm", json={"success": True})
    assert cf.status_code == 200
    assert cf.json()["data"]["status"] == "paid"

    gq = client.get(f"/api/v1/quotes/{quote_id}")
    assert gq.json()["data"]["status"] == "approved"

    ord_r = client.post(f"/api/v1/orders/from-quote/{quote_id}")
    assert ord_r.status_code == 200
    order_id = ord_r.json()["data"]["id"]

    ord2 = client.post(f"/api/v1/orders/from-quote/{quote_id}")
    assert ord2.status_code == 200
    assert ord2.json()["data"]["id"] == order_id

    pr = client.post(f"/api/v1/projects/from-order/{order_id}", json={})
    assert pr.status_code == 200
    proj = pr.json()["data"]
    assert proj["status"] == "created"
    assert proj["quote_id"] == quote_id
    assert proj["order_id"] == order_id
    project_id = proj["id"]

    wf = client.get(f"/api/v1/projects/{project_id}/workflow")
    assert wf.status_code == 200
    assert wf.json()["data"]["status"] == "created"

    p1 = client.patch(
        f"/api/v1/projects/{project_id}/status",
        json={"status": "preprocessing"},
    )
    assert p1.status_code == 200
    assert p1.json()["data"]["status"] == "preprocessing"

    bad_patch = client.patch(
        f"/api/v1/projects/{project_id}/status",
        json={"status": "in_translation"},
    )
    assert bad_patch.status_code == 400
    assert bad_patch.json()["detail"]["error"] == "invalid_status_transition"


def test_returning_client_approves_without_payment(client: TestClient) -> None:
    """After one completed order, same client_external_id skips awaiting_payment on next quote."""
    cid = "returning@example.com"
    _, q1 = _new_quote_and_id(client, client_external_id=cid)
    client.post(f"/api/v1/quotes/{q1}/approve")
    pay = client.post("/api/v1/payments/mock-checkout", json={"quote_id": q1}).json()["data"]
    client.post(f"/api/v1/payments/{pay['id']}/confirm", json={"success": True})
    o1 = client.post(f"/api/v1/orders/from-quote/{q1}").json()["data"]["id"]
    client.post(f"/api/v1/projects/from-order/{o1}", json={})

    _, q2 = _new_quote_and_id(client, client_external_id=cid)
    ap = client.post(f"/api/v1/quotes/{q2}/approve")
    assert ap.status_code == 200
    assert ap.json()["data"]["status"] == "approved"
    assert ap.json()["data"]["payment_required"] is False

    ord_r = client.post(f"/api/v1/orders/from-quote/{q2}")
    assert ord_r.status_code == 200


def test_cannot_create_order_from_unapproved_quote(client: TestClient) -> None:
    _, quote_id = _new_quote_and_id(client, client_external_id="unapproved@example.com")
    r = client.post(f"/api/v1/orders/from-quote/{quote_id}")
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "quote_not_approved"


def test_cannot_create_order_when_payment_unpaid(client: TestClient) -> None:
    _, quote_id = _new_quote_and_id(client, client_external_id="unpaid@example.com")
    client.post(f"/api/v1/quotes/{quote_id}/approve")
    r = client.post(f"/api/v1/orders/from-quote/{quote_id}")
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "payment_required_unpaid"


def test_quote_request_not_found(client: TestClient) -> None:
    r = client.post("/api/v1/quotes/generate", json={"quote_request_id": "missing"})
    assert r.status_code == 404


def test_project_order_not_found(client: TestClient) -> None:
    r = client.post("/api/v1/projects/from-order/nonexistent-order", json={})
    assert r.status_code == 404
