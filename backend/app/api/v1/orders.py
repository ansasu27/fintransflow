"""Order HTTP routes (Operations Core)."""

from fastapi import APIRouter

from app.api.deps import OperationsRepositoryDep
from app.api.v1.http_utils import run_operation
from app.operations_core.services import orders as orders_service
from app.shared.contracts import OrderResponse

router = APIRouter()


@router.post("/from-quote/{quote_id}", response_model=OrderResponse)
def create_order_from_quote(quote_id: str, repo: OperationsRepositoryDep) -> OrderResponse:
    data = run_operation(lambda: orders_service.create_order_from_quote(repo, quote_id))
    return OrderResponse(data=data)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: str, repo: OperationsRepositoryDep) -> OrderResponse:
    data = run_operation(lambda: orders_service.get_order(repo, order_id))
    return OrderResponse(data=data)
