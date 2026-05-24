"""FastAPI dependencies (DB sessions, auth, settings)."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.operations_core.repositories.memory import MemoryOperationsRepository


@lru_cache
def _operations_repository_singleton() -> MemoryOperationsRepository:
    # TODO: replace singleton memory store with per-request PostgreSQL session + repository.
    return MemoryOperationsRepository()


def get_operations_repository() -> MemoryOperationsRepository:
    """Operations Core repository (in-memory until PostgreSQL is wired)."""
    return _operations_repository_singleton()


OperationsRepositoryDep = Annotated[
    MemoryOperationsRepository,
    Depends(get_operations_repository),
]
