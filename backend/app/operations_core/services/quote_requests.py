"""Quote request use-cases."""

from uuid import uuid4

from app.operations_core.repositories.memory import MemoryOperationsRepository
from app.shared.contracts import QuoteRequestCreate, QuoteRequestRead


def _effective_client_external_id(payload: QuoteRequestCreate) -> str:
    if payload.client_external_id and payload.client_external_id.strip():
        return payload.client_external_id.strip()
    return f"anon-{uuid4()}"


def create_quote_request(
    repo: MemoryOperationsRepository,
    payload: QuoteRequestCreate,
) -> QuoteRequestRead:
    return repo.insert_quote_request(
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
        document_text=payload.document_text,
        client_name=payload.client_name,
        client_external_id=_effective_client_external_id(payload),
    )


def get_quote_request(
    repo: MemoryOperationsRepository,
    quote_request_id: str,
) -> QuoteRequestRead | None:
    return repo.get_quote_request(quote_request_id)
