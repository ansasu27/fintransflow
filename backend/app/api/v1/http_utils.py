"""Small helpers for v1 route handlers."""

from collections.abc import Callable
from typing import TypeVar

from fastapi import HTTPException

from app.operations_core.errors import OperationsError

T = TypeVar("T")


def run_operation(fn: Callable[[], T]) -> T:
    """Execute a service callable and map `OperationsError` to HTTP."""
    try:
        return fn()
    except OperationsError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e
