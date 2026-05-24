"""Translation memory retrieval stub (exact + fuzzy; semantic reserved).

TODO: Replace flat corpus scan with PostgreSQL tm_units + pgvector / FAISS ANN search.
TODO: Add language-pair filters and project/client scoping on TM rows.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from uuid import uuid4

from app.operations_core.errors import OperationsError
from app.operations_core.repositories.memory import MemoryOperationsRepository, _TMCandidateRow
from app.shared.contracts import (
    TMMatchType,
    TMCandidateRead,
    TMSearchRead,
    TMSegmentSearchItem,
    TMSummaryRead,
)

FUZZY_RATIO_MIN = 0.55
TOP_K = 3


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _rank_tm_candidates(
    segment_text: str,
    corpus: list[dict[str, object]],
    segment_id: str,
) -> list[_TMCandidateRow]:
    """Return up to TOP_K unique TM rows for a segment."""
    norm_seg = _normalize(segment_text)
    if not norm_seg:
        return []

    scored: list[tuple[float, TMMatchType, dict[str, object]]] = []
    for entry in corpus:
        src = str(entry["source_text"])
        norm_e = _normalize(src)
        if norm_seg == norm_e:
            scored.append((1.0, TMMatchType.EXACT, entry))
            continue
        ratio = SequenceMatcher(None, norm_seg, norm_e).ratio()
        if ratio >= FUZZY_RATIO_MIN:
            scored.append((ratio, TMMatchType.FUZZY, entry))

    # Exact matches first, then highest score.
    scored.sort(key=lambda x: (0 if x[1] == TMMatchType.EXACT else 1, -x[0]))

    seen: set[str] = set()
    out: list[_TMCandidateRow] = []
    for score, mtype, entry in scored:
        eid = str(entry["id"])
        if eid in seen:
            continue
        seen.add(eid)
        out.append(
            _TMCandidateRow(
                id=str(uuid4()),
                segment_id=segment_id,
                tm_entry_id=eid,
                source_text=str(entry["source_text"]),
                target_text=str(entry["target_text"]),
                score=round(score, 4),
                match_type=mtype,
                company=entry.get("company") if entry.get("company") is not None else None,
                year=int(entry["year"]) if entry.get("year") is not None else None,
                section_type=str(entry["section_type"]) if entry.get("section_type") is not None else None,
            )
        )
        if len(out) >= TOP_K:
            break

    # TODO: semantic_match_type via embedding similarity to the same corpus row.
    return out


def _build_tm_search_read(repo: MemoryOperationsRepository, job_id: str) -> TMSearchRead:
    seg_ids = repo.intel_list_segment_ids_for_job(job_id)
    items: list[TMSegmentSearchItem] = []
    for sid in seg_ids:
        cands = repo.tm_get_candidates_for_segment(sid)
        items.append(TMSegmentSearchItem(segment_id=sid, candidates=cands))
    return TMSearchRead(translation_job_id=job_id, segments=items)


def run_tm_search(repo: MemoryOperationsRepository, translation_job_id: str) -> TMSearchRead:
    job = repo.get_translation_job_by_id(translation_job_id)
    if job is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if repo.tm_is_job_search_complete(translation_job_id):
        return _build_tm_search_read(repo, translation_job_id)

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    if not seg_ids:
        raise OperationsError(
            status_code=400,
            code="no_segments_for_tm_search",
            message="Run parse and ensure segments exist before TM search.",
        )

    corpus = repo.tm_list_corpus()
    for sid in seg_ids:
        seg = repo.intel_get_segment(sid)
        if seg is None:
            continue
        rows = _rank_tm_candidates(seg.text, corpus, sid)
        repo.tm_store_candidates_for_segment(sid, rows)

    repo.tm_mark_job_search_complete(translation_job_id)
    return _build_tm_search_read(repo, translation_job_id)


def get_tm_segment_candidates(
    repo: MemoryOperationsRepository,
    segment_id: str,
) -> list[TMCandidateRead]:
    seg = repo.intel_get_segment(segment_id)
    if seg is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    jid = repo.intel_segment_translation_job_id(segment_id)
    if jid is None:
        raise OperationsError(status_code=404, code="segment_not_found", message=segment_id)

    if not repo.tm_is_job_search_complete(jid):
        raise OperationsError(
            status_code=404,
            code="tm_search_not_run",
            message="Run POST /translation/jobs/{id}/tm-search first.",
        )

    return repo.tm_get_candidates_for_segment(segment_id)


def get_tm_summary(repo: MemoryOperationsRepository, translation_job_id: str) -> TMSummaryRead:
    if repo.get_translation_job_by_id(translation_job_id) is None:
        raise OperationsError(status_code=404, code="translation_job_not_found", message=translation_job_id)

    if not repo.tm_is_job_search_complete(translation_job_id):
        raise OperationsError(
            status_code=404,
            code="tm_search_not_run",
            message="Run POST /translation/jobs/{id}/tm-search first.",
        )

    seg_ids = repo.intel_list_segment_ids_for_job(translation_job_id)
    segment_count = len(seg_ids)
    exact_match_count = 0
    fuzzy_match_count = 0
    semantic_match_count = 0
    segments_with_matches = 0

    for sid in seg_ids:
        cands = repo.tm_get_candidates_for_segment(sid)
        if cands:
            segments_with_matches += 1
        for c in cands:
            if c.match_type == TMMatchType.EXACT:
                exact_match_count += 1
            elif c.match_type == TMMatchType.FUZZY:
                fuzzy_match_count += 1
            elif c.match_type == TMMatchType.SEMANTIC:
                semantic_match_count += 1

    return TMSummaryRead(
        translation_job_id=translation_job_id,
        segment_count=segment_count,
        segments_with_matches=segments_with_matches,
        exact_match_count=exact_match_count,
        fuzzy_match_count=fuzzy_match_count,
        semantic_match_count=semantic_match_count,
    )
