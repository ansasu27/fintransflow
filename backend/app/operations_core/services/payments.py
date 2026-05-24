"""Mock payment checkout and confirmation."""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import PaymentRead, PaymentStatus, QuoteStatus


def mock_checkout(repo: MemoryOperationsRepository, quote_id: str) -> PaymentRead:
    """Create or reuse a checkout payment for a quote that is awaiting payment."""
    quote = repo.get_quote(quote_id)
    if quote is None:
        raise OperationsError(status_code=404, code="quote_not_found", message=quote_id)
    if quote.status != QuoteStatus.AWAITING_PAYMENT:
        raise OperationsError(
            status_code=400,
            code="quote_not_awaiting_payment",
            message="Checkout is only available while the quote awaits payment.",
        )
    payment = repo.create_or_get_checkout_payment(quote_id)
    if payment is None:
        raise OperationsError(status_code=404, code="quote_not_found", message=quote_id)
    return payment


def confirm_payment(repo: MemoryOperationsRepository, payment_id: str, *, success: bool) -> PaymentRead:
    """Confirm mock payment; idempotent when already paid with success=true."""
    existing = repo.get_payment(payment_id)
    if existing is None:
        raise OperationsError(status_code=404, code="payment_not_found", message=payment_id)

    if existing.status == PaymentStatus.PAID and not success:
        raise OperationsError(
            status_code=409,
            code="payment_already_paid",
            message="Cannot fail a payment that is already paid.",
        )
    if existing.status == PaymentStatus.FAILED and success:
        raise OperationsError(
            status_code=409,
            code="payment_already_failed",
            message="Cannot pay a failed checkout; start a new mock checkout.",
        )
    if existing.status == PaymentStatus.PAID and success:
        return existing

    updated = repo.apply_payment_confirmation(payment_id, success=success)
    if updated is None:
        raise OperationsError(status_code=404, code="payment_not_found", message=payment_id)
    return updated
