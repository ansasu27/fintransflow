"""Translation Intelligence Core — parse pipeline HTTP routes."""

from fastapi import APIRouter

from app.api.deps import OperationsRepositoryDep
from app.api.v1.http_utils import run_operation
from app.shared.contracts import (
    DeliverTranslationJobResponse,
    DeliveryPreviewResponse,
    FinalizeTranslationJobResponse,
    GlossaryMatchRunResponse,
    GlossaryMatchesResponse,
    GlossarySummaryResponse,
    IntelParseResponse,
    IntelParseSummaryResponse,
    IntelSectionsResponse,
    IntelSegmentsResponse,
    QARunResponse,
    QASummaryResponse,
    ReviewQueueResponse,
    ReviewSummaryResponse,
    RevisionRunResponse,
    RevisionSummaryResponse,
    RoutingRunResponse,
    RoutingSummaryResponse,
    SegmentFinalResponse,
    SegmentQAResponse,
    SegmentReviewSubmissionResponse,
    SegmentReviewSubmit,
    SegmentRevisionResponse,
    SegmentRoutingResponse,
    SegmentTranslationResponse,
    TMCandidatesResponse,
    TMSearchResponse,
    TMSummaryResponse,
    TranslationGenerateResponse,
    TranslationSummaryResponse,
)
from app.translation_intel_core.services import delivery as delivery_service
from app.translation_intel_core.services import glossary_matching as glossary_matching_service
from app.translation_intel_core.services import human_review as human_review_service
from app.translation_intel_core.services import parse_pipeline as parse_pipeline_service
from app.translation_intel_core.services import qa_engine as qa_engine_service
from app.translation_intel_core.services import qe_routing as qe_routing_service
from app.translation_intel_core.services import revision as revision_service
from app.translation_intel_core.services import tm_retrieval as tm_retrieval_service
from app.translation_intel_core.services import translation_generation as translation_generation_service

translation_router = APIRouter()
documents_router = APIRouter()
segments_router = APIRouter()


@translation_router.post("/jobs/{translation_job_id}/parse", response_model=IntelParseResponse)
def parse_translation_job(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> IntelParseResponse:
    data = run_operation(
        lambda: parse_pipeline_service.parse_from_translation_job(repo, translation_job_id)
    )
    return IntelParseResponse(data=data)


@translation_router.get("/jobs/{translation_job_id}/parse-summary", response_model=IntelParseSummaryResponse)
def get_parse_summary(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> IntelParseSummaryResponse:
    data = run_operation(
        lambda: parse_pipeline_service.get_parse_summary(repo, translation_job_id)
    )
    return IntelParseSummaryResponse(data=data)


@documents_router.get("/{document_id}/sections", response_model=IntelSectionsResponse)
def list_document_sections(
    document_id: str,
    repo: OperationsRepositoryDep,
) -> IntelSectionsResponse:
    data = run_operation(lambda: parse_pipeline_service.list_document_sections(repo, document_id))
    return IntelSectionsResponse(data=data)


@documents_router.get("/{document_id}/segments", response_model=IntelSegmentsResponse)
def list_document_segments(
    document_id: str,
    repo: OperationsRepositoryDep,
) -> IntelSegmentsResponse:
    data = run_operation(lambda: parse_pipeline_service.list_document_segments(repo, document_id))
    return IntelSegmentsResponse(data=data)


@translation_router.post("/jobs/{translation_job_id}/tm-search", response_model=TMSearchResponse)
def tm_search(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> TMSearchResponse:
    data = run_operation(lambda: tm_retrieval_service.run_tm_search(repo, translation_job_id))
    return TMSearchResponse(data=data)


@translation_router.get("/jobs/{translation_job_id}/tm-summary", response_model=TMSummaryResponse)
def tm_summary(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> TMSummaryResponse:
    data = run_operation(lambda: tm_retrieval_service.get_tm_summary(repo, translation_job_id))
    return TMSummaryResponse(data=data)


@segments_router.get("/{segment_id}/tm-candidates", response_model=TMCandidatesResponse)
def list_segment_tm_candidates(
    segment_id: str,
    repo: OperationsRepositoryDep,
) -> TMCandidatesResponse:
    data = run_operation(lambda: tm_retrieval_service.get_tm_segment_candidates(repo, segment_id))
    return TMCandidatesResponse(data=data)


@translation_router.post(
    "/jobs/{translation_job_id}/glossary-match",
    response_model=GlossaryMatchRunResponse,
)
def glossary_match(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> GlossaryMatchRunResponse:
    data = run_operation(
        lambda: glossary_matching_service.run_glossary_match(repo, translation_job_id)
    )
    return GlossaryMatchRunResponse(data=data)


@translation_router.get(
    "/jobs/{translation_job_id}/glossary-summary",
    response_model=GlossarySummaryResponse,
)
def glossary_summary(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> GlossarySummaryResponse:
    data = run_operation(
        lambda: glossary_matching_service.get_glossary_summary(repo, translation_job_id)
    )
    return GlossarySummaryResponse(data=data)


@segments_router.get("/{segment_id}/glossary-matches", response_model=GlossaryMatchesResponse)
def list_segment_glossary_matches(
    segment_id: str,
    repo: OperationsRepositoryDep,
) -> GlossaryMatchesResponse:
    data = run_operation(
        lambda: glossary_matching_service.get_glossary_matches_for_segment(repo, segment_id)
    )
    return GlossaryMatchesResponse(data=data)


@translation_router.post("/jobs/{translation_job_id}/generate", response_model=TranslationGenerateResponse)
def generate_translations(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> TranslationGenerateResponse:
    data = run_operation(
        lambda: translation_generation_service.run_translation_generate(repo, translation_job_id)
    )
    return TranslationGenerateResponse(data=data)


@translation_router.get(
    "/jobs/{translation_job_id}/translation-summary",
    response_model=TranslationSummaryResponse,
)
def translation_summary(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> TranslationSummaryResponse:
    data = run_operation(
        lambda: translation_generation_service.get_translation_summary(repo, translation_job_id)
    )
    return TranslationSummaryResponse(data=data)


@segments_router.get("/{segment_id}/translation", response_model=SegmentTranslationResponse)
def get_segment_translation(
    segment_id: str,
    repo: OperationsRepositoryDep,
) -> SegmentTranslationResponse:
    data = run_operation(
        lambda: translation_generation_service.get_segment_translation(repo, segment_id)
    )
    return SegmentTranslationResponse(data=data)


@translation_router.post("/jobs/{translation_job_id}/qa", response_model=QARunResponse)
def run_translation_qa(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> QARunResponse:
    data = run_operation(lambda: qa_engine_service.run_qa(repo, translation_job_id))
    return QARunResponse(data=data)


@translation_router.get(
    "/jobs/{translation_job_id}/qa-summary",
    response_model=QASummaryResponse,
)
def translation_qa_summary(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> QASummaryResponse:
    data = run_operation(lambda: qa_engine_service.get_qa_summary(repo, translation_job_id))
    return QASummaryResponse(data=data)


@segments_router.get("/{segment_id}/qa", response_model=SegmentQAResponse)
def get_segment_qa_result(
    segment_id: str,
    repo: OperationsRepositoryDep,
) -> SegmentQAResponse:
    data = run_operation(lambda: qa_engine_service.get_segment_qa(repo, segment_id))
    return SegmentQAResponse(data=data)


@translation_router.post("/jobs/{translation_job_id}/revise", response_model=RevisionRunResponse)
def run_translation_revision(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> RevisionRunResponse:
    data = run_operation(lambda: revision_service.run_revision(repo, translation_job_id))
    return RevisionRunResponse(data=data)


@translation_router.get(
    "/jobs/{translation_job_id}/revision-summary",
    response_model=RevisionSummaryResponse,
)
def translation_revision_summary(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> RevisionSummaryResponse:
    data = run_operation(lambda: revision_service.get_revision_summary(repo, translation_job_id))
    return RevisionSummaryResponse(data=data)


@segments_router.get("/{segment_id}/revision", response_model=SegmentRevisionResponse)
def get_segment_revision_result(
    segment_id: str,
    repo: OperationsRepositoryDep,
) -> SegmentRevisionResponse:
    data = run_operation(lambda: revision_service.get_segment_revision(repo, segment_id))
    return SegmentRevisionResponse(data=data)


@translation_router.post("/jobs/{translation_job_id}/route", response_model=RoutingRunResponse)
def run_translation_routing(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> RoutingRunResponse:
    data = run_operation(lambda: qe_routing_service.run_routing(repo, translation_job_id))
    return RoutingRunResponse(data=data)


@translation_router.get(
    "/jobs/{translation_job_id}/routing-summary",
    response_model=RoutingSummaryResponse,
)
def translation_routing_summary(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> RoutingSummaryResponse:
    data = run_operation(lambda: qe_routing_service.get_routing_summary(repo, translation_job_id))
    return RoutingSummaryResponse(data=data)


@segments_router.get("/{segment_id}/routing", response_model=SegmentRoutingResponse)
def get_segment_routing_result(
    segment_id: str,
    repo: OperationsRepositoryDep,
) -> SegmentRoutingResponse:
    data = run_operation(lambda: qe_routing_service.get_segment_routing(repo, segment_id))
    return SegmentRoutingResponse(data=data)


@translation_router.get(
    "/jobs/{translation_job_id}/review-queue",
    response_model=ReviewQueueResponse,
)
def get_review_queue(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> ReviewQueueResponse:
    data = run_operation(lambda: human_review_service.get_review_queue(repo, translation_job_id))
    return ReviewQueueResponse(data=data)


@segments_router.post(
    "/{segment_id}/review",
    response_model=SegmentReviewSubmissionResponse,
)
def submit_segment_review(
    segment_id: str,
    payload: SegmentReviewSubmit,
    repo: OperationsRepositoryDep,
) -> SegmentReviewSubmissionResponse:
    data = run_operation(lambda: human_review_service.submit_segment_review(repo, segment_id, payload))
    return SegmentReviewSubmissionResponse(data=data)


@segments_router.get("/{segment_id}/final", response_model=SegmentFinalResponse)
def get_segment_final_translation(
    segment_id: str,
    repo: OperationsRepositoryDep,
) -> SegmentFinalResponse:
    data = run_operation(lambda: human_review_service.get_segment_final(repo, segment_id))
    return SegmentFinalResponse(data=data)


@translation_router.get(
    "/jobs/{translation_job_id}/review-summary",
    response_model=ReviewSummaryResponse,
)
def get_review_summary(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> ReviewSummaryResponse:
    data = run_operation(lambda: human_review_service.get_review_summary(repo, translation_job_id))
    return ReviewSummaryResponse(data=data)


@translation_router.post(
    "/jobs/{translation_job_id}/finalize",
    response_model=FinalizeTranslationJobResponse,
)
def post_finalize_translation_job(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> FinalizeTranslationJobResponse:
    data = run_operation(lambda: human_review_service.finalize_translation_job(repo, translation_job_id))
    return FinalizeTranslationJobResponse(data=data)


@translation_router.get(
    "/jobs/{translation_job_id}/delivery-preview",
    response_model=DeliveryPreviewResponse,
)
def get_delivery_preview(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> DeliveryPreviewResponse:
    data = run_operation(lambda: delivery_service.get_delivery_preview(repo, translation_job_id))
    return DeliveryPreviewResponse(data=data)


@translation_router.post(
    "/jobs/{translation_job_id}/deliver",
    response_model=DeliverTranslationJobResponse,
)
def post_deliver_translation_job(
    translation_job_id: str,
    repo: OperationsRepositoryDep,
) -> DeliverTranslationJobResponse:
    data = run_operation(lambda: delivery_service.deliver_translation_job(repo, translation_job_id))
    return DeliverTranslationJobResponse(data=data)
