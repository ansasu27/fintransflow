"""In-memory fake store for Operations Core (development / vertical slice).

TODO: Replace with PostgreSQL:
  - Use a session-scoped repository bound to SQLAlchemy `AsyncSession`.
  - Map tables: quote_requests, quotes, payments, orders, projects, project_files,
    file_classifications, preprocessing_jobs, translation_jobs with FKs and indexes.
  - Replace `str` UUIDs with DB-generated IDs if desired; keep API stable.
  - Add migrations (Alembic) and connection pooling from settings.

TODO: Integrate object storage (S3/GCS) for binary blobs; this layer stores metadata only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from typing import Literal
from uuid import uuid4

from app.shared.intake_metadata import strip_intake_metadata_block
from app.shared.quote_sizing import estimate_billing_units
from app.shared.contracts import (
    ClassifiedFileRead,
    FileClassificationKind,
    GlossaryMatchRead,
    IntelDocumentRead,
    IntelSectionRead,
    IntelSegmentRead,
    OrderRead,
    OrderStatus,
    PaymentRead,
    PaymentStatus,
    PreprocessingJobRead,
    PreprocessingJobStatus,
    ProjectFileRead,
    ProjectRead,
    ProjectWorkflowStatus,
    QuoteRead,
    QuoteRequestRead,
    QASegmentStatus,
    QuoteRequestStatus,
    QuoteStatus,
    RoutingLabel,
    SegmentQARead,
    SegmentReviewSubmissionRead,
    SegmentRevisionRead,
    SegmentRoutingRead,
    SegmentTranslationRead,
    TMCandidateRead,
    TMMatchType,
    TranslationGenerationMode,
    TranslationResultSource,
    TranslationJobRead,
    TranslationJobStatus,
)


@dataclass
class _QuoteRequestRow:
    id: str
    source_lang: str
    target_lang: str
    document_text: str
    client_name: str | None
    client_external_id: str
    status: QuoteRequestStatus
    created_at: datetime


@dataclass
class _QuoteRow:
    id: str
    quote_request_id: str
    unit_count: int
    unit_type: Literal["word", "character"]
    unit_price: float
    currency: str
    total_amount: float
    status: QuoteStatus
    payment_required: bool
    created_at: datetime


@dataclass
class _PaymentRow:
    id: str
    quote_id: str
    amount: float
    currency: str
    status: PaymentStatus
    created_at: datetime


@dataclass
class _OrderRow:
    id: str
    quote_id: str
    client_external_id: str
    status: OrderStatus
    created_at: datetime


@dataclass
class _ProjectRow:
    id: str
    order_id: str
    quote_id: str
    title: str
    status: ProjectWorkflowStatus
    created_at: datetime


@dataclass
class _ProjectFileRow:
    id: str
    project_id: str
    file_name: str
    mime_type: str
    source_type: str
    text_extractable: bool | None
    created_at: datetime


@dataclass
class _FileClassificationRow:
    file_id: str
    kind: FileClassificationKind
    ocr_required: bool
    extractable_text: bool
    classified_at: datetime


@dataclass
class _PreprocessingJobRow:
    id: str
    project_id: str
    status: PreprocessingJobStatus
    created_at: datetime
    updated_at: datetime


@dataclass
class _TranslationJobRow:
    id: str
    project_id: str
    status: TranslationJobStatus
    created_at: datetime
    updated_at: datetime


@dataclass
class _IntelDocumentRow:
    id: str
    translation_job_id: str
    project_id: str
    title: str
    source_uri: str | None
    mock_text_source: str
    created_at: datetime


@dataclass
class _IntelSectionRow:
    id: str
    document_id: str
    section_order: int
    heading: str
    heading_level: int | None


@dataclass
class _IntelSegmentRow:
    id: str
    document_id: str
    section_id: str
    segment_order: int
    text: str
    is_table: bool
    ocr_confidence: float | None


@dataclass
class _TMCandidateRow:
    id: str
    segment_id: str
    tm_entry_id: str
    source_text: str
    target_text: str
    score: float
    match_type: TMMatchType
    company: str | None
    year: int | None
    section_type: str | None


@dataclass
class _GlossaryMatchRow:
    id: str
    segment_id: str
    glossary_entry_id: str
    source_term: str
    preferred_target: str
    forbidden_target_terms: list[str]
    company_specific: bool
    section_specific: bool


@dataclass
class _SegmentTranslationRow:
    segment_id: str
    target_text: str
    generation_mode: TranslationGenerationMode
    provider_name: str
    used_tm_entry_id: str | None
    applied_glossary_term_ids: list[str]
    result_source: TranslationResultSource
    provider_error_kind: str | None = None
    provider_error_message: str | None = None


@dataclass
class _SegmentQARow:
    segment_id: str
    glossary_violation_count: int
    number_mismatch: bool
    percent_mismatch: bool
    omission_risk: bool
    format_risk: bool
    status: QASegmentStatus


@dataclass
class _SegmentRevisionRow:
    segment_id: str
    revised_translation: str
    revision_applied: bool
    revision_actions: list[str]
    revision_notes: list[str]


@dataclass
class _SegmentRoutingRow:
    segment_id: str
    routing_label: RoutingLabel
    requires_human_review: bool
    routing_reasons: list[str]
    risk_score: float | None


@dataclass
class _SegmentReviewSubmissionRow:
    segment_id: str
    final_translation: str
    review_notes: str
    approved: bool
    reviewed_at: datetime


def _default_tm_corpus() -> list[dict[str, object]]:
    """Seed TM rows for in-memory retrieval (replace with DB + FAISS later)."""
    return [
        {
            "id": "tm-0001",
            "source_text": "Intro paragraph one.",
            "target_text": "Intro paragraph one.",
            "company": "TSMC",
            "year": 2023,
            "section_type": "mda",
        },
        {
            "id": "tm-0002",
            "source_text": "Intro paragraph two.",
            "target_text": "Intro paragraph two.",
            "company": "TSMC",
            "year": 2023,
            "section_type": "mda",
        },
        {
            "id": "tm-0003",
            "source_text": "More body here.",
            "target_text": "More body here.",
            "company": "TSMC",
            "year": 2022,
            "section_type": "financial",
        },
        {
            "id": "tm-0004",
            "source_text": "Revenue increased year over year.",
            "target_text": "Revenue increased year over year.",
            "company": "TSMC",
            "year": 2023,
            "section_type": "financial",
        },
        {
            "id": "tm-0005",
            "source_text": "Risk factors include market volatility.",
            "target_text": "Risk factors include market volatility.",
            "company": "TSMC",
            "year": 2023,
            "section_type": "risk",
        },
    ]


def _default_glossary_corpus() -> list[dict[str, object]]:
    """Seed glossary rows for in-memory substring matching.

    TODO: Replace with PostgreSQL glossary_entries scoped by tenant/client and language pair.
    """
    return [
        {
            "id": "gl-0001",
            "source_lang": "zh",
            "target_lang": "en",
            "source_term": "paragraph",
            "preferred_target": "段落",
            "forbidden_target_terms": ["para graph"],
            "company": None,
            "section_type": None,
        },
        {
            "id": "gl-0002",
            "source_lang": "zh",
            "target_lang": "en",
            "source_term": "TSMC",
            "preferred_target": "Taiwan Semiconductor Manufacturing Company",
            "forbidden_target_terms": ["Taiwan Semi"],
            "company": "TSMC",
            "section_type": None,
        },
        {
            "id": "gl-0003",
            "source_lang": "zh",
            "target_lang": "en",
            "source_term": "More",
            "preferred_target": "更多",
            "forbidden_target_terms": [],
            "company": None,
            "section_type": "chapter",
        },
        {
            "id": "gl-0004",
            "source_lang": "zh",
            "target_lang": "en",
            "source_term": "paragraph",
            "preferred_target": "段落（公司）",
            "forbidden_target_terms": [],
            "company": "TSMC",
            "section_type": None,
        },
    ]


class MemoryOperationsRepository:
    """Thread-safe in-memory stand-in for a relational store."""

    DEFAULT_UNIT_PRICE = 0.05
    DEFAULT_CURRENCY = "USD"

    def __init__(self) -> None:
        self._lock = Lock()
        self._quote_requests: dict[str, _QuoteRequestRow] = {}
        self._quotes: dict[str, _QuoteRow] = {}
        self._quote_request_id_to_quote_id: dict[str, str] = {}
        self._payments: dict[str, _PaymentRow] = {}
        self._orders: dict[str, _OrderRow] = {}
        self._quote_id_to_order_id: dict[str, str] = {}
        self._projects: dict[str, _ProjectRow] = {}
        self._order_id_to_project_id: dict[str, str] = {}
        # Clients who have had at least one order created (returning-customer signal).
        self._clients_with_any_order: set[str] = set()
        # Project files & preprocessing (metadata-only intake).
        self._project_files: dict[str, _ProjectFileRow] = {}
        self._project_id_to_file_ids: dict[str, list[str]] = {}
        self._file_classifications: dict[str, _FileClassificationRow] = {}
        self._preprocessing_jobs_by_project: dict[str, _PreprocessingJobRow] = {}
        self._translation_jobs: dict[str, _TranslationJobRow] = {}
        self._project_id_to_translation_job_id: dict[str, str] = {}
        # Translation Intelligence parse graph (documents -> sections -> segments).
        # TODO: Move to a dedicated TI store or PostgreSQL schema with FK to translation_jobs.
        self._intel_documents: dict[str, _IntelDocumentRow] = {}
        self._translation_job_to_intel_document_ids: dict[str, list[str]] = {}
        self._intel_sections: dict[str, _IntelSectionRow] = {}
        self._document_to_section_ids: dict[str, list[str]] = {}
        self._intel_segments: dict[str, _IntelSegmentRow] = {}
        self._document_to_segment_ids: dict[str, list[str]] = {}
        # Translation memory (stub corpus + per-segment retrieval cache).
        # TODO: Replace corpus with PostgreSQL tm_units + vector index (FAISS/pgvector).
        self._tm_corpus: list[dict[str, object]] = list(_default_tm_corpus())
        self._segment_tm_candidates: dict[str, list[_TMCandidateRow]] = {}
        self._tm_search_complete_jobs: set[str] = set()
        # Glossary (stub corpus + per-segment match cache).
        # TODO: Replace corpus with PostgreSQL glossary_entries + CRUD management APIs.
        self._glossary_corpus: list[dict[str, object]] = list(_default_glossary_corpus())
        self._segment_glossary_matches: dict[str, list[_GlossaryMatchRow]] = {}
        self._glossary_match_complete_jobs: set[str] = set()
        # Initial segment translations (stub; replace with PostgreSQL + LLM run records).
        self._segment_translations: dict[str, _SegmentTranslationRow] = {}
        self._translation_generation_complete_jobs: set[str] = set()
        # QA v1 per-segment results (stub; replace with PostgreSQL + semantic QA runs).
        self._segment_qa: dict[str, _SegmentQARow] = {}
        self._qa_complete_jobs: set[str] = set()
        # Post-edit revision (stub; replace with PostgreSQL + LLM revision runs).
        self._segment_revisions: dict[str, _SegmentRevisionRow] = {}
        self._revision_complete_jobs: set[str] = set()
        # QE / routing (stub; replace with PostgreSQL + ML risk scores).
        self._segment_routing: dict[str, _SegmentRoutingRow] = {}
        self._routing_complete_jobs: set[str] = set()
        # Human review + finalized segment text (TODO: PostgreSQL + reviewer identity).
        self._segment_review_submissions: dict[str, _SegmentReviewSubmissionRow] = {}
        self._segment_final_snapshot: dict[str, str] = {}

    # --- quote requests ---

    def insert_quote_request(
        self,
        *,
        source_lang: str,
        target_lang: str,
        document_text: str,
        client_name: str | None,
        client_external_id: str,
    ) -> QuoteRequestRead:
        with self._lock:
            new_id = str(uuid4())
            now = datetime.now(timezone.utc)
            row = _QuoteRequestRow(
                id=new_id,
                source_lang=source_lang,
                target_lang=target_lang,
                document_text=document_text,
                client_name=client_name,
                client_external_id=client_external_id,
                status=QuoteRequestStatus.RECEIVED,
                created_at=now,
            )
            self._quote_requests[new_id] = row
            return _quote_request_to_read(row)

    def get_quote_request(self, quote_request_id: str) -> QuoteRequestRead | None:
        with self._lock:
            row = self._quote_requests.get(quote_request_id)
            return _quote_request_to_read(row) if row else None

    # --- quotes ---

    def upsert_quote_for_request(self, quote_request_id: str) -> QuoteRead | None:
        """Return existing quote for this request, or create one from the request text."""
        with self._lock:
            if quote_request_id not in self._quote_requests:
                return None
            existing_quote_id = self._quote_request_id_to_quote_id.get(quote_request_id)
            if existing_quote_id:
                q = self._quotes[existing_quote_id]
                return _quote_to_read(q)

            qr = self._quote_requests[quote_request_id]
            doc = strip_intake_metadata_block(qr.document_text)
            units, utype = estimate_billing_units(doc, qr.source_lang)
            total = round(units * self.DEFAULT_UNIT_PRICE, 2)
            new_quote_id = str(uuid4())
            now = datetime.now(timezone.utc)
            quote = _QuoteRow(
                id=new_quote_id,
                quote_request_id=quote_request_id,
                unit_count=units,
                unit_type=utype,
                unit_price=self.DEFAULT_UNIT_PRICE,
                currency=self.DEFAULT_CURRENCY,
                total_amount=total,
                status=QuoteStatus.GENERATED,
                payment_required=False,
                created_at=now,
            )
            self._quotes[new_quote_id] = quote
            self._quote_request_id_to_quote_id[quote_request_id] = new_quote_id
            qr.status = QuoteRequestStatus.QUOTED
            return _quote_to_read(quote)

    def get_quote(self, quote_id: str) -> QuoteRead | None:
        with self._lock:
            row = self._quotes.get(quote_id)
            return _quote_to_read(row) if row else None

    def approve_quote(self, quote_id: str) -> QuoteRead | None:
        """Mark quote approved path: idempotent for APPROVED / AWAITING_PAYMENT."""
        with self._lock:
            q = self._quotes.get(quote_id)
            if not q:
                return None
            if q.status in (QuoteStatus.APPROVED, QuoteStatus.AWAITING_PAYMENT):
                return _quote_to_read(q)

            qr = self._quote_requests[q.quote_request_id]
            is_returning = qr.client_external_id in self._clients_with_any_order
            if is_returning:
                q.status = QuoteStatus.APPROVED
                q.payment_required = False
            else:
                q.status = QuoteStatus.AWAITING_PAYMENT
                q.payment_required = True
            return _quote_to_read(q)

    # --- payments ---

    def quote_has_paid_payment(self, quote_id: str) -> bool:
        """True if any payment for this quote is in PAID status."""
        with self._lock:
            return any(
                p.quote_id == quote_id and p.status == PaymentStatus.PAID for p in self._payments.values()
            )

    def create_or_get_checkout_payment(self, quote_id: str) -> PaymentRead | None:
        """Create pending payment or return existing pending/paid for quote (idempotent)."""
        with self._lock:
            if quote_id not in self._quotes:
                return None
            existing_for_quote = [p for p in self._payments.values() if p.quote_id == quote_id]
            for p in existing_for_quote:
                if p.status == PaymentStatus.PAID:
                    return _payment_to_read(p)
            for p in existing_for_quote:
                if p.status == PaymentStatus.PENDING:
                    return _payment_to_read(p)

            q = self._quotes[quote_id]
            new_id = str(uuid4())
            now = datetime.now(timezone.utc)
            row = _PaymentRow(
                id=new_id,
                quote_id=quote_id,
                amount=q.total_amount,
                currency=q.currency,
                status=PaymentStatus.PENDING,
                created_at=now,
            )
            self._payments[new_id] = row
            return _payment_to_read(row)

    def get_payment(self, payment_id: str) -> PaymentRead | None:
        with self._lock:
            row = self._payments.get(payment_id)
            return _payment_to_read(row) if row else None

    def apply_payment_confirmation(self, payment_id: str, *, success: bool) -> PaymentRead | None:
        """Apply confirm transition; idempotent for repeated success on PAID."""
        with self._lock:
            p = self._payments.get(payment_id)
            if not p:
                return None
            if p.status == PaymentStatus.PAID:
                return _payment_to_read(p)
            if p.status == PaymentStatus.FAILED:
                return _payment_to_read(p)

            q = self._quotes.get(p.quote_id)
            if not q:
                return _payment_to_read(p)

            if success:
                p.status = PaymentStatus.PAID
                if q.status == QuoteStatus.AWAITING_PAYMENT:
                    q.status = QuoteStatus.APPROVED
            else:
                p.status = PaymentStatus.FAILED
            return _payment_to_read(p)

    # --- orders ---

    def insert_order_from_quote(self, quote_id: str) -> OrderRead | None:
        """Create order for quote if missing (idempotent). `None` if quote unknown."""
        with self._lock:
            if quote_id not in self._quotes:
                return None
            existing_oid = self._quote_id_to_order_id.get(quote_id)
            if existing_oid:
                return _order_to_read(self._orders[existing_oid])

            q = self._quotes[quote_id]
            qr = self._quote_requests[q.quote_request_id]
            new_id = str(uuid4())
            now = datetime.now(timezone.utc)
            row = _OrderRow(
                id=new_id,
                quote_id=quote_id,
                client_external_id=qr.client_external_id,
                status=OrderStatus.CREATED,
                created_at=now,
            )
            self._orders[new_id] = row
            self._quote_id_to_order_id[quote_id] = new_id
            self._clients_with_any_order.add(qr.client_external_id)
            return _order_to_read(row)

    def get_order(self, order_id: str) -> OrderRead | None:
        with self._lock:
            row = self._orders.get(order_id)
            return _order_to_read(row) if row else None

    # --- projects ---

    def insert_project_for_order(self, order_id: str, title: str) -> ProjectRead | None:
        """Create project for order if missing (idempotent). `None` if order unknown."""
        with self._lock:
            if order_id not in self._orders:
                return None
            existing_pid = self._order_id_to_project_id.get(order_id)
            if existing_pid:
                return _project_to_read(self._projects[existing_pid])

            order = self._orders[order_id]
            new_id = str(uuid4())
            now = datetime.now(timezone.utc)
            row = _ProjectRow(
                id=new_id,
                order_id=order_id,
                quote_id=order.quote_id,
                title=title,
                status=ProjectWorkflowStatus.CREATED,
                created_at=now,
            )
            self._projects[new_id] = row
            self._order_id_to_project_id[order_id] = new_id
            return _project_to_read(row)

    def get_project(self, project_id: str) -> ProjectRead | None:
        with self._lock:
            row = self._projects.get(project_id)
            return _project_to_read(row) if row else None

    def update_project_workflow_status(
        self,
        project_id: str,
        new_status: ProjectWorkflowStatus,
    ) -> ProjectRead | None:
        with self._lock:
            row = self._projects.get(project_id)
            if not row:
                return None
            row.status = new_status
            return _project_to_read(row)

    # --- project files & preprocessing (metadata-only) ---

    def insert_project_file(
        self,
        *,
        project_id: str,
        file_name: str,
        mime_type: str,
        source_type: str,
        text_extractable: bool | None,
    ) -> ProjectFileRead | None:
        """Register file metadata; may move CREATED -> PREPROCESSING and ensure a preprocessing job."""
        with self._lock:
            proj = self._projects.get(project_id)
            if not proj:
                return None
            now = datetime.now(timezone.utc)
            new_id = str(uuid4())
            frow = _ProjectFileRow(
                id=new_id,
                project_id=project_id,
                file_name=file_name,
                mime_type=mime_type,
                source_type=source_type,
                text_extractable=text_extractable,
                created_at=now,
            )
            self._project_files[new_id] = frow
            self._project_id_to_file_ids.setdefault(project_id, []).append(new_id)

            if proj.status == ProjectWorkflowStatus.CREATED:
                proj.status = ProjectWorkflowStatus.PREPROCESSING

            self._ensure_preprocessing_job_locked(project_id, now)
            return _project_file_to_read(frow)

    def list_project_files(self, project_id: str) -> list[ProjectFileRead]:
        with self._lock:
            ids = self._project_id_to_file_ids.get(project_id, [])
            return [_project_file_to_read(self._project_files[fid]) for fid in ids if fid in self._project_files]

    def get_project_file_ids(self, project_id: str) -> list[str]:
        with self._lock:
            return list(self._project_id_to_file_ids.get(project_id, []))

    def upsert_file_classification(
        self,
        file_id: str,
        *,
        kind: FileClassificationKind,
        ocr_required: bool,
        extractable_text: bool,
    ) -> ClassifiedFileRead | None:
        with self._lock:
            if file_id not in self._project_files:
                return None
            now = datetime.now(timezone.utc)
            row = _FileClassificationRow(
                file_id=file_id,
                kind=kind,
                ocr_required=ocr_required,
                extractable_text=extractable_text,
                classified_at=now,
            )
            self._file_classifications[file_id] = row
            return _classification_to_read(row)

    def get_file_classification(self, file_id: str) -> ClassifiedFileRead | None:
        with self._lock:
            row = self._file_classifications.get(file_id)
            return _classification_to_read(row) if row else None

    def peek_preprocessing_job(self, project_id: str) -> PreprocessingJobRead | None:
        """Return job if present without creating one."""
        with self._lock:
            row = self._preprocessing_jobs_by_project.get(project_id)
            return _preprocessing_job_to_read(row) if row else None

    def get_or_create_preprocessing_job(self, project_id: str) -> PreprocessingJobRead | None:
        with self._lock:
            if project_id not in self._projects:
                return None
            now = datetime.now(timezone.utc)
            self._ensure_preprocessing_job_locked(project_id, now)
            return _preprocessing_job_to_read(self._preprocessing_jobs_by_project[project_id])

    def update_preprocessing_job_status(
        self,
        project_id: str,
        status: PreprocessingJobStatus,
    ) -> PreprocessingJobRead | None:
        with self._lock:
            job = self._preprocessing_jobs_by_project.get(project_id)
            if not job:
                return None
            now = datetime.now(timezone.utc)
            job.status = status
            job.updated_at = now
            return _preprocessing_job_to_read(job)

    def touch_preprocessing_job_updated(self, project_id: str) -> None:
        with self._lock:
            job = self._preprocessing_jobs_by_project.get(project_id)
            if job:
                job.updated_at = datetime.now(timezone.utc)

    def _ensure_preprocessing_job_locked(self, project_id: str, now: datetime) -> None:
        if project_id in self._preprocessing_jobs_by_project:
            return
        jid = str(uuid4())
        self._preprocessing_jobs_by_project[project_id] = _PreprocessingJobRow(
            id=jid,
            project_id=project_id,
            status=PreprocessingJobStatus.PENDING,
            created_at=now,
            updated_at=now,
        )

    # --- translation jobs (orchestration stub; workers update status later) ---

    def peek_translation_job(self, project_id: str) -> TranslationJobRead | None:
        with self._lock:
            tid = self._project_id_to_translation_job_id.get(project_id)
            if not tid:
                return None
            row = self._translation_jobs.get(tid)
            return _translation_job_to_read(row) if row else None

    def insert_translation_job(self, project_id: str) -> TranslationJobRead | None:
        """Create a queued translation job if none exists. `None` if project unknown."""
        with self._lock:
            if project_id not in self._projects:
                return None
            existing = self._project_id_to_translation_job_id.get(project_id)
            if existing:
                row = self._translation_jobs[existing]
                return _translation_job_to_read(row)
            now = datetime.now(timezone.utc)
            new_id = str(uuid4())
            row = _TranslationJobRow(
                id=new_id,
                project_id=project_id,
                status=TranslationJobStatus.QUEUED,
                created_at=now,
                updated_at=now,
            )
            self._translation_jobs[new_id] = row
            self._project_id_to_translation_job_id[project_id] = new_id
            return _translation_job_to_read(row)

    def get_translation_job_by_id(self, job_id: str) -> TranslationJobRead | None:
        with self._lock:
            row = self._translation_jobs.get(job_id)
            return _translation_job_to_read(row) if row else None

    def update_translation_job_status(
        self,
        job_id: str,
        status: TranslationJobStatus,
    ) -> TranslationJobRead | None:
        with self._lock:
            row = self._translation_jobs.get(job_id)
            if not row:
                return None
            now = datetime.now(timezone.utc)
            row.status = status
            row.updated_at = now
            return _translation_job_to_read(row)

    # --- Translation Intelligence parse tree ---

    def intel_list_documents_for_job(self, job_id: str) -> list[IntelDocumentRead]:
        with self._lock:
            ids = self._translation_job_to_intel_document_ids.get(job_id, [])
            return [
                _intel_document_to_read(self._intel_documents[did])
                for did in ids
                if did in self._intel_documents
            ]

    def intel_get_document(self, document_id: str) -> IntelDocumentRead | None:
        with self._lock:
            row = self._intel_documents.get(document_id)
            return _intel_document_to_read(row) if row else None

    def intel_list_sections_for_document(self, document_id: str) -> list[IntelSectionRead]:
        with self._lock:
            sids = self._document_to_section_ids.get(document_id, [])
            return [
                _intel_section_to_read(self._intel_sections[sid])
                for sid in sids
                if sid in self._intel_sections
            ]

    def intel_list_segments_for_document(self, document_id: str) -> list[IntelSegmentRead]:
        with self._lock:
            seg_ids = self._document_to_segment_ids.get(document_id, [])
            return [
                _intel_segment_to_read(self._intel_segments[sid])
                for sid in seg_ids
                if sid in self._intel_segments
            ]

    def intel_count_sections_for_job(self, job_id: str) -> int:
        with self._lock:
            doc_ids = self._translation_job_to_intel_document_ids.get(job_id, [])
            n = 0
            for did in doc_ids:
                n += len(self._document_to_section_ids.get(did, []))
            return n

    def intel_count_segments_for_job(self, job_id: str) -> int:
        with self._lock:
            doc_ids = self._translation_job_to_intel_document_ids.get(job_id, [])
            n = 0
            for did in doc_ids:
                n += len(self._document_to_segment_ids.get(did, []))
            return n

    def intel_commit_parse_tree(
        self,
        job_id: str,
        project_id: str,
        documents_spec: list[dict],
    ) -> list[IntelDocumentRead]:
        """
        Persist documents/sections/segments for a translation job.

        `documents_spec`: list of
          {title, source_uri, mock_text_source, sections: [{heading, heading_level, segments: [{text, is_table, ocr_confidence}]}]}
        Idempotent: if job already has documents, returns existing reads without mutation.
        """
        with self._lock:
            if job_id not in self._translation_jobs:
                return []
            existing_ids = self._translation_job_to_intel_document_ids.get(job_id)
            if existing_ids:
                return [
                    _intel_document_to_read(self._intel_documents[did])
                    for did in existing_ids
                    if did in self._intel_documents
                ]

            now = datetime.now(timezone.utc)
            out_docs: list[IntelDocumentRead] = []

            for doc_spec in documents_spec:
                doc_id = str(uuid4())
                drow = _IntelDocumentRow(
                    id=doc_id,
                    translation_job_id=job_id,
                    project_id=project_id,
                    title=doc_spec["title"],
                    source_uri=doc_spec.get("source_uri"),
                    mock_text_source=doc_spec["mock_text_source"],
                    created_at=now,
                )
                self._intel_documents[doc_id] = drow
                self._translation_job_to_intel_document_ids.setdefault(job_id, []).append(doc_id)
                self._document_to_section_ids[doc_id] = []
                self._document_to_segment_ids[doc_id] = []

                for s_order, sec in enumerate(doc_spec.get("sections", [])):
                    sid = str(uuid4())
                    srow = _IntelSectionRow(
                        id=sid,
                        document_id=doc_id,
                        section_order=s_order,
                        heading=sec["heading"],
                        heading_level=sec.get("heading_level"),
                    )
                    self._intel_sections[sid] = srow
                    self._document_to_section_ids[doc_id].append(sid)

                    for seg_order, seg in enumerate(sec.get("segments", [])):
                        seg_id = str(uuid4())
                        grow = _IntelSegmentRow(
                            id=seg_id,
                            document_id=doc_id,
                            section_id=sid,
                            segment_order=seg["segment_order"],
                            text=seg["text"],
                            is_table=seg.get("is_table", False),
                            ocr_confidence=seg.get("ocr_confidence"),
                        )
                        self._intel_segments[seg_id] = grow
                        self._document_to_segment_ids[doc_id].append(seg_id)

                out_docs.append(_intel_document_to_read(drow))

            return out_docs

    def intel_get_segment(self, segment_id: str) -> IntelSegmentRead | None:
        with self._lock:
            row = self._intel_segments.get(segment_id)
            return _intel_segment_to_read(row) if row else None

    def intel_get_section(self, section_id: str) -> IntelSectionRead | None:
        with self._lock:
            row = self._intel_sections.get(section_id)
            return _intel_section_to_read(row) if row else None

    def intel_list_segment_ids_for_job(self, job_id: str) -> list[str]:
        with self._lock:
            doc_ids = self._translation_job_to_intel_document_ids.get(job_id, [])
            out: list[str] = []
            for did in doc_ids:
                out.extend(self._document_to_segment_ids.get(did, []))
            return out

    def intel_segment_translation_job_id(self, segment_id: str) -> str | None:
        with self._lock:
            seg = self._intel_segments.get(segment_id)
            if not seg:
                return None
            doc = self._intel_documents.get(seg.document_id)
            return doc.translation_job_id if doc else None

    def tm_list_corpus(self) -> list[dict[str, object]]:
        with self._lock:
            return list(self._tm_corpus)

    def tm_store_candidates_for_segment(self, segment_id: str, candidates: list[_TMCandidateRow]) -> None:
        with self._lock:
            self._segment_tm_candidates[segment_id] = list(candidates)

    def tm_get_candidates_for_segment(self, segment_id: str) -> list[TMCandidateRead]:
        with self._lock:
            rows = self._segment_tm_candidates.get(segment_id, [])
            return [_tm_candidate_to_read(r) for r in rows]

    def tm_is_job_search_complete(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._tm_search_complete_jobs

    def tm_mark_job_search_complete(self, job_id: str) -> None:
        with self._lock:
            self._tm_search_complete_jobs.add(job_id)

    def glossary_list_corpus(self) -> list[dict[str, object]]:
        with self._lock:
            return list(self._glossary_corpus)

    def glossary_store_matches_for_segment(self, segment_id: str, matches: list[_GlossaryMatchRow]) -> None:
        with self._lock:
            self._segment_glossary_matches[segment_id] = list(matches)

    def glossary_get_matches_for_segment(self, segment_id: str) -> list[GlossaryMatchRead]:
        with self._lock:
            rows = self._segment_glossary_matches.get(segment_id, [])
            return [_glossary_match_to_read(r) for r in rows]

    def glossary_is_job_match_complete(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._glossary_match_complete_jobs

    def glossary_mark_job_match_complete(self, job_id: str) -> None:
        with self._lock:
            self._glossary_match_complete_jobs.add(job_id)

    def translation_store_for_segment(self, segment_id: str, row: _SegmentTranslationRow) -> None:
        with self._lock:
            self._segment_translations[segment_id] = row

    def translation_get_for_segment(self, segment_id: str) -> SegmentTranslationRead | None:
        with self._lock:
            row = self._segment_translations.get(segment_id)
            return _segment_translation_to_read(row) if row else None

    def translation_is_generation_complete(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._translation_generation_complete_jobs

    def translation_mark_generation_complete(self, job_id: str) -> None:
        with self._lock:
            self._translation_generation_complete_jobs.add(job_id)

    def qa_store_for_segment(self, segment_id: str, row: _SegmentQARow) -> None:
        with self._lock:
            self._segment_qa[segment_id] = row

    def qa_get_for_segment(self, segment_id: str) -> SegmentQARead | None:
        with self._lock:
            row = self._segment_qa.get(segment_id)
            return _segment_qa_to_read(row) if row else None

    def qa_is_job_complete(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._qa_complete_jobs

    def qa_mark_job_complete(self, job_id: str) -> None:
        with self._lock:
            self._qa_complete_jobs.add(job_id)

    def revision_store_for_segment(self, segment_id: str, row: _SegmentRevisionRow) -> None:
        with self._lock:
            self._segment_revisions[segment_id] = row

    def revision_get_for_segment(self, segment_id: str) -> SegmentRevisionRead | None:
        with self._lock:
            row = self._segment_revisions.get(segment_id)
            return _segment_revision_to_read(row) if row else None

    def revision_is_job_complete(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._revision_complete_jobs

    def revision_mark_job_complete(self, job_id: str) -> None:
        with self._lock:
            self._revision_complete_jobs.add(job_id)

    def routing_store_for_segment(self, segment_id: str, row: _SegmentRoutingRow) -> None:
        with self._lock:
            self._segment_routing[segment_id] = row

    def routing_get_for_segment(self, segment_id: str) -> SegmentRoutingRead | None:
        with self._lock:
            row = self._segment_routing.get(segment_id)
            return _segment_routing_to_read(row) if row else None

    def routing_is_job_complete(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._routing_complete_jobs

    def routing_mark_job_complete(self, job_id: str) -> None:
        with self._lock:
            self._routing_complete_jobs.add(job_id)

    def review_store_submission(self, segment_id: str, row: _SegmentReviewSubmissionRow) -> None:
        with self._lock:
            self._segment_review_submissions[segment_id] = row

    def review_get_submission(self, segment_id: str) -> SegmentReviewSubmissionRead | None:
        with self._lock:
            row = self._segment_review_submissions.get(segment_id)
            return _segment_review_submission_to_read(row) if row else None

    def final_snapshot_store(self, segment_id: str, final_translation: str) -> None:
        with self._lock:
            self._segment_final_snapshot[segment_id] = final_translation

    def final_snapshot_get(self, segment_id: str) -> str | None:
        with self._lock:
            return self._segment_final_snapshot.get(segment_id)

    def list_classifications_for_project(self, project_id: str) -> list[ClassifiedFileRead]:
        with self._lock:
            out: list[ClassifiedFileRead] = []
            for fid in self._project_id_to_file_ids.get(project_id, []):
                row = self._file_classifications.get(fid)
                if row:
                    out.append(_classification_to_read(row))
            return out


def _quote_request_to_read(row: _QuoteRequestRow) -> QuoteRequestRead:
    return QuoteRequestRead(
        id=row.id,
        source_lang=row.source_lang,
        target_lang=row.target_lang,
        document_text=row.document_text,
        client_name=row.client_name,
        client_external_id=row.client_external_id,
        status=row.status,
        created_at=row.created_at,
    )


def _quote_to_read(row: _QuoteRow) -> QuoteRead:
    return QuoteRead(
        id=row.id,
        quote_request_id=row.quote_request_id,
        unit_count=row.unit_count,
        unit_type=row.unit_type,
        word_count=row.unit_count,
        unit_price=row.unit_price,
        currency=row.currency,
        total_amount=row.total_amount,
        status=row.status,
        payment_required=row.payment_required,
        created_at=row.created_at,
    )


def _payment_to_read(row: _PaymentRow) -> PaymentRead:
    return PaymentRead(
        id=row.id,
        quote_id=row.quote_id,
        amount=row.amount,
        currency=row.currency,
        status=row.status,
        created_at=row.created_at,
    )


def _order_to_read(row: _OrderRow) -> OrderRead:
    return OrderRead(
        id=row.id,
        quote_id=row.quote_id,
        client_external_id=row.client_external_id,
        status=row.status,
        created_at=row.created_at,
    )


def _project_to_read(row: _ProjectRow) -> ProjectRead:
    return ProjectRead(
        id=row.id,
        order_id=row.order_id,
        quote_id=row.quote_id,
        title=row.title,
        status=row.status,
        created_at=row.created_at,
    )


def _project_file_to_read(row: _ProjectFileRow) -> ProjectFileRead:
    return ProjectFileRead(
        id=row.id,
        project_id=row.project_id,
        file_name=row.file_name,
        mime_type=row.mime_type,
        source_type=row.source_type,
        text_extractable=row.text_extractable,
        created_at=row.created_at,
    )


def _classification_to_read(row: _FileClassificationRow) -> ClassifiedFileRead:
    return ClassifiedFileRead(
        file_id=row.file_id,
        kind=row.kind,
        ocr_required=row.ocr_required,
        extractable_text=row.extractable_text,
    )


def _preprocessing_job_to_read(row: _PreprocessingJobRow) -> PreprocessingJobRead:
    return PreprocessingJobRead(
        id=row.id,
        project_id=row.project_id,
        status=row.status,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _translation_job_to_read(row: _TranslationJobRow) -> TranslationJobRead:
    return TranslationJobRead(
        id=row.id,
        project_id=row.project_id,
        status=row.status,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _intel_document_to_read(row: _IntelDocumentRow) -> IntelDocumentRead:
    return IntelDocumentRead(
        id=row.id,
        translation_job_id=row.translation_job_id,
        project_id=row.project_id,
        title=row.title,
        source_uri=row.source_uri,
        mock_text_source=row.mock_text_source,
        created_at=row.created_at,
    )


def _intel_section_to_read(row: _IntelSectionRow) -> IntelSectionRead:
    return IntelSectionRead(
        id=row.id,
        document_id=row.document_id,
        section_order=row.section_order,
        heading=row.heading,
        heading_level=row.heading_level,
    )


def _intel_segment_to_read(row: _IntelSegmentRow) -> IntelSegmentRead:
    return IntelSegmentRead(
        id=row.id,
        document_id=row.document_id,
        section_id=row.section_id,
        segment_order=row.segment_order,
        text=row.text,
        is_table=row.is_table,
        ocr_confidence=row.ocr_confidence,
    )


def _tm_candidate_to_read(row: _TMCandidateRow) -> TMCandidateRead:
    return TMCandidateRead(
        id=row.id,
        segment_id=row.segment_id,
        tm_entry_id=row.tm_entry_id,
        source_text=row.source_text,
        target_text=row.target_text,
        score=row.score,
        match_type=row.match_type,
        company=row.company,
        year=row.year,
        section_type=row.section_type,
    )


def _glossary_match_to_read(row: _GlossaryMatchRow) -> GlossaryMatchRead:
    return GlossaryMatchRead(
        id=row.id,
        segment_id=row.segment_id,
        glossary_entry_id=row.glossary_entry_id,
        source_term=row.source_term,
        preferred_target=row.preferred_target,
        forbidden_target_terms=list(row.forbidden_target_terms),
        company_specific=row.company_specific,
        section_specific=row.section_specific,
    )


def _segment_translation_to_read(row: _SegmentTranslationRow) -> SegmentTranslationRead:
    return SegmentTranslationRead(
        segment_id=row.segment_id,
        target_text=row.target_text,
        generation_mode=row.generation_mode,
        provider_name=row.provider_name,
        used_tm_entry_id=row.used_tm_entry_id,
        applied_glossary_term_ids=list(row.applied_glossary_term_ids),
        result_source=row.result_source,
        provider_error_kind=row.provider_error_kind,
        provider_error_message=row.provider_error_message,
    )


def _segment_qa_to_read(row: _SegmentQARow) -> SegmentQARead:
    return SegmentQARead(
        segment_id=row.segment_id,
        glossary_violation_count=row.glossary_violation_count,
        number_mismatch=row.number_mismatch,
        percent_mismatch=row.percent_mismatch,
        omission_risk=row.omission_risk,
        format_risk=row.format_risk,
        status=row.status,
    )


def _segment_revision_to_read(row: _SegmentRevisionRow) -> SegmentRevisionRead:
    return SegmentRevisionRead(
        segment_id=row.segment_id,
        revised_translation=row.revised_translation,
        revision_applied=row.revision_applied,
        revision_actions=list(row.revision_actions),
        revision_notes=list(row.revision_notes),
    )


def _segment_routing_to_read(row: _SegmentRoutingRow) -> SegmentRoutingRead:
    return SegmentRoutingRead(
        segment_id=row.segment_id,
        routing_label=row.routing_label,
        requires_human_review=row.requires_human_review,
        routing_reasons=list(row.routing_reasons),
        risk_score=row.risk_score,
    )


def _segment_review_submission_to_read(row: _SegmentReviewSubmissionRow) -> SegmentReviewSubmissionRead:
    return SegmentReviewSubmissionRead(
        segment_id=row.segment_id,
        final_translation=row.final_translation,
        review_notes=row.review_notes,
        approved=row.approved,
        reviewed_at=row.reviewed_at,
    )
