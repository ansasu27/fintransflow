"""Shared Pydantic contracts (Operations Core vertical slice + future cross-core DTOs)."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

# --- Operations: quote request -------------------------------------------------


class QuoteRequestStatus(str, Enum):
    """Lifecycle for a client quote request (in-memory prototype)."""

    RECEIVED = "received"
    QUOTED = "quoted"  # a quote has been generated from this request


class QuoteRequestCreate(BaseModel):
    """Payload to open a new quote request."""

    source_lang: str = Field(default="zh", examples=["zh"])
    target_lang: str = Field(default="en", examples=["en"])
    document_text: str = Field(
        ...,
        description="Plain text used for billing unit estimation (words or characters by source language / script).",
    )
    client_name: str | None = Field(default=None, description="Optional client label.")
    client_external_id: str | None = Field(
        default=None,
        description=(
            "Stable client key (e.g. billing email). If omitted, a one-off anonymous id is "
            "assigned so the client is always treated as 'new' for payment rules."
        ),
    )


class QuoteRequestRead(BaseModel):
    """Stored quote request returned by the API."""

    id: str
    source_lang: str
    target_lang: str
    document_text: str
    client_name: str | None
    client_external_id: str
    status: QuoteRequestStatus
    created_at: datetime


# --- Operations: quote ---------------------------------------------------------


class QuoteStatus(str, Enum):
    GENERATED = "generated"
    AWAITING_PAYMENT = "awaiting_payment"
    APPROVED = "approved"


class QuoteGenerate(BaseModel):
    """Select which quote request to price."""

    quote_request_id: str


class QuoteRead(BaseModel):
    id: str
    quote_request_id: str
    unit_count: int = Field(description="Billable units used for total_amount = unit_count × unit_price.")
    unit_type: Literal["word", "character"] = Field(
        description="Whether unit_count is whitespace-delimited words or character-style units.",
    )
    word_count: int = Field(
        description="Same as unit_count. Kept for backward-compatible API consumers.",
    )
    unit_price: float
    currency: str
    total_amount: float
    status: QuoteStatus
    payment_required: bool
    created_at: datetime


# --- Operations: payment ------------------------------------------------------


class PaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"


class PaymentMockCheckout(BaseModel):
    """Start a mock checkout for a quote that is awaiting payment."""

    quote_id: str


class PaymentConfirm(BaseModel):
    """Simulate PSP callback: succeed or fail the payment."""

    success: bool = Field(description="If true, mark paid; otherwise mark failed.")


class PaymentRead(BaseModel):
    id: str
    quote_id: str
    amount: float
    currency: str
    status: PaymentStatus
    created_at: datetime


# --- Operations: order ----------------------------------------------------------


class OrderStatus(str, Enum):
    CREATED = "created"


class OrderRead(BaseModel):
    id: str
    quote_id: str
    client_external_id: str
    status: OrderStatus
    created_at: datetime


# --- Operations: project workflow --------------------------------------------


class ProjectWorkflowStatus(str, Enum):
    CREATED = "created"
    PREPROCESSING = "preprocessing"
    READY_FOR_TRANSLATION = "ready_for_translation"
    IN_TRANSLATION = "in_translation"
    IN_REVIEW = "in_review"
    READY_FOR_DELIVERY = "ready_for_delivery"
    DELIVERED = "delivered"
    CLOSED = "closed"


class ProjectCreateFromOrder(BaseModel):
    title: str | None = Field(
        default=None,
        description="If omitted, a default title is derived from the order id.",
    )


class ProjectRead(BaseModel):
    id: str
    order_id: str
    quote_id: str
    title: str
    status: ProjectWorkflowStatus
    created_at: datetime


class ProjectWorkflowRead(BaseModel):
    """Workflow-focused projection (same fields as project for this prototype)."""

    id: str
    order_id: str
    quote_id: str
    title: str
    status: ProjectWorkflowStatus
    created_at: datetime


class ProjectStatusUpdate(BaseModel):
    status: ProjectWorkflowStatus


# --- Operations: project files & intake (metadata-only; no binary upload yet) ---


class FileSourceType(str, Enum):
    """How the file entered the system (prototype taxonomy)."""

    CLIENT_UPLOAD = "client_upload"
    EMAIL = "email"
    API = "api"
    OTHER = "other"


class ProjectFileCreate(BaseModel):
    """Register a file for a project using metadata only (no blob storage yet)."""

    file_name: str
    mime_type: str
    source_type: FileSourceType = FileSourceType.CLIENT_UPLOAD
    text_extractable: bool | None = Field(
        default=None,
        description="Hint for PDFs: True if text layer exists. Ignored for non-PDF.",
    )


class ProjectFileRead(BaseModel):
    id: str
    project_id: str
    file_name: str
    mime_type: str
    source_type: str
    text_extractable: bool | None
    created_at: datetime


class FileClassificationKind(str, Enum):
    DOCX = "docx"
    PDF_TEXT = "pdf_text"
    PDF_SCANNED = "pdf_scanned"
    IMAGE = "image"
    UNKNOWN = "unknown"


class ClassifiedFileRead(BaseModel):
    file_id: str
    kind: FileClassificationKind
    ocr_required: bool
    extractable_text: bool


class PreprocessingJobStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REVIEW_REQUIRED = "review_required"


class PreprocessingJobRead(BaseModel):
    id: str
    project_id: str
    status: PreprocessingJobStatus
    created_at: datetime
    updated_at: datetime


class ClassifyFilesResult(BaseModel):
    """Outcome of classifying all project files plus automation snapshot."""

    classified: list[ClassifiedFileRead]
    preprocessing_job: PreprocessingJobRead
    project: ProjectRead


# --- Operations: translation job orchestration (hand-off to Translation Intel) ---


class TranslationJobStatus(str, Enum):
    """Mock translation pipeline state until real workers exist."""

    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class TranslationJobRead(BaseModel):
    id: str
    project_id: str
    status: TranslationJobStatus
    created_at: datetime
    updated_at: datetime


class ResolveReviewBlockResult(BaseModel):
    """After manual OCR/review resolution."""

    project: ProjectRead
    preprocessing_job: PreprocessingJobRead


class OperationsSummaryRead(BaseModel):
    """Combined Operations Core snapshot for dashboards."""

    project: ProjectRead
    files: list[ProjectFileRead]
    classifications: list[ClassifiedFileRead]
    preprocessing_job: PreprocessingJobRead | None
    translation_job: TranslationJobRead | None


# --- Translation Intelligence: parse pipeline (documents -> sections -> segments) ---


class IntelDocumentRead(BaseModel):
    """Parsed logical document produced from a translation job (no binary fetch yet)."""

    id: str
    translation_job_id: str
    project_id: str
    title: str
    source_uri: str | None = Field(
        default=None,
        description="TODO: S3/GCS URI once binaries are stored; null uses quote-request mock text.",
    )
    mock_text_source: str = Field(
        description="Where mock text came from: quote_request, project_file, or placeholder.",
    )
    created_at: datetime


class IntelSectionRead(BaseModel):
    id: str
    document_id: str
    section_order: int
    heading: str | None
    heading_level: int | None = None


class IntelSegmentRead(BaseModel):
    id: str
    document_id: str
    section_id: str
    segment_order: int
    text: str
    is_table: bool = False
    ocr_confidence: float | None = Field(
        default=None,
        description="Null when text is not from OCR; 0.0–1.0 when OCR pipeline supplies scores.",
    )


class IntelParseResult(BaseModel):
    """Outcome of POST .../parse (idempotent)."""

    translation_job: TranslationJobRead
    documents: list[IntelDocumentRead]


class IntelParseSummaryRead(BaseModel):
    translation_job: TranslationJobRead
    documents: list[IntelDocumentRead]
    section_count: int
    segment_count: int


# --- Translation Intelligence: translation memory (retrieval stub) -----------


class TMMatchType(str, Enum):
    """How a TM row was matched to a segment (semantic reserved for future vectors)."""

    EXACT = "exact"
    FUZZY = "fuzzy"
    SEMANTIC = "semantic"


class TMCandidateRead(BaseModel):
    """A single translation-memory candidate for a segment."""

    id: str
    segment_id: str
    tm_entry_id: str
    source_text: str
    target_text: str
    score: float
    match_type: TMMatchType
    company: str | None = None
    year: int | None = None
    section_type: str | None = None


class TMSegmentSearchItem(BaseModel):
    segment_id: str
    candidates: list[TMCandidateRead]


class TMSearchRead(BaseModel):
    """Result of POST .../tm-search (idempotent)."""

    translation_job_id: str
    segments: list[TMSegmentSearchItem]


class TMSummaryRead(BaseModel):
    """Aggregate TM retrieval stats for a translation job."""

    translation_job_id: str
    segment_count: int
    segments_with_matches: int
    exact_match_count: int
    fuzzy_match_count: int
    semantic_match_count: int


# --- Translation Intelligence: glossary (substring match stub) ----------------


class GlossaryMatchRead(BaseModel):
    """A single glossary hit against a segment (constraints for downstream MT)."""

    id: str
    segment_id: str
    glossary_entry_id: str
    source_term: str
    preferred_target: str
    forbidden_target_terms: list[str] = Field(default_factory=list)
    company_specific: bool = False
    section_specific: bool = False


class GlossarySegmentMatchItem(BaseModel):
    segment_id: str
    matches: list[GlossaryMatchRead]


class GlossaryMatchRunRead(BaseModel):
    """Result of POST .../glossary-match (idempotent)."""

    translation_job_id: str
    segments: list[GlossarySegmentMatchItem]


class GlossarySummaryRead(BaseModel):
    """Aggregate glossary matching stats for a translation job."""

    translation_job_id: str
    segment_count: int
    segments_with_matches: int
    total_matches: int
    company_specific_match_count: int
    section_specific_match_count: int


# --- Translation Intelligence: initial MT (stub) ------------------------------


class TranslationGenerationMode(str, Enum):
    """How the target text was produced for a segment."""

    TM_EXACT = "tm_exact"
    TM_FUZZY = "tm_fuzzy"
    MODEL_GENERATED = "model_generated"


class TranslationResultSource(str, Enum):
    """Observability: which path produced the stored target_text (orthogonal to generation_mode for MT)."""

    TM_EXACT = "tm_exact"
    TM_FUZZY = "tm_fuzzy"
    OPENAI_SUCCESS = "openai_success"
    MOCK_FALLBACK = "mock_fallback"
    INVALID_LIVE_OUTPUT = "invalid_live_output"
    MOCK_DETERMINISTIC = "mock_deterministic"


class SegmentTranslationRead(BaseModel):
    """Initial translation for one segment (no revision / QA yet)."""

    segment_id: str
    target_text: str
    generation_mode: TranslationGenerationMode
    provider_name: str
    used_tm_entry_id: str | None = None
    applied_glossary_term_ids: list[str] = Field(default_factory=list)
    result_source: TranslationResultSource = Field(
        description=(
            "Actual code path that produced target_text (e.g. OpenAI success vs mock fallback after error, "
            "or invalid_live_output when the model returned text in the wrong script for en/zh targets)."
        ),
    )
    provider_error_kind: str | None = Field(
        default=None,
        description=(
            "When result_source is mock_fallback or invalid_live_output on the OpenAI provider path, "
            "a coarse category for debugging: authentication_error, timeout, network_error, malformed_request, "
            "malformed_response, model_not_found, rate_limit, server_error, invalid_live_script, unknown."
        ),
    )
    provider_error_message: str | None = Field(
        default=None,
        description="Sanitized one-line explanation for operators (no API keys or Authorization headers).",
    )


class TranslationGenerateRunRead(BaseModel):
    """Result of POST .../generate (idempotent)."""

    translation_job_id: str
    segments: list[SegmentTranslationRead]


class TranslationSummaryRead(BaseModel):
    """Aggregate stats after POST .../generate."""

    translation_job_id: str
    segment_count: int
    generated_count: int
    missing_count: int
    tm_exact_used_count: int
    tm_fuzzy_used_count: int
    model_generated_count: int


# --- Translation Intelligence: QA v1 (deterministic checks) --------------------


class QASegmentStatus(str, Enum):
    """Per-segment QA outcome (routing / revision not implemented yet)."""

    PASS = "pass"
    REVIEW = "review"
    HIGH_RISK = "high_risk"


class SegmentQARead(BaseModel):
    """Structured QA for one segment translation."""

    segment_id: str
    glossary_violation_count: int
    number_mismatch: bool
    percent_mismatch: bool
    omission_risk: bool
    format_risk: bool
    status: QASegmentStatus


class QARunRead(BaseModel):
    """Result of POST .../qa (idempotent)."""

    translation_job_id: str
    segments: list[SegmentQARead]


class QASummaryRead(BaseModel):
    """Aggregate QA stats for a translation job."""

    translation_job_id: str
    segment_count: int
    checked_count: int
    glossary_violation_count: int
    number_mismatch_count: int
    percent_mismatch_count: int
    omission_risk_count: int
    pass_count: int
    review_count: int
    high_risk_count: int


# --- Translation Intelligence: revision (post-edit stub) ----------------------


class SegmentRevisionRead(BaseModel):
    """Revised text and audit metadata for one segment (QE/routing not implemented)."""

    segment_id: str
    revised_translation: str
    revision_applied: bool
    revision_actions: list[str] = Field(default_factory=list)
    revision_notes: list[str] = Field(default_factory=list)


class RevisionRunRead(BaseModel):
    """Result of POST .../revise (idempotent)."""

    translation_job_id: str
    segments: list[SegmentRevisionRead]


class RevisionSummaryRead(BaseModel):
    """Aggregate revision stats for a translation job."""

    translation_job_id: str
    segment_count: int
    revised_count: int
    unchanged_count: int
    glossary_fixed_count: int
    high_risk_left_untouched_count: int


# --- Translation Intelligence: QE / routing (baseline) -----------------------


class RoutingLabel(str, Enum):
    """Segment disposition after QA + revision (human queue not wired yet)."""

    PASS = "pass"
    REVIEW = "review"
    HIGH_RISK = "high_risk"


class SegmentRoutingRead(BaseModel):
    """Deterministic routing decision for one segment."""

    segment_id: str
    routing_label: RoutingLabel
    requires_human_review: bool
    routing_reasons: list[str] = Field(default_factory=list)
    risk_score: float | None = None


class RoutingRunRead(BaseModel):
    """Result of POST .../route (idempotent)."""

    translation_job_id: str
    segments: list[SegmentRoutingRead]


class RoutingSummaryRead(BaseModel):
    """Aggregate routing stats for a translation job."""

    translation_job_id: str
    segment_count: int
    pass_count: int
    review_count: int
    high_risk_count: int
    human_review_required_count: int


# --- Translation Intelligence: human review queue + finalization --------------


class ReviewQueueItemRead(BaseModel):
    """One segment awaiting or eligible for human review (review / high_risk only)."""

    segment_id: str
    source_text: str
    routing_label: RoutingLabel
    revised_translation: str
    routing_reasons: list[str] = Field(default_factory=list)
    risk_score: float | None = None


class ReviewQueueRead(BaseModel):
    """Segments that require manual review before delivery."""

    translation_job_id: str
    items: list[ReviewQueueItemRead]


class SegmentReviewSubmit(BaseModel):
    """Human submission for a queued segment (identity tracked later)."""

    final_translation: str = Field(..., min_length=1)
    review_notes: str = ""
    approved: bool = True


class SegmentReviewSubmissionRead(BaseModel):
    """Stored outcome of POST .../segments/{id}/review."""

    segment_id: str
    final_translation: str
    review_notes: str
    approved: bool
    reviewed_at: datetime


class SegmentFinalRead(BaseModel):
    """Deliverable text for a segment (after routing; finalized snapshot after job finalize)."""

    segment_id: str
    final_translation: str
    finalized: bool = Field(
        default=False,
        description="True once the parent translation job has been finalized.",
    )


class ReviewSummaryRead(BaseModel):
    """Progress of human review for a translation job."""

    translation_job_id: str
    total_review_items: int
    pending_count: int
    reviewed_count: int
    approved_count: int


class FinalizeTranslationJobRead(BaseModel):
    """Translation job completion and project readiness for delivery."""

    translation_job: TranslationJobRead
    project: ProjectRead


# --- Translation Intelligence: delivery (preview + handoff) --------------------


class DeliveryPreviewSegmentRead(BaseModel):
    """One segment's deliverable text in job order (0-based order_index)."""

    segment_id: str
    order_index: int
    final_translation: str


class DeliveryPreviewRead(BaseModel):
    """Ordered final outputs for client delivery preview (binary export later)."""

    translation_job_id: str
    ready_for_delivery: bool
    segments: list[DeliveryPreviewSegmentRead]


class DeliverTranslationJobRead(BaseModel):
    """Project marked delivered after prerequisites are met."""

    translation_job: TranslationJobRead
    project: ProjectRead


class ProjectDeliveryStatusRead(BaseModel):
    """Operations + Translation Intel handoff snapshot for a project."""

    project_id: str
    project_status: ProjectWorkflowStatus
    translation_job_status: TranslationJobStatus | None
    ready_for_delivery: bool
    delivered: bool


# --- Consistent JSON envelopes (`{"data": ...}`) -------------------------------


class QuoteRequestResponse(BaseModel):
    data: QuoteRequestRead


class QuoteResponse(BaseModel):
    data: QuoteRead


class PaymentResponse(BaseModel):
    data: PaymentRead


class OrderResponse(BaseModel):
    data: OrderRead


class ProjectResponse(BaseModel):
    data: ProjectRead


class ProjectWorkflowResponse(BaseModel):
    data: ProjectWorkflowRead


class ProjectFileResponse(BaseModel):
    data: ProjectFileRead


class ProjectFilesListResponse(BaseModel):
    data: list[ProjectFileRead]


class PreprocessingJobResponse(BaseModel):
    data: PreprocessingJobRead


class ClassifyFilesResponse(BaseModel):
    data: ClassifyFilesResult


class TranslationJobResponse(BaseModel):
    data: TranslationJobRead


class ResolveReviewBlockResponse(BaseModel):
    data: ResolveReviewBlockResult


class OperationsSummaryResponse(BaseModel):
    data: OperationsSummaryRead


class IntelParseResponse(BaseModel):
    data: IntelParseResult


class IntelParseSummaryResponse(BaseModel):
    data: IntelParseSummaryRead


class IntelSectionsResponse(BaseModel):
    data: list[IntelSectionRead]


class IntelSegmentsResponse(BaseModel):
    data: list[IntelSegmentRead]


class TMSearchResponse(BaseModel):
    data: TMSearchRead


class TMCandidatesResponse(BaseModel):
    data: list[TMCandidateRead]


class TMSummaryResponse(BaseModel):
    data: TMSummaryRead


class GlossaryMatchRunResponse(BaseModel):
    data: GlossaryMatchRunRead


class GlossaryMatchesResponse(BaseModel):
    data: list[GlossaryMatchRead]


class GlossarySummaryResponse(BaseModel):
    data: GlossarySummaryRead


class TranslationGenerateResponse(BaseModel):
    data: TranslationGenerateRunRead


class SegmentTranslationResponse(BaseModel):
    data: SegmentTranslationRead


class TranslationSummaryResponse(BaseModel):
    data: TranslationSummaryRead


class QARunResponse(BaseModel):
    data: QARunRead


class SegmentQAResponse(BaseModel):
    data: SegmentQARead


class QASummaryResponse(BaseModel):
    data: QASummaryRead


class RevisionRunResponse(BaseModel):
    data: RevisionRunRead


class SegmentRevisionResponse(BaseModel):
    data: SegmentRevisionRead


class RevisionSummaryResponse(BaseModel):
    data: RevisionSummaryRead


class RoutingRunResponse(BaseModel):
    data: RoutingRunRead


class SegmentRoutingResponse(BaseModel):
    data: SegmentRoutingRead


class RoutingSummaryResponse(BaseModel):
    data: RoutingSummaryRead


class ReviewQueueResponse(BaseModel):
    data: ReviewQueueRead


class SegmentReviewSubmissionResponse(BaseModel):
    data: SegmentReviewSubmissionRead


class SegmentFinalResponse(BaseModel):
    data: SegmentFinalRead


class ReviewSummaryResponse(BaseModel):
    data: ReviewSummaryRead


class FinalizeTranslationJobResponse(BaseModel):
    data: FinalizeTranslationJobRead


class DeliveryPreviewResponse(BaseModel):
    data: DeliveryPreviewRead


class DeliverTranslationJobResponse(BaseModel):
    data: DeliverTranslationJobRead


class ProjectDeliveryStatusResponse(BaseModel):
    data: ProjectDeliveryStatusRead


# TODO(operations): add ErrorBody / problem+json for consistent error responses.
