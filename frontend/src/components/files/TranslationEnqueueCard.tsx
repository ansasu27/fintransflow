"use client";

import type { FormEvent } from "react";
import { useId, useState } from "react";
import { execButtonPrimary, execControlComfortable, execField, execLabel } from "@/lib/execUi";
import { cn } from "@/lib/utils";
import { SectionCard } from "@/components/ui/SectionCard";
import type { TranslationEnqueuePayload } from "./types";

export type TranslationEnqueueCardProps = {
  /** File IDs selected elsewhere (e.g. table); included in the enqueue payload. */
  fileIds?: string[];
  defaultSourceLocale?: string;
  defaultTargetLocale?: string;
  defaultPriority?: "normal" | "high";
  onEnqueue: (payload: TranslationEnqueuePayload) => void | Promise<void>;
  title?: string;
  description?: string;
  submitLabel?: string;
  isSubmitting?: boolean;
  disabled?: boolean;
  className?: string;
};

export function TranslationEnqueueCard({
  fileIds = [],
  defaultSourceLocale = "en-US",
  defaultTargetLocale = "zh-CN",
  defaultPriority = "normal",
  onEnqueue,
  title = "Enqueue translation",
  description = "Send selected files to the translation queue with locale and priority.",
  submitLabel = "Enqueue",
  isSubmitting = false,
  disabled = false,
  className,
}: TranslationEnqueueCardProps) {
  const id = useId();
  const srcId = `${id}-src`;
  const tgtId = `${id}-tgt`;
  const priId = `${id}-pri`;

  const [sourceLocale, setSourceLocale] = useState(defaultSourceLocale);
  const [targetLocale, setTargetLocale] = useState(defaultTargetLocale);
  const [priority, setPriority] = useState<"normal" | "high">(defaultPriority);
  const [localSubmitting, setLocalSubmitting] = useState(false);

  const busy = disabled || isSubmitting || localSubmitting;
  const canSubmit = fileIds.length > 0 && !busy;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    setLocalSubmitting(true);
    try {
      await onEnqueue({
        sourceLocale: sourceLocale.trim(),
        targetLocale: targetLocale.trim(),
        priority,
        fileIds: [...fileIds],
      });
    } finally {
      setLocalSubmitting(false);
    }
  }

  return (
    <SectionCard title={title} description={description} className={className}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="rounded-md border border-[color:var(--exec-border-subtle)] bg-[color:var(--exec-surface-muted)] px-3 py-2 text-xs text-[color:var(--exec-text-muted)]">
          <span className="font-medium text-[color:var(--exec-text)]">{fileIds.length}</span> file
          {fileIds.length === 1 ? "" : "s"} selected
          {fileIds.length === 0 ? (
            <span className="text-[color:var(--exec-text-secondary)]"> — select files in the table to enable enqueue.</span>
          ) : null}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label htmlFor={srcId} className={execLabel}>
              Source locale
            </label>
            <input
              id={srcId}
              name="sourceLocale"
              type="text"
              value={sourceLocale}
              disabled={busy}
              onChange={(e) => setSourceLocale(e.target.value)}
              placeholder="e.g. en-US"
              autoComplete="off"
              className={execField}
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor={tgtId} className={execLabel}>
              Target locale
            </label>
            <input
              id={tgtId}
              name="targetLocale"
              type="text"
              value={targetLocale}
              disabled={busy}
              onChange={(e) => setTargetLocale(e.target.value)}
              placeholder="e.g. zh-CN"
              autoComplete="off"
              className={execField}
            />
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <label htmlFor={priId} className={execLabel}>
              Priority
            </label>
            <select
              id={priId}
              name="priority"
              value={priority}
              disabled={busy}
              onChange={(e) => setPriority(e.target.value as "normal" | "high")}
              className={cn(execField, "max-w-xs sm:max-w-none")}
            >
              <option value="normal">Normal</option>
              <option value="high">High</option>
            </select>
          </div>
        </div>

        <div className="flex justify-end border-t border-[color:var(--exec-border-subtle)] pt-4">
          <button
            type="submit"
            disabled={!canSubmit}
            className={cn(execButtonPrimary, execControlComfortable)}
          >
            {busy ? "Enqueueing…" : submitLabel}
          </button>
        </div>
      </form>
    </SectionCard>
  );
}
