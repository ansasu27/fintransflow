import { cn } from "@/lib/utils";
import {
  execBorderTopSubtle,
  execInsetMutedSm,
  execMetaLabel,
  execPillSm,
} from "@/lib/execUi";
import { ActionButtonRow } from "@/components/ui/ActionButtonRow";
import { SectionCard } from "@/components/ui/SectionCard";
import type {
  OcrPipelineState,
  PreprocessingJobStatus,
  PreprocessingStatusCardProps,
  ReviewPipelineState,
} from "./types";

function accentJob(status: PreprocessingJobStatus): string {
  const map: Record<PreprocessingJobStatus, string> = {
    queued: "border-l-slate-400",
    running: "border-l-slate-600/55",
    succeeded: "border-l-emerald-900/40",
    failed: "border-l-rose-800/45",
    cancelled: "border-l-slate-400",
  };
  return map[status] ?? "border-l-slate-400";
}

function accentPipeline(state: OcrPipelineState | ReviewPipelineState): string {
  const map: Record<string, string> = {
    not_required: "border-l-transparent",
    pending: "border-l-amber-900/35",
    in_progress: "border-l-slate-600/50",
    completed: "border-l-emerald-900/40",
    failed: "border-l-rose-800/45",
    needs_review: "border-l-slate-500/50",
  };
  return map[state] ?? "border-l-slate-400";
}

function labelJob(status: PreprocessingJobStatus): string {
  const labels: Record<PreprocessingJobStatus, string> = {
    queued: "Queued",
    running: "Running",
    succeeded: "Succeeded",
    failed: "Failed",
    cancelled: "Cancelled",
  };
  return labels[status] ?? status;
}

function labelOcr(state: OcrPipelineState): string {
  const labels: Record<OcrPipelineState, string> = {
    not_required: "Not required",
    pending: "Pending",
    in_progress: "In progress",
    completed: "Completed",
    failed: "Failed",
    needs_review: "Needs review",
  };
  return labels[state] ?? state;
}

function labelReview(state: ReviewPipelineState): string {
  const labels: Record<ReviewPipelineState, string> = {
    not_required: "Not required",
    pending: "Pending",
    in_progress: "In progress",
    completed: "Completed",
    failed: "Failed",
  };
  return labels[state] ?? state;
}

export function PreprocessingStatusCard({
  jobId,
  jobStatus,
  ocrState,
  reviewState,
  detail,
  actions,
  className,
}: PreprocessingStatusCardProps) {
  return (
    <SectionCard title="Preprocessing" description={`Job ${jobId}`} className={className}>
      <div className="space-y-4">
        <dl className="grid gap-3 sm:grid-cols-3">
          <div>
            <dt className={execMetaLabel}>Job status</dt>
            <dd className="mt-1">
              <span className={cn(execPillSm, accentJob(jobStatus))}>{labelJob(jobStatus)}</span>
            </dd>
          </div>
          <div>
            <dt className={execMetaLabel}>OCR</dt>
            <dd className="mt-1">
              <span className={cn(execPillSm, accentPipeline(ocrState))}>{labelOcr(ocrState)}</span>
            </dd>
          </div>
          <div>
            <dt className={execMetaLabel}>Review</dt>
            <dd className="mt-1">
              <span className={cn(execPillSm, accentPipeline(reviewState))}>{labelReview(reviewState)}</span>
            </dd>
          </div>
        </dl>

        {detail ? <p className={execInsetMutedSm}>{detail}</p> : null}

        {actions ? (
          <div className={cn("pt-4", execBorderTopSubtle)}>
            <ActionButtonRow align="end">{actions}</ActionButtonRow>
          </div>
        ) : null}
      </div>
    </SectionCard>
  );
}
