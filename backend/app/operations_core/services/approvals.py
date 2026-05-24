"""Quote approval use-cases."""

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import QuoteRead


def approve_quote(repo: MemoryOperationsRepository, quote_id: str) -> QuoteRead:
    """Approve a generated quote; idempotent when already awaiting payment or approved."""
    quote = repo.approve_quote(quote_id)
    if quote is None:
        raise OperationsError(status_code=404, code="quote_not_found", message=quote_id)
    return quote
