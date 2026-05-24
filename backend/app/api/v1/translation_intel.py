"""Translation Intelligence Core HTTP surface.

TODO: routes for ingest, parse/OCR, segment, TM/glossary, MT/revision,
QA, QE routing, review queue, assembly — delegating to
`app.translation_intel_core.services`.
"""

from fastapi import APIRouter

router = APIRouter()
