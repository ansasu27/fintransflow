"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiError,
  getDeliveryPreview,
  getProjectDeliveryStatus,
  getReviewQueue,
  getReviewSummary,
  getSegmentFinal,
  getSegmentTranslation,
  getTranslationJob,
  postDeliverTranslationJob,
  postFinalizeTranslationJob,
  postSegmentReview,
  type ProjectDeliveryStatusReadDto,
  type ReviewQueueItemDto,
  type ReviewSummaryReadDto,
} from "@/lib/api";
import { sortWithDemoPlaceholdersLast, textContainsDemoPlaceholder } from "@/lib/demoPlaceholderText";
import { ConsoleMain } from "@/components/layout/ConsoleMain";
import { execButtonPrimary, execButtonSecondary } from "@/lib/execUi";
import {
  DeliveryPreviewTable,
  DeliveryStatusCard,
  ReviewEditorPanel,
  ReviewQueueTable,
  ReviewSummaryCard,
  type DeliveryPreviewRow,
  type DeliveryBatchStatus,
  type ReviewEditorValue,
  type ReviewQueueRow,
} from "@/components/review-delivery";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";

const emptyEditor = (): ReviewEditorValue => ({
  segmentId: "",
  sourceText: "",
  initialTranslation: "",
  initialGenerationMeta: null,
  revisedTranslation: "",
  finalTranslation: "",
  reviewNotes: "",
  approved: true,
});

function truncateSource(s: string, max = 96): string {
  if (s.length <= max) return s;
  return `${s.slice(0, max)}…`;
}

function mapQueueRows(items: ReviewQueueItemDto[], selectedId: string | null): ReviewQueueRow[] {
  return items.map((item, index) => {
    const high = item.routing_label === "high_risk";
    return {
      id: item.segment_id,
      ordinal: index + 1,
      sourcePreview: truncateSource(item.source_text),
      sourceIsDemoPlaceholder: textContainsDemoPlaceholder(item.source_text),
      status:
        selectedId === item.segment_id ? "in_progress" : high ? "blocked" : "queued",
      priority: high ? "high" : "normal",
      flag: high ? "high_risk" : item.routing_reasons[0] ?? item.routing_label,
    };
  });
}

function mapDeliveryStatus(ds: ProjectDeliveryStatusReadDto): DeliveryBatchStatus {
  if (ds.delivered) return "delivered";
  if (ds.ready_for_delivery) return "ready";
  const tj = ds.translation_job_status;
  if (tj === "failed") return "failed";
  if (tj === "completed") return "partial";
  if (tj === "in_progress" || tj === "queued") return "preparing";
  return "draft";
}

function previewToRows(data: { segments: { segment_id: string; order_index: number; final_translation: string }[] }): DeliveryPreviewRow[] {
  return data.segments.map((s) => ({
    id: `${s.segment_id}-${s.order_index}`,
    order: s.order_index + 1,
    segmentId: s.segment_id,
    sourceExcerpt: undefined,
    finalText: s.final_translation,
    finalReflectsDemoPlaceholder: textContainsDemoPlaceholder(s.final_translation),
  }));
}

type ReviewProjectClientProps = {
  projectId: string;
};

export function ReviewProjectClient({ projectId }: ReviewProjectClientProps) {
  const [jobPhase, setJobPhase] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [dataPhase, setDataPhase] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [jobError, setJobError] = useState<string | null>(null);
  const [dataError, setDataError] = useState<string | null>(null);

  const [translationJobId, setTranslationJobId] = useState<string | null>(null);
  const [summary, setSummary] = useState<ReviewSummaryReadDto | null>(null);
  const [queueItems, setQueueItems] = useState<ReviewQueueItemDto[]>([]);
  const [delivery, setDelivery] = useState<ProjectDeliveryStatusReadDto | null>(null);

  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);
  const [editorValue, setEditorValue] = useState<ReviewEditorValue>(emptyEditor);
  const [editorLoading, setEditorLoading] = useState(false);

  const [saving, setSaving] = useState(false);
  const [actionBusy, setActionBusy] = useState<"finalize" | "deliver" | null>(null);
  const [previewRows, setPreviewRows] = useState<DeliveryPreviewRow[]>([]);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  const refreshData = useCallback(async () => {
    if (!translationJobId) return;
    setDataPhase("loading");
    setDataError(null);
    try {
      const [sum, queue, ds] = await Promise.all([
        getReviewSummary(translationJobId),
        getReviewQueue(translationJobId),
        getProjectDeliveryStatus(projectId),
      ]);
      setSummary(sum);
      setQueueItems(queue.items);
      setDelivery(ds);
      setDataPhase("ready");
    } catch (e) {
      setDataPhase("error");
      setDataError(e instanceof Error ? e.message : "Failed to load review data");
    }
  }, [projectId, translationJobId]);

  useEffect(() => {
    let cancelled = false;
    async function loadJob() {
      setJobPhase("loading");
      setJobError(null);
      try {
        const job = await getTranslationJob(projectId);
        if (cancelled) return;
        setTranslationJobId(job.id);
        setJobPhase("ready");
      } catch (e) {
        if (cancelled) return;
        setJobPhase("error");
        setJobError(e instanceof Error ? e.message : "Could not load translation job");
      }
    }
    loadJob();
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  /** New job: drop stale queue/selection before refresh so auto-select never uses another job's segments. */
  useEffect(() => {
    setSelectedSegmentId(null);
    setQueueItems([]);
  }, [translationJobId]);

  useEffect(() => {
    if (jobPhase !== "ready" || !translationJobId) return;
    void refreshData();
  }, [jobPhase, translationJobId, refreshData]);

  const loadEditorForSegment = useCallback(
    async (segmentId: string, item: ReviewQueueItemDto) => {
      setEditorLoading(true);
      try {
        let initial = "";
        let initialGenerationMeta: ReviewEditorValue["initialGenerationMeta"] = null;
        try {
          const tr = await getSegmentTranslation(segmentId);
          initial = tr.target_text;
          initialGenerationMeta = {
            generation_mode: tr.generation_mode,
            provider_name: tr.provider_name,
            used_tm_entry_id: tr.used_tm_entry_id,
            result_source: tr.result_source,
            provider_error_kind: tr.provider_error_kind ?? null,
            provider_error_message: tr.provider_error_message ?? null,
          };
        } catch {
          // generation may not exist for edge cases
        }
        let finalText = item.revised_translation;
        try {
          const fin = await getSegmentFinal(segmentId);
          finalText = fin.final_translation;
        } catch (e) {
          if (!(e instanceof ApiError) || e.status !== 404) {
            /* keep default */
          }
        }
        setEditorValue({
          segmentId,
          sourceText: item.source_text,
          initialTranslation: initial,
          initialGenerationMeta,
          revisedTranslation: item.revised_translation,
          finalTranslation: finalText,
          reviewNotes: "",
          approved: true,
        });
      } finally {
        setEditorLoading(false);
      }
    },
    [],
  );

  const sortedQueueItems = useMemo(
    () => sortWithDemoPlaceholdersLast(queueItems, (q) => textContainsDemoPlaceholder(q.source_text)),
    [queueItems],
  );

  /** Prefer a real extracted segment when nothing is selected or the selection left the queue. */
  useEffect(() => {
    if (dataPhase !== "ready" || queueItems.length === 0) return;
    const ids = new Set(queueItems.map((q) => q.segment_id));
    if (selectedSegmentId != null && ids.has(selectedSegmentId)) return;

    const pick =
      sortedQueueItems.find((q) => !textContainsDemoPlaceholder(q.source_text)) ?? sortedQueueItems[0];
    if (!pick) return;
    setSelectedSegmentId(pick.segment_id);
    void loadEditorForSegment(pick.segment_id, pick);
  }, [dataPhase, queueItems, sortedQueueItems, selectedSegmentId, loadEditorForSegment]);

  const handleSelectRow = useCallback(
    (row: ReviewQueueRow) => {
      const item = queueItems.find((q) => q.segment_id === row.id);
      if (!item) return;
      setSelectedSegmentId(row.id);
      void loadEditorForSegment(row.id, item);
    },
    [queueItems, loadEditorForSegment],
  );

  const handleSave = useCallback(async () => {
    if (!editorValue.segmentId) return;
    setSaving(true);
    setDataError(null);
    try {
      const out = await postSegmentReview(editorValue.segmentId, {
        final_translation: editorValue.finalTranslation.trim(),
        review_notes: editorValue.reviewNotes.trim(),
        approved: editorValue.approved,
      });
      setEditorValue((v) => ({
        ...v,
        finalTranslation: out.final_translation,
        reviewNotes: out.review_notes,
        approved: out.approved,
      }));
      await refreshData();
    } catch (e) {
      setDataError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }, [editorValue, refreshData]);

  const handleFinalize = useCallback(async () => {
    if (!translationJobId) return;
    setActionBusy("finalize");
    setDataError(null);
    try {
      await postFinalizeTranslationJob(translationJobId);
      await refreshData();
      setDelivery(await getProjectDeliveryStatus(projectId));
    } catch (e) {
      setDataError(e instanceof Error ? e.message : "Finalize failed");
    } finally {
      setActionBusy(null);
    }
  }, [translationJobId, projectId, refreshData]);

  const handleDeliver = useCallback(async () => {
    if (!translationJobId) return;
    setActionBusy("deliver");
    setDataError(null);
    try {
      await postDeliverTranslationJob(translationJobId);
      await refreshData();
      setDelivery(await getProjectDeliveryStatus(projectId));
    } catch (e) {
      setDataError(e instanceof Error ? e.message : "Deliver failed");
    } finally {
      setActionBusy(null);
    }
  }, [translationJobId, projectId, refreshData]);

  const handleLoadPreview = useCallback(async () => {
    if (!translationJobId) return;
    setPreviewLoading(true);
    setPreviewError(null);
    try {
      const prev = await getDeliveryPreview(translationJobId);
      setPreviewRows(previewToRows(prev));
    } catch (e) {
      setPreviewRows([]);
      setPreviewError(e instanceof Error ? e.message : "Could not load delivery preview");
    } finally {
      setPreviewLoading(false);
    }
  }, [translationJobId]);

  const loading = jobPhase === "loading" || (jobPhase === "ready" && dataPhase === "loading");
  const ready = jobPhase === "ready" && dataPhase === "ready" && translationJobId;

  const headerActions = (
    <>
      <button
        type="button"
        className={execButtonPrimary}
        disabled={!translationJobId || actionBusy !== null}
        onClick={() => void handleFinalize()}
      >
        {actionBusy === "finalize" ? "Finalizing…" : "Finalize"}
      </button>
      <button
        type="button"
        className={execButtonSecondary}
        disabled={!translationJobId || previewLoading}
        onClick={() => void handleLoadPreview()}
      >
        {previewLoading ? "Loading preview…" : "Load delivery preview"}
      </button>
      <button
        type="button"
        className={execButtonPrimary}
        disabled={!translationJobId || actionBusy !== null}
        onClick={() => void handleDeliver()}
      >
        {actionBusy === "deliver" ? "Delivering…" : "Deliver"}
      </button>
    </>
  );

  return (
    <ConsoleMain width="wide">
      <PageHeader
        title="Human review"
        description={`Project ${projectId} — translation job ${translationJobId ?? "…"}`}
        actions={headerActions}
      />

      {jobError ? (
        <div className="mt-4">
          <ErrorState message={jobError} title="Translation job" />
        </div>
      ) : null}

      {dataError && jobPhase === "ready" ? (
        <div className="mt-4">
          <ErrorState message={dataError} title="Review data" />
        </div>
      ) : null}

      {loading ? (
        <div className="mt-6">
          <LoadingState message="Loading project review data…" />
        </div>
      ) : null}

      {ready && summary && delivery && !loading ? (
        <div className="mt-6 space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <ReviewSummaryCard
              title="Review progress"
              stats={[
                { label: "Total", value: summary.total_review_items },
                { label: "Pending", value: summary.pending_count, hint: "Awaiting submission" },
                { label: "Reviewed", value: summary.reviewed_count },
                { label: "Approved", value: summary.approved_count },
              ]}
            />
            <DeliveryStatusCard
              batchId={translationJobId}
              status={mapDeliveryStatus(delivery)}
              subtitle={`Project ${delivery.project_status}`}
              detail={
                delivery.ready_for_delivery
                  ? "Project is ready for delivery handoff (after finalize + workflow gates)."
                  : "Complete reviews and finalize the translation job to reach delivery."
              }
              meta={[
                { label: "Translation job", value: delivery.translation_job_status ?? "—" },
                { label: "Ready for delivery", value: delivery.ready_for_delivery ? "Yes" : "No" },
                { label: "Delivered", value: delivery.delivered ? "Yes" : "No" },
              ]}
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-2 lg:items-start">
            <ReviewQueueTable
              rows={mapQueueRows(sortedQueueItems, selectedSegmentId)}
              onRowSelect={handleSelectRow}
              selectedId={selectedSegmentId}
              description="Extracted document segments are listed first. Prototype file-registry stubs are grouped at the bottom and marked Demo-only."
              emptyMessage="No segments require human review (run routing, or all segments passed)."
            />
            <div className="space-y-3">
              {editorLoading ? (
                <LoadingState message="Loading segment…" />
              ) : selectedSegmentId ? (
                <ReviewEditorPanel
                  value={editorValue}
                  onChange={setEditorValue}
                  onSave={() => void handleSave()}
                  isSaving={saving}
                  disabled={!editorValue.segmentId}
                />
              ) : (
                <EmptyState
                  title="Select a segment"
                  description="Choose a row in the review queue (real segments are listed first). Stubs are deprioritized for the demo."
                />
              )}
            </div>
          </div>

          {previewError ? (
            <ErrorState title="Delivery preview" message={previewError} />
          ) : null}

          {previewLoading ? (
            <LoadingState message="Loading delivery preview…" />
          ) : null}

          {!previewLoading && previewRows.length > 0 ? (
            <DeliveryPreviewTable
              rows={previewRows}
              title="Delivery preview"
              description="Ordered final text (after finalize). Rows that still carry prototype stub markers appear last and are visually muted."
              placeDemoStubsLast
              emptyMessage="No segments in preview."
            />
          ) : null}
        </div>
      ) : null}
    </ConsoleMain>
  );
}
