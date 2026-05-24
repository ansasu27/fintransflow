"""Operations Core HTTP surface (legacy prefix).

The first vertical slice lives under dedicated routers:
`/quote-requests`, `/quotes`, `/projects` (see `app.api.v1.router`).

TODO: approvals, payments, orders, delivery, archive — delegating to
`app.operations_core.services`.
"""

from fastapi import APIRouter

router = APIRouter()
