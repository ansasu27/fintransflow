"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiError,
  getDocumentSegments,
  getSegmentGlossaryMatches,
  getSegmentQA,
  getSegmentRevision,
  getSegmentRouting,
  getSegmentTMCandidates,
  getSegmentTranslation,
  getTranslationDocuments,
  type GlossaryMatchReadDto,
  type IntelDocumentReadDto,
  type IntelParseSummaryReadDto,
  type IntelSegmentReadDto,
  type SegmentQAReadDto,
  type SegmentRevisionReadDto,
  type SegmentRoutingReadDto,
  type TMCandidateReadDto,
} from "@/lib/api";
import { execField, execHint, execLabel } from "@/lib/execUi";
import { textContainsDemoPlaceholder } from "@/lib/demoPlaceholderText";
import { cn } from "@/lib/utils";
import { SegmentDetailDrawer, SegmentTable } from "@/components/pipeline";
import type { GenerationMode, SegmentDetail, SegmentQaStatus, SegmentTableRow } from "@/components/pipeline/types";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { LoadingState } from "@/components/ui/LoadingState";

function truncatePreview(text: string, max = 88): string {
  const t = text.replace(/\s+/g, " ").trim();
  if (t.length <= max) return t;
  return `${t.slice(0, max)}…`;
}

function mapGenerationMode(mode: string): GenerationMode {
  if (mode === "tm_exact" || mode === "tm_fuzzy") return "tm";
  if (mode === "model_generated") return "mt";
  return "unknown";
}

function mapQaStatus(status: string): SegmentQaStatus {
  if (status === "pass") return "pass";
  if (status === "review") return "warning";
  if (status === "high_risk") return "fail";
  return "pending";
}

function formatQa(q: SegmentQAReadDto): string {
  return [
    `Status: ${q.status}`,
    `Glossary violations: ${q.glossary_violation_count}`,
    `Number mismatch: ${q.number_mismatch ? "yes" : "no"}`,
    `Percent mismatch: ${q.percent_mismatch ? "yes" : "no"}`,
    `Omission risk: ${q.omission_risk ? "yes" : "no"}`,
    `Format risk: ${q.format_risk ? "yes" : "no"}`,
  ].join("\n");
}

function formatRevision(r: SegmentRevisionReadDto): string {
  const parts = [
    r.revised_translation,
    r.revision_applied ? "Revision applied." : "No automatic revision applied.",
    r.revision_actions.length ? `Actions: ${r.revision_actions.join(", ")}` : null,
    r.revision_notes.length ? `Notes: ${r.revision_notes.join(" · ")}` : null,
  ].filter(Boolean) as string[];
  return parts.join("\n\n");
}

function formatRouting(r: SegmentRoutingReadDto): string {
  return [
    `Label: ${r.routing_label}`,
    `Requires human review: ${r.requires_human_review ? "yes" : "no"}`,
    r.routing_reasons.length ? `Reasons: ${r.routing_reasons.join("; ")}` : null,
    r.risk_score != null ? `Risk score: ${r.risk_score}` : null,
  ]
    .filter(Boolean)
    .join("\n");
}

function mapTmCandidates(rows: TMCandidateReadDto[]) {
  return rows.map((c) => ({
    id: c.id,
    source: c.source_text,
    target: c.target_text,
    score: c.score,
  }));
}

function mapGlossary(rows: GlossaryMatchReadDto[]) {
  return rows.map((m) => ({
    term: m.source_term,
    translation: m.preferred_target,
  }));
}

function notRunMessage(step: string, err: unknown): string {
  if (err instanceof ApiError && err.status === 404) return `${step} not available yet — run the upstream pipeline step.`;
  if (err instanceof Error) return err.message;
  return "Unknown error";
}

async function buildTableRows(segments: IntelSegmentReadDto[]): Promise<SegmentTableRow[]> {
  const sorted = [...segments].sort((a, b) => a.segment_order - b.segment_order);
  return Promise.all(
    sorted.map(async (seg) => {
      const [tmR, gloR, trR, qaR, routeR] = await Promise.allSettled([
        getSegmentTMCandidates(seg.id),
        getSegmentGlossaryMatches(seg.id),
        getSegmentTranslation(seg.id),
        getSegmentQA(seg.id),
        getSegmentRouting(seg.id),
      ]);

      const tmCount = tmR.status === "fulfilled" ? tmR.value.length : 0;
      const gloCount = gloR.status === "fulfilled" ? gloR.value.length : 0;
      const generationMeta =
        trR.status === "fulfilled"
          ? {
              generation_mode: trR.value.generation_mode,
              provider_name: trR.value.provider_name,
              used_tm_entry_id: trR.value.used_tm_entry_id,
              result_source: trR.value.result_source,
              provider_error_kind: trR.value.provider_error_kind ?? null,
              provider_error_message: trR.value.provider_error_message ?? null,
            }
          : null;
      const mode =
        trR.status === "fulfilled" ? mapGenerationMode(trR.value.generation_mode) : ("unknown" as GenerationMode);
      const qa =
        qaR.status === "fulfilled" ? mapQaStatus(qaR.value.status) : ("pending" as SegmentQaStatus);
      const routing =
        routeR.status === "fulfilled" ? String(routeR.value.routing_label) : "—";

      return {
        id: seg.id,
        ordinal: seg.segment_order + 1,
        sourcePreview: truncatePreview(seg.text),
        sourceIsDemoPlaceholder: textContainsDemoPlaceholder(seg.text),
        tmCandidateCount: tmCount,
        glossaryMatchCount: gloCount,
        generationMode: mode,
        qaStatus: qa,
        routingLabel: routing,
        generationMeta,
      };
    }),
  );
}

export type PipelineSegmentsPanelProps = {
  translationJobId: string;
  parseSummary: IntelParseSummaryReadDto | null | undefined;
  summariesLoading: boolean;
};

export function PipelineSegmentsPanel({ translationJobId, parseSummary, summariesLoading }: PipelineSegmentsPanelProps) {
  const [documentsFromFetch, setDocumentsFromFetch] = useState<IntelDocumentReadDto[] | null>(null);
  const [documentsError, setDocumentsError] = useState<string | null>(null);
  const [docFetchLoading, setDocFetchLoading] = useState(false);

  const documents = useMemo(() => {
    if (parseSummary?.documents?.length) return parseSummary.documents;
    return documentsFromFetch ?? [];
  }, [parseSummary?.documents, documentsFromFetch]);

  useEffect(() => {
    if (summariesLoading) return;
    if (parseSummary?.documents && parseSummary.documents.length > 0) {
      setDocumentsFromFetch(null);
      setDocumentsError(null);
      return;
    }
    let cancelled = false;
    setDocumentsError(null);
    setDocFetchLoading(true);
    getTranslationDocuments(translationJobId)
      .then((docs) => {
        if (!cancelled) setDocumentsFromFetch(docs);
      })
      .catch((e) => {
        if (!cancelled) setDocumentsError(errMsg(e));
      })
      .finally(() => {
        if (!cancelled) setDocFetchLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [translationJobId, parseSummary?.documents, summariesLoading]);

  const [activeDocumentId, setActiveDocumentId] = useState<string | null>(null);

  useEffect(() => {
    if (!documents.length) {
      setActiveDocumentId(null);
      return;
    }
    setActiveDocumentId((prev) => {
      if (prev && documents.some((d) => d.id === prev)) return prev;
      return documents[0].id;
    });
  }, [documents]);

  const [rawSegments, setRawSegments] = useState<IntelSegmentReadDto[]>([]);
  const [segmentsLoading, setSegmentsLoading] = useState(false);
  const [segmentsError, setSegmentsError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeDocumentId) {
      setRawSegments([]);
      return;
    }
    let cancelled = false;
    setSegmentsLoading(true);
    setSegmentsError(null);
    getDocumentSegments(activeDocumentId)
      .then((segs) => {
        if (!cancelled) setRawSegments(segs);
      })
      .catch((e) => {
        if (!cancelled) {
          setRawSegments([]);
          setSegmentsError(errMsg(e));
        }
      })
      .finally(() => {
        if (!cancelled) setSegmentsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeDocumentId]);

  const [tableRows, setTableRows] = useState<SegmentTableRow[]>([]);
  const [rowsLoading, setRowsLoading] = useState(false);

  useEffect(() => {
    if (!rawSegments.length) {
      setTableRows([]);
      return;
    }
    let cancelled = false;
    setRowsLoading(true);
    buildTableRows(rawSegments)
      .then((rows) => {
        if (!cancelled) setTableRows(rows);
      })
      .catch(() => {
        if (!cancelled) setTableRows([]);
      })
      .finally(() => {
        if (!cancelled) setRowsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [rawSegments]);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [drawerSegment, setDrawerSegment] = useState<SegmentDetail | null>(null);
  const [headerSegmentId, setHeaderSegmentId] = useState<string | null>(null);
  const [selectedRowId, setSelectedRowId] = useState<string | null>(null);

  const loadSegmentDetail = useCallback(async (row: SegmentTableRow) => {
    const intel = rawSegments.find((s) => s.id === row.id);
    const sourceText = intel?.text ?? "";
    setHeaderSegmentId(row.id);
    setDrawerOpen(true);
    setDetailLoading(true);
    setDrawerSegment(null);
    setSelectedRowId(row.id);

    try {
      const [tmR, gloR, trR, qaR, revR, routeR] = await Promise.allSettled([
        getSegmentTMCandidates(row.id),
        getSegmentGlossaryMatches(row.id),
        getSegmentTranslation(row.id),
        getSegmentQA(row.id),
        getSegmentRevision(row.id),
        getSegmentRouting(row.id),
      ]);

      const tmCandidates =
        tmR.status === "fulfilled" ? mapTmCandidates(tmR.value) : [];
      const glossaryMatches =
        gloR.status === "fulfilled" ? mapGlossary(gloR.value) : [];

      let translationOutput = "—";
      let generationMeta: SegmentDetail["generationMeta"] = null;
      if (trR.status === "fulfilled") {
        translationOutput = trR.value.target_text;
        generationMeta = {
          generation_mode: trR.value.generation_mode,
          provider_name: trR.value.provider_name,
          used_tm_entry_id: trR.value.used_tm_entry_id,
          result_source: trR.value.result_source,
          provider_error_kind: trR.value.provider_error_kind ?? null,
          provider_error_message: trR.value.provider_error_message ?? null,
        };
      } else {
        translationOutput = notRunMessage("Translation", trR.reason);
      }

      let qaResult: string;
      if (qaR.status === "fulfilled") {
        qaResult = formatQa(qaR.value);
      } else {
        qaResult = notRunMessage("QA", qaR.reason);
      }

      let revisionResult: string;
      if (revR.status === "fulfilled") {
        revisionResult = formatRevision(revR.value);
      } else {
        revisionResult = notRunMessage("Revision", revR.reason);
      }

      let routingResult: string;
      if (routeR.status === "fulfilled") {
        routingResult = formatRouting(routeR.value);
      } else {
        routingResult = notRunMessage("Routing", routeR.reason);
      }

      setDrawerSegment({
        id: row.id,
        ordinal: row.ordinal,
        sourceText,
        tmCandidates,
        glossaryMatches,
        translationOutput,
        generationMeta,
        qaResult,
        revisionResult,
        routingResult,
      });
    } finally {
      setDetailLoading(false);
    }
  }, [rawSegments]);

  const handleRowSelect = useCallback(
    (row: SegmentTableRow) => {
      void loadSegmentDetail(row);
    },
    [loadSegmentDetail],
  );

  const handleCloseDrawer = useCallback(() => {
    setDrawerOpen(false);
    setDrawerSegment(null);
    setHeaderSegmentId(null);
    setSelectedRowId(null);
  }, []);

  const tableBusy = segmentsLoading || rowsLoading;
  const documentsBusy = summariesLoading || docFetchLoading;

  if (documentsError && !documents.length) {
    return (
      <ErrorState
        title="Documents"
        message={documentsError}
        action={
          <p className={execHint}>Ensure parse has run and the translation job exists.</p>
        }
      />
    );
  }

  if (!documents.length && !documentsBusy && !documentsError) {
    return (
      <EmptyState
        title="No documents"
        description="Run Parse on the Parse tab to create documents and segments before browsing here."
      />
    );
  }

  return (
    <div className="space-y-4">
      {documents.length > 1 ? (
        <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-3">
          <label htmlFor="pipeline-doc-select" className={execLabel}>
            Document
          </label>
          <select
            id="pipeline-doc-select"
            className={cn(execField, "max-w-xl")}
            value={activeDocumentId ?? ""}
            onChange={(e) => setActiveDocumentId(e.target.value || null)}
          >
            {documents.map((d) => (
              <option key={d.id} value={d.id}>
                {d.title || d.id}
              </option>
            ))}
          </select>
        </div>
      ) : null}

      {documentsBusy ? (
        <LoadingState message="Loading documents…" />
      ) : null}

      {segmentsError ? (
        <ErrorState title="Segments" message={segmentsError} />
      ) : null}

      {segmentsLoading && !segmentsError ? (
        <LoadingState message="Loading segments for this document…" />
      ) : null}

      {!segmentsLoading && !segmentsError && rawSegments.length === 0 && !tableBusy ? (
        <EmptyState
          title="No segments in this document"
          description="Parse may not have produced segments for this document yet."
        />
      ) : null}

      {rowsLoading && rawSegments.length > 0 ? (
        <LoadingState message="Loading segment metrics (TM, glossary, QA, routing)…" />
      ) : null}

      {tableRows.length > 0 && !rowsLoading ? (
        <SegmentTable
          rows={tableRows}
          title="Segments"
          description="Per-segment snapshot: TM/glossary counts, TM vs MT mode, gen source (TM / OpenAI / mock from translation API), QA, routing. Open row for full detail including generation_mode, provider_name, and used_tm_entry_id."
          onRowSelect={handleRowSelect}
          selectedId={selectedRowId}
        />
      ) : null}

      <SegmentDetailDrawer
        open={drawerOpen}
        onClose={handleCloseDrawer}
        segment={drawerSegment}
        loading={detailLoading}
        headerSegmentId={headerSegmentId}
        title="Segment detail"
      />
    </div>
  );
}

function errMsg(e: unknown): string {
  return e instanceof Error ? e.message : "Request failed";
}
