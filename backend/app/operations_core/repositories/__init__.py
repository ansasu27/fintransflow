"""Persistence adapters for the Operations Core.

TODO: replace `memory` with PostgreSQL repositories (SQLAlchemy/async session, migrations).
"""

from app.operations_core.repositories.memory import MemoryOperationsRepository

__all__ = ["MemoryOperationsRepository"]
