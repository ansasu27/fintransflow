"""Glossary substring matching stub (terminology constraints before MT).

TODO: Replace flat corpus with PostgreSQL glossary_entries + tenant scoping.
TODO: Add token-boundary / lemmatized matching; avoid overlapping noisy hits.
"""

from __future__ import annotations

from uuid import uuid4

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository, _GlossaryMatchRow
from app.shared.contracts import (
    GlossaryMatchRead,
    GlossaryMatchRunRead,
    GlossarySegmentMatchItem,
    GlossarySummaryRead,
)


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


def _company_entry_allowed(entry_company: object | None, client_name: str | None) -> bool:
    if entry_company is None or str(entry_company).strip() == "":
        return True
    if not client_name:
        return False
    ec = str(entry_company).lower().strip()
    cn = client_name.lower().strip()
    return ec in cn or cn in ec or ec == cn


def _section_entry_allowed(entry_section_type: object | None, section_heading: str | None) -> bool:
    if entry_section_type is None or str(entry_section_type).strip() == "":
        return True
    if not section_heading:
        return False
    return str(entry_section_type).lower() in section_heading.lower()


def _substring_hit(source_term: str, text: str) -> bool:
    if not source_term or not text:
        return False
    return source_term.lower() in text.lower()


def _forbidden_list(entry: dict[str, object]) -> list[str]:
    raw = entry.get("forbidden_target_terms")
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(x) for x in raw]
    return []


def _is_company_specific_entry(entry: dict[str, object]) -> bool:
    co = entry.get("company")
    return co is not None and str(co).strip() != ""


def _is_section_specific_entry(entry: dict[str, object]) -> bool:
    st = entry.get("section_type")
    return st is not None and str(st).strip() != ""


def _filter_corpus_for_job(
    corpus: list[dict[str, object]],
    source_lang: str,
    target_lang: str,
) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for e in corpus:
        if str(e.get("source_lang", "")) != source_lang:
            continue
        if str(e.get("target_lang", "")) != target_lang:
            continue
        out.append(e)
    return out


def _eligible_entries_for_segment(
    corpus_slice: list[dict[str, object]],
    *,
    client_name: str | None,
    section_heading: str | None,
) -> list[dict[str, object]]:
    """Apply company and section filters; company-specific rows drop if client mismatch."""
    out: list[dict[str, object]] = []
    for e in corpus_slice:
        if _is_company_specific_entry(e) and not _company_entry_allowed(e.get("company"), client_name):
            continue
        if _is_section_specific_entry(e) and not _section_entry_allowed(e.get("section_type"), section_heading):
            continue
        out.append(e)
    return out


def _pick_best_entry_per_source_term(
    entries: list[dict[str, object]],
    client_name: str | None,
) -> list[dict[str, object]]:
    """Prefer company-specific over generic when both match the same source_term substring."""
    by_term: dict[str, list[dict[str, object]]] = {}
    for e in entries:
        key = str(e["source_term"]).lower()
        by_term.setdefault(key, []).append(e)

    chosen: list[dict[str, object]] = []
    for group in by_term.values():
        company_hits = [g for g in group if _is_company_specific_entry(g)]
        generic_hits = [g for g in group if not _is_company_specific_entry(g)]
        if company_hits and client_name and any(_company_entry_allowed(g.get("company"), client_name) for g in company_hits):
            best = max(
                [g for g in company_hits if _company_entry_allowed(g.get("company"), client_name)],
                key=lambda g: len(str(g["source_term"])),
            )
            chosen.append(best)
        elif generic_hits:
            chosen.append(max(generic_hits, key=lambda g: len(str(g["source_term"]))))
        else:
            chosen.append(max(group, key=lambda g: len(str(g["source_term"]))))
    return chosen


def _match_segment(
    repo: MemoryOperationsRepository,
    segment_id: str,
    text: str,
    corpus_slice: list[dict[str, object]],
    client_name: str | None,
) -> list[_GlossaryMatchRow]:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        return []
    section = repo.intel_get_section(seg.section_id)
    heading = section.heading if section else None

    pool = _eligible_entries_for_segment(corpus_slice, client_name=client_name, section_heading=heading)
    substring_hits = [e for e in pool if _substring_hit(str(e["source_term"]), text)]
    best = _pick_best_entry_per_source_term(substring_hits, client_name)

    rows: list[_GlossaryMatchRow] = []
    for e in best:
        rows.append(
            _GlossaryMatchRow(
                id=str(uuid4()),
                segment_id=segment_id,
                glossary_entry_id=str(e["id"]),
                source_term=str(e["source_term"]),
                preferred_target=str(e["preferred_target"]),
                forbidden_target_terms=_forbidden_list(e),
                company_specific=_is_company_specific_entry(e),
                section_specific=_is_section_specific_entry(e),
            )
        )
    return rows


def _build_glossary_match_run_read(repo: MemoryOperationsRepository, job_id: str) -> GlossaryMatchRunRead:
    seg_ids = repo.intel_list_segment_ids_for_job(job_id)
    items: list[GlossarySegmentMatchItem] = []
    for sid in seg_ids:
        matches = repo.glossary_get_matches_for_segment(sid)
        items.append(GlossarySegmentMatchItem(segment_id=sid, matches=matches))
    return GlossaryMatchRunRead(translation_job_id=job_id, segments=items)


def run_glossary_match(
    repo: MemoryOperationsRepository,
    translation_job_id: str,
) -> GlossaryMatchRunRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if repo.glossary_is_job_match_complete(translation_job_id):
        return _build_glossary_match_run_read(repo, translation_job_id)

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    if not seg_ids:
        raise OperationsError(
            status_code=400,
            code="no_segments_for_glossary_match",
            message="Run parse and ensure segments exist before glossary matching.",
        )

    source_lang, target_lang, client_name = _project_lang_and_client(repo, job.project_id)
    corpus_slice = _filter_corpus_for_job(repo.glossary_list_corpus(), source_lang, target_lang)

    for sid in seg_ids:
        seg = repo.intel_get_segment(sid)
        if seg is None:
            repo.glossary_store_matches_for_segment(sid, [])
            continue
        rows = _match_segment(repo, sid, seg.text, corpus_slice, client_name)
        repo.glossary_store_matches_for_segment(sid, rows)

    repo.glossary_mark_job_match_complete(translation_job_id)
    return _build_glossary_match_run_read(repo, translation_job_id)


def get_glossary_matches_for_segment(
    repo: MemoryOperationsRepository,
    segment_id: str,
) -> list[GlossaryMatchRead]:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    if not repo.glossary_is_job_match_complete(jid):
        raise OperationsError(
            status_code=404,
            code="glossary_match_not_run",
            message="Run POST /translation/jobs/{id}/glossary-match first.",
        )

    return repo.glossary_get_matches_for_segment(segment_id)


def get_glossary_summary(repo: MemoryOperationsRepository, translation_job_id: str) -> GlossarySummaryRead:
    if repo.get_translation_job_by_id(translation_job_id) is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if not repo.glossary_is_job_match_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="glossary_match_not_run",
            message="Run POST /translation/jobs/{id}/glossary-match first.",
        )

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    segment_count = len(seg_ids)
    segments_with_matches = 0
    total_matches = 0
    company_specific_match_count = 0
    section_specific_match_count = 0

    for sid in seg_ids:
        matches = repo.glossary_get_matches_for_segment(sid)
        if matches:
            segments_with_matches += 1
        total_matches += len(matches)
        for m in matches:
            if m.company_specific:
                company_specific_match_count += 1
            if m.section_specific:
                section_specific_match_count += 1

    return GlossarySummaryRead(
        translation_job_id=translation_job_id,
        segment_count=segment_count,
        segments_with_matches=segments_with_matches,
        total_matches=total_matches,
        company_specific_match_count=company_specific_match_count,
        section_specific_match_count=section_specific_match_count,
    )
