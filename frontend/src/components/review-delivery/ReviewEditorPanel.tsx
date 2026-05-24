"use client";

import type { FormEvent } from "react";
import { useId } from "react";
import {
  execButtonPrimary,
  execCheckbox,
  execControlComfortable,
  execHint,
  execMetaLabel,
  execTextarea,
} from "@/lib/execUi";
import {
  DEMO_PLACEHOLDER_BADGE_LABEL,
  DEMO_PLACEHOLDER_EXPLANATION,
  textContainsDemoPlaceholder,
} from "@/lib/demoPlaceholderText";
import { translationGenerationSummaryLine, translationGenerationTooltip } from "@/lib/translationGenerationDebug";
import { cn } from "@/lib/utils";
import { ActionButtonRow } from "@/components/ui/ActionButtonRow";
import { SectionCard } from "@/components/ui/SectionCard";
import type { ReviewEditorValue } from "./types";

export type ReviewEditorPanelProps = {
  value: ReviewEditorValue;
  onChange: (next: ReviewEditorValue) => void;
  onSave: () => void | Promise<void>;
  title?: string;
  description?: string;
  isSaving?: boolean;
  disabled?: boolean;
  saveLabel?: string;
  className?: string;
};

function ReadonlyBlock({
  label,
  text,
  demoOutput,
}: {
  label: string;
  text: string;
  /** When true, frame as demo/placeholder-derived output (not production-quality translation). */
  demoOutput?: boolean;
}) {
  return (
    <div className="space-y-1.5">
      <p className={cn("text-xs font-semibold uppercase tracking-wide text-[color:var(--exec-text-muted)]")}>
        {label}
        {demoOutput ? (
          <span className="ml-2 font-normal normal-case text-amber-900/90 dark:text-amber-200/90">(demo / not real extract)</span>
        ) : null}
      </p>
      <div
        className={cn(
          "rounded-md border px-3 py-2.5 text-sm leading-relaxed text-[color:var(--exec-text)]",
          demoOutput
            ? "border-dashed border-amber-800/40 bg-amber-500/[0.07] dark:border-amber-700/45 dark:bg-amber-950/20"
            : "border-[color:var(--exec-border-subtle)] bg-[color:var(--exec-surface-muted)]",
        )}
      >
        <p className="whitespace-pre-wrap break-words">{text || "—"}</p>
      </div>
    </div>
  );
}

export function ReviewEditorPanel({
  value,
  onChange,
  onSave,
  title = "Review editor",
  description = "Compare machine and revised output, finalize text, and record notes.",
  isSaving = false,
  disabled = false,
  saveLabel = "Save review",
  className,
}: ReviewEditorPanelProps) {
  const id = useId();
  const finalId = `${id}-final`;
  const notesId = `${id}-notes`;
  const approvedId = `${id}-approved`;

  const busy = disabled || isSaving;
  const sourceIsPlaceholder = textContainsDemoPlaceholder(value.sourceText);

  function patch(partial: Partial<ReviewEditorValue>) {
    onChange({ ...value, ...partial });
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    await onSave();
  }

  return (
    <SectionCard title={title} description={description} className={className}>
      <form onSubmit={handleSubmit} className="space-y-5">
        {sourceIsPlaceholder ? (
          <div
            className="rounded-lg border border-amber-800/35 bg-amber-500/[0.08] px-3 py-2.5 text-xs leading-snug text-amber-950 dark:border-amber-700/40 dark:bg-amber-950/25 dark:text-amber-50/90"
            role="status"
          >
            <p className="font-semibold">{DEMO_PLACEHOLDER_BADGE_LABEL} segment</p>
            <p className="mt-1 text-[color:var(--exec-text-secondary)] dark:text-amber-100/85">{DEMO_PLACEHOLDER_EXPLANATION}</p>
          </div>
        ) : null}
        <ReadonlyBlock label="Source text" text={value.sourceText} />
        {value.initialGenerationMeta ? (
          <div
            className="rounded-md border border-dashed border-[color:var(--exec-border-strong)] bg-[color:var(--exec-surface-muted)] px-3 py-2.5"
            title={translationGenerationTooltip(value.initialGenerationMeta)}
          >
            <p className={execMetaLabel}>Initial translation — generation (debug)</p>
            <dl className="mt-2 grid gap-x-4 gap-y-1 font-mono text-[11px] leading-relaxed text-[color:var(--exec-text)] sm:grid-cols-3">
              <div>
                <dt className={execHint}>generation_mode</dt>
                <dd className="mt-0.5 break-all">{value.initialGenerationMeta.generation_mode}</dd>
              </div>
              <div>
                <dt className={execHint}>provider_name</dt>
                <dd className="mt-0.5 break-all">{value.initialGenerationMeta.provider_name}</dd>
              </div>
              <div>
                <dt className={execHint}>used_tm_entry_id</dt>
                <dd className="mt-0.5 break-all">{value.initialGenerationMeta.used_tm_entry_id ?? "—"}</dd>
              </div>
              <div className="sm:col-span-3">
                <dt className={execHint}>result_source</dt>
                <dd className="mt-0.5 break-all">{value.initialGenerationMeta.result_source}</dd>
              </div>
              {value.initialGenerationMeta.provider_error_kind ? (
                <div className="sm:col-span-3">
                  <dt className={execHint}>provider_error_kind</dt>
                  <dd className="mt-0.5 break-all">{value.initialGenerationMeta.provider_error_kind}</dd>
                </div>
              ) : null}
              {value.initialGenerationMeta.provider_error_message ? (
                <div className="sm:col-span-3">
                  <dt className={execHint}>provider_error_message</dt>
                  <dd className="mt-0.5 whitespace-pre-wrap break-words">{value.initialGenerationMeta.provider_error_message}</dd>
                </div>
              ) : null}
            </dl>
            <p className="mt-2 text-xs text-[color:var(--exec-text-secondary)]">
              {translationGenerationSummaryLine(value.initialGenerationMeta)}
            </p>
          </div>
        ) : null}
        <div className="grid gap-4 lg:grid-cols-2">
          <ReadonlyBlock label="Initial translation" text={value.initialTranslation} demoOutput={sourceIsPlaceholder} />
          <ReadonlyBlock label="Revised translation (system / MT)" text={value.revisedTranslation} demoOutput={sourceIsPlaceholder} />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={finalId} className={cn("text-xs font-semibold uppercase tracking-wide text-[color:var(--exec-text-muted)]")}>
            Final translation
            {sourceIsPlaceholder ? (
              <span className="ml-2 font-normal normal-case text-amber-900/90 dark:text-amber-200/90">(demo / not real extract)</span>
            ) : null}
          </label>
          <textarea
            id={finalId}
            name="finalTranslation"
            rows={5}
            value={value.finalTranslation}
            disabled={busy}
            onChange={(e) => patch({ finalTranslation: e.target.value })}
            placeholder="Approved target text for delivery…"
            className={cn(
              execTextarea,
              "min-h-[7.5rem]",
              sourceIsPlaceholder &&
                "border-dashed border-amber-800/45 bg-amber-500/[0.05] dark:border-amber-700/50 dark:bg-amber-950/15",
            )}
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={notesId} className={cn("text-xs font-semibold uppercase tracking-wide text-[color:var(--exec-text-muted)]")}>
            Review notes
          </label>
          <textarea
            id={notesId}
            name="reviewNotes"
            rows={3}
            value={value.reviewNotes}
            disabled={busy}
            onChange={(e) => patch({ reviewNotes: e.target.value })}
            placeholder="Internal notes, terminology decisions, handoff to PM…"
            className={execTextarea}
          />
        </div>

        <div className="flex flex-col gap-3 rounded-md border border-[color:var(--exec-border-subtle)] bg-[color:var(--exec-surface-muted)] px-3 py-3 sm:flex-row sm:items-center sm:justify-between">
          <label htmlFor={approvedId} className="flex cursor-pointer items-center gap-3">
            <input
              id={approvedId}
              name="approved"
              type="checkbox"
              checked={value.approved}
              disabled={busy}
              onChange={(e) => patch({ approved: e.target.checked })}
              className={execCheckbox}
            />
            <span className="text-sm font-medium text-[color:var(--exec-text)]">Approved for delivery</span>
          </label>
          <p className="text-xs text-[color:var(--exec-text-muted)] sm:text-right">
            Segment <span className="font-mono text-[color:var(--exec-text-secondary)]">{value.segmentId}</span>
          </p>
        </div>

        <div className="border-t border-[color:var(--exec-border-subtle)] pt-4">
          <ActionButtonRow align="end">
            <button
              type="submit"
              disabled={busy}
              className={cn(execButtonPrimary, execControlComfortable, "min-w-[8rem]")}
            >
              {isSaving ? "Saving…" : saveLabel}
            </button>
          </ActionButtonRow>
        </div>
      </form>
    </SectionCard>
  );
}
