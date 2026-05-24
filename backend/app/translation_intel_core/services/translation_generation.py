"""Initial per-segment translation (TM-first, then OpenAI-compatible MT or mock).

TM hits (exact / fuzzy above threshold) still bypass the model. Otherwise
`get_default_translation_provider()` uses OpenAI when `FINTRANS_OPENAI_API_KEY` or
`OPENAI_API_KEY` is set, else deterministic mock output.
"""

from __future__ import annotations

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository, _SegmentTranslationRow
from app.shared.contracts import (
    SegmentTranslationRead,
    TMMatchType,
    TMCandidateRead,
    TranslationGenerateRunRead,
    TranslationGenerationMode,
    TranslationResultSource,
    TranslationSummaryRead,
)
from app.translation_intel_core.services.translation_providers import (
    OpenAITranslationProvider,
    TranslationProvider,
    get_default_translation_provider,
)

# TM retrieval uses 0.55 as the minimum fuzzy ratio to *surface* a candidate.
# Generation can require a stricter bar so low-confidence fuzzy hits fall back to the model.
FUZZY_GENERATION_MIN_SCORE = 0.72

TM_CORPUS_PROVIDER_NAME = "tm-corpus"


def _project_lang_and_client(
    repo: MemoryOperationsRepository,
    project_id: str,
) -> tuple[str, str, str | None]:
    p = repo.get_project(project_id)
    if not p:
        return ("", "", None)
    q = repo.get_quote(p.quote_id)
    if not q:
        return ("", "", None)
    qr = repo.get_quote_request(q.quote_request_id)
    if not qr:
        return ("", "", None)
    return (qr.source_lang, qr.target_lang, qr.client_name)


def _glossary_entry_ids_for_segment(repo: MemoryOperationsRepository, segment_id: str) -> list[str]:
    return [m.glossary_entry_id for m in repo.glossary_get_matches_for_segment(segment_id)]


def _glossary_constraints_for_entry_ids(
    repo: MemoryOperationsRepository,
    entry_ids: list[str],
) -> list[dict[str, str]]:
    """Resolve glossary entry ids to source/preferred/forbidden strings for MT prompts."""
    if not entry_ids:
        return []
    wanted = set(entry_ids)
    out: list[dict[str, str]] = []
    for row in repo.glossary_list_corpus():
        rid = str(row.get("id", ""))
        if rid not in wanted:
            continue
        forbidden = row.get("forbidden_target_terms") or []
        forb = ",".join(str(x) for x in forbidden if str(x).strip())
        out.append(
            {
                "source_term": str(row.get("source_term", "")),
                "preferred_target": str(row.get("preferred_target", "")),
                "forbidden": forb,
            }
        )
    return out


def _pick_tm_for_generation(
    candidates: list[TMCandidateRead],
    fuzzy_min_score: float,
) -> tuple[TMCandidateRead | None, TranslationGenerationMode | None]:
    """Prefer exact TM, then fuzzy above threshold. Semantic hits are not auto-applied."""
    for c in candidates:
        if c.match_type == TMMatchType.EXACT:
            return c, TranslationGenerationMode.TM_EXACT
    for c in candidates:
        if c.match_type == TMMatchType.FUZZY and c.score >= fuzzy_min_score:
            return c, TranslationGenerationMode.TM_FUZZY
    return None, None


def _build_segment_read(
    *,
    segment_id: str,
    target_text: str,
    generation_mode: TranslationGenerationMode,
    provider_name: str,
    used_tm_entry_id: str | None,
    applied_glossary_term_ids: list[str],
    result_source: TranslationResultSource,
    provider_error_kind: str | None = None,
    provider_error_message: str | None = None,
) -> SegmentTranslationRead:
    return SegmentTranslationRead(
        segment_id=segment_id,
        target_text=target_text,
        generation_mode=generation_mode,
        provider_name=provider_name,
        used_tm_entry_id=used_tm_entry_id,
        applied_glossary_term_ids=list(applied_glossary_term_ids),
        result_source=result_source,
        provider_error_kind=provider_error_kind,
        provider_error_message=provider_error_message,
    )


def _read_to_row(r: SegmentTranslationRead) -> _SegmentTranslationRow:
    return _SegmentTranslationRow(
        segment_id=r.segment_id,
        target_text=r.target_text,
        generation_mode=r.generation_mode,
        provider_name=r.provider_name,
        used_tm_entry_id=r.used_tm_entry_id,
        applied_glossary_term_ids=list(r.applied_glossary_term_ids),
        result_source=r.result_source,
        provider_error_kind=r.provider_error_kind,
        provider_error_message=r.provider_error_message,
    )


def _generate_for_segment(
    repo: MemoryOperationsRepository,
    segment_id: str,
    *,
    fuzzy_min_score: float,
    provider: TranslationProvider,
) -> SegmentTranslationRead:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    job = repo.get_translation_job_by_id(jid)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=jid)

    source_lang, target_lang, _ = _project_lang_and_client(repo, job.project_id)
    glossary_ids = _glossary_entry_ids_for_segment(repo, segment_id)
    glossary_constraints = _glossary_constraints_for_entry_ids(repo, glossary_ids)

    cands = repo.tm_get_candidates_for_segment(segment_id)
    tm_hit, mode = _pick_tm_for_generation(cands, fuzzy_min_score)
    if tm_hit is not None and mode is not None:
        rs = (
            TranslationResultSource.TM_EXACT
            if mode == TranslationGenerationMode.TM_EXACT
            else TranslationResultSource.TM_FUZZY
        )
        return _build_segment_read(
            segment_id=segment_id,
            target_text=tm_hit.target_text,
            generation_mode=mode,
            provider_name=TM_CORPUS_PROVIDER_NAME,
            used_tm_entry_id=tm_hit.tm_entry_id,
            applied_glossary_term_ids=glossary_ids,
            result_source=rs,
            provider_error_kind=None,
            provider_error_message=None,
        )

    provider_error_kind: str | None = None
    provider_error_message: str | None = None
    if isinstance(provider, OpenAITranslationProvider):
        out = provider.translate_detailed(
            seg.text,
            source_lang=source_lang,
            target_lang=target_lang,
            segment_id=segment_id,
            applied_glossary_entry_ids=glossary_ids,
            glossary_constraints=glossary_constraints,
        )
        text = out.target_text
        rs = out.result_source
        provider_error_kind = out.provider_error_kind
        provider_error_message = out.provider_error_message
    else:
        text = provider.translate(
            seg.text,
            source_lang=source_lang,
            target_lang=target_lang,
            segment_id=segment_id,
            applied_glossary_entry_ids=glossary_ids,
            glossary_constraints=glossary_constraints,
        )
        rs = TranslationResultSource.MOCK_DETERMINISTIC

    return _build_segment_read(
        segment_id=segment_id,
        target_text=text,
        generation_mode=TranslationGenerationMode.MODEL_GENERATED,
        provider_name=provider.provider_name,
        used_tm_entry_id=None,
        applied_glossary_term_ids=glossary_ids,
        result_source=rs,
        provider_error_kind=provider_error_kind,
        provider_error_message=provider_error_message,
    )


def _build_generate_run_read(repo: MemoryOperationsRepository, job_id: str) -> TranslationGenerateRunRead:
    seg_ids = repo.intel_list_segment_ids_for_job(job_id)
    segments: list[SegmentTranslationRead] = []
    for sid in seg_ids:
        t = repo.translation_get_for_segment(sid)
        if t is not None:
            segments.append(t)
    return TranslationGenerateRunRead(translation_job_id=job_id, segments=segments)


def run_translation_generate(
    repo: MemoryOperationsRepository,
    translation_job_id: str,
    *,
    fuzzy_min_score: float = FUZZY_GENERATION_MIN_SCORE,
    provider: TranslationProvider | None = None,
) -> TranslationGenerateRunRead:
    """Populate initial translations for every segment (idempotent)."""
    active_provider: TranslationProvider = provider or get_default_translation_provider()

    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if repo.translation_is_generation_complete(translation_job_id):
        return _build_generate_run_read(repo, translation_job_id)

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    if not seg_ids:
        raise OperationsError(
            status_code=400,
            code="no_segments_for_translation",
            message="Run parse and ensure segments exist before translation generation.",
        )

    if not repo.tm_is_job_search_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="tm_search_not_run",
            message="Run POST /translation/jobs/{id}/tm-search before generate.",
        )

    for sid in seg_ids:
        read = _generate_for_segment(repo, sid, fuzzy_min_score=fuzzy_min_score, provider=active_provider)
        repo.translation_store_for_segment(sid, _read_to_row(read))

    repo.translation_mark_generation_complete(translation_job_id)
    return _build_generate_run_read(repo, translation_job_id)


def get_segment_translation(
    repo: MemoryOperationsRepository,
    segment_id: str,
) -> SegmentTranslationRead:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    if not repo.translation_is_generation_complete(jid):
        raise OperationsError(
            status_code=404,
            code="translation_generation_not_run",
            message="Run POST /translation/jobs/{id}/generate first.",
        )

    t = repo.translation_get_for_segment(segment_id)
    if t is None:
        raise OperationsError(
            status_code=404,
            code="translation_generation_not_run",
            message="No translation stored for this segment.",
        )
    return t


def get_translation_summary(repo: MemoryOperationsRepository, translation_job_id: str) -> TranslationSummaryRead:
    if repo.get_translation_job_by_id(translation_job_id) is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if not repo.translation_is_generation_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="translation_generation_not_run",
            message="Run POST /translation/jobs/{id}/generate first.",
        )

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    segment_count = len(seg_ids)
    tm_exact_used_count = 0
    tm_fuzzy_used_count = 0
    model_generated_count = 0
    generated_count = 0

    for sid in seg_ids:
        t = repo.translation_get_for_segment(sid)
        if t is None:
            continue
        generated_count += 1
        if t.generation_mode == TranslationGenerationMode.TM_EXACT:
            tm_exact_used_count += 1
        elif t.generation_mode == TranslationGenerationMode.TM_FUZZY:
            tm_fuzzy_used_count += 1
        elif t.generation_mode == TranslationGenerationMode.MODEL_GENERATED:
            model_generated_count += 1

    missing_count = segment_count - generated_count

    return TranslationSummaryRead(
        translation_job_id=translation_job_id,
        segment_count=segment_count,
        generated_count=generated_count,
        missing_count=missing_count,
        tm_exact_used_count=tm_exact_used_count,
        tm_fuzzy_used_count=tm_fuzzy_used_count,
        model_generated_count=model_generated_count,
    )
