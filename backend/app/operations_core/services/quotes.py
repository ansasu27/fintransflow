"""Quote generation and retrieval."""

from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import QuoteRead


def generate_quote_from_request(
    repo: MemoryOperationsRepository,
    quote_request_id: str,
) -> QuoteRead | None:
    """Build or return the quote for a quote request. `None` if the request does not exist."""
    return repo.upsert_quote_for_request(quote_request_id)


def get_quote(repo: MemoryOperationsRepository, quote_id: str) -> QuoteRead | None:
    return repo.get_quote(quote_id)
