"""Order creation from quotes."""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import OrderRead, QuoteStatus


def create_order_from_quote(repo: MemoryOperationsRepository, quote_id: str) -> OrderRead:
    """Create an order for an approved quote; enforces payment when required."""
    quote = repo.get_quote(quote_id)
    if quote is None:
        raise OperationsError(status_code=404, code="quote_not_found", message=quote_id)

    if quote.status == QuoteStatus.GENERATED:
        raise OperationsError(
            status_code=400,
            code="quote_not_approved",
            message="Quote must be approved before creating an order.",
        )

    if quote.status == QuoteStatus.AWAITING_PAYMENT:
        raise OperationsError(
            status_code=400,
            code="payment_required_unpaid",
            message="Quote is awaiting payment; complete mock checkout before creating an order.",
        )

    if quote.status != QuoteStatus.APPROVED:
        raise OperationsError(
            status_code=400,
            code="quote_not_approved",
            message="Quote is not in an order-eligible state.",
        )

    if quote.payment_required and not repo.quote_has_paid_payment(quote_id):
        raise OperationsError(
            status_code=400,
            code="payment_required_unpaid",
            message="A paid mock checkout is required before order creation for this client.",
        )

    order = repo.insert_order_from_quote(quote_id)
    if order is None:
        raise OperationsError(status_code=404, code="quote_not_found", message=quote_id)
    return order


def get_order(repo: MemoryOperationsRepository, order_id: str) -> OrderRead:
    order = repo.get_order(order_id)
    if order is None:
        raise OperationsError(status_code=404, code="order_not_found", message=order_id)
    return order
