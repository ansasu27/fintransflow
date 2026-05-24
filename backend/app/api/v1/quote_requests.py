"""Quote request HTTP routes (Operations Core)."""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import OperationsRepositoryDep
from app.operations_core.services import quote_requests as quote_requests_service
from app.shared.contracts import QuoteRequestCreate, QuoteRequestResponse

router = APIRouter()


@router.post(
    "",
    response_model=QuoteRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_quote_request(
    payload: QuoteRequestCreate,
    repo: OperationsRepositoryDep,
) -> QuoteRequestResponse:
    data = quote_requests_service.create_quote_request(repo, payload)
    return QuoteRequestResponse(data=data)


@router.get("/{quote_request_id}", response_model=QuoteRequestResponse)
def get_quote_request(quote_request_id: str, repo: OperationsRepositoryDep) -> QuoteRequestResponse:
    found = quote_requests_service.get_quote_request(repo, quote_request_id)
    if found is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "quote_request_not_found", "id": quote_request_id},
        )
    return QuoteRequestResponse(data=found)
