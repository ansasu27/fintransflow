"""Mock payment HTTP routes (Operations Core)."""

from fastapi import APIRouter

from app.api.deps import OperationsRepositoryDep
from app.api.v1.http_utils import run_operation
from app.operations_core.services import payments as payments_service
from app.shared.contracts import PaymentConfirm, PaymentMockCheckout, PaymentResponse

router = APIRouter()


@router.post("/mock-checkout", response_model=PaymentResponse)
def mock_checkout(payload: PaymentMockCheckout, repo: OperationsRepositoryDep) -> PaymentResponse:
    data = run_operation(lambda: payments_service.mock_checkout(repo, payload.quote_id))
    return PaymentResponse(data=data)


@router.post("/{payment_id}/confirm", response_model=PaymentResponse)
def confirm_payment(
    payment_id: str,
    payload: PaymentConfirm,
    repo: OperationsRepositoryDep,
) -> PaymentResponse:
    data = run_operation(
        lambda: payments_service.confirm_payment(repo, payment_id, success=payload.success)
    )
    return PaymentResponse(data=data)
