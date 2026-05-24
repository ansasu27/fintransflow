"""Quote HTTP routes (Operations Core)."""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import OperationsRepositoryDep
from app.api.v1.http_utils import run_operation
from app.operations_core.services import approvals as approvals_service
from app.operations_core.services import quotes as quotes_service
from app.shared.contracts import QuoteGenerate, QuoteResponse

router = APIRouter()


@router.post("/generate", response_model=QuoteResponse)
def generate_quote(payload: QuoteGenerate, repo: OperationsRepositoryDep) -> QuoteResponse:
    quote = quotes_service.generate_quote_from_request(repo, payload.quote_request_id)
    if quote is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "quote_request_not_found", "id": payload.quote_request_id},
        )
    return QuoteResponse(data=quote)


@router.post("/{quote_id}/approve", response_model=QuoteResponse)
def approve_quote(quote_id: str, repo: OperationsRepositoryDep) -> QuoteResponse:
    data = run_operation(lambda: approvals_service.approve_quote(repo, quote_id))
    return QuoteResponse(data=data)


@router.get("/{quote_id}", response_model=QuoteResponse)
def get_quote(quote_id: str, repo: OperationsRepositoryDep) -> QuoteResponse:
    quote = quotes_service.get_quote(repo, quote_id)
    if quote is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "quote_not_found", "id": quote_id},
        )
    return QuoteResponse(data=quote)
