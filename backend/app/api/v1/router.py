"""Aggregate v1 routes. TODO: add auth, rate limits, versioning policy."""

from fastapi import APIRouter

from app.api.v1 import intel, operations, orders, payments, projects, quote_requests, quotes, translation_intel

api_router = APIRouter()
api_router.include_router(operations.router, prefix="/operations", tags=["operations-core"])
api_router.include_router(translation_intel.router, prefix="/translation-intel", tags=["translation-intel-core"])
api_router.include_router(intel.translation_router, prefix="/translation", tags=["translation-intel"])
api_router.include_router(intel.documents_router, prefix="/documents", tags=["translation-intel"])
api_router.include_router(intel.segments_router, prefix="/segments", tags=["translation-intel"])

api_router.include_router(quote_requests.router, prefix="/quote-requests", tags=["quote-requests"])
api_router.include_router(quotes.router, prefix="/quotes", tags=["quotes"])
api_router.include_router(payments.router, prefix="/payments", tags=["payments"])
api_router.include_router(orders.router, prefix="/orders", tags=["orders"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
