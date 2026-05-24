"""FastAPI entrypoint. TODO: middleware, observability, exception handlers."""

from fastapi import FastAPI

from app.api.v1.router import api_router
from app.config import settings

app = FastAPI(title=settings.app_name)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health")
def health() -> dict[str, str]:
    # TODO: dependency checks (DB, queue) when wired
    return {"status": "ok"}
