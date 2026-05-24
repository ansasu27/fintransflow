"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { ReactNode } from "react";
import {
  execBackdrop,
  execDrawerPanel,
  execHint,
  execIconButtonQuiet,
  execInsetMutedMd,
  execInsetRow,
  execMetaLabel,
  execMetaValue,
  execMonoMuted,
} from "@/lib/execUi";
import {
  DEMO_PLACEHOLDER_BADGE_LABEL,
  DEMO_PLACEHOLDER_EXPLANATION,
  textContainsDemoPlaceholder,
} from "@/lib/demoPlaceholderText";
import { translationGenerationSummaryLine, translationGenerationTooltip } from "@/lib/translationGenerationDebug";
import { cn } from "@/lib/utils";
import { LoadingState } from "@/components/ui/LoadingState";
import type { SegmentDetail } from "./types";

export type SegmentDetailDrawerProps = {
  open: boolean;
  onClose: () => void;
  segment: SegmentDetail | null;
  /** While true, body shows a loading state (segment may be null). */
  loading?: boolean;
  /** Shown under the title when loading or when segment is not yet set. */
  headerSegmentId?: string | null;
  /** Optional title override */
  title?: string;
  className?: string;
};

function formatTmScore(score: number): string {
  if (score > 1) return `${score.toFixed(0)}%`;
  return `${(score * 100).toFixed(1)}%`;
}

function DetailBlock({
  heading,
  children,
  className,
}: {
  heading: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("space-y-2", className)}>
      <h3 className={execMetaLabel}>{heading}</h3>
      <div className={execInsetMutedMd}>{children}</div>
    </section>
  );
}

function ProseText({ children }: { children: string }) {
  return <p className="whitespace-pre-wrap break-words text-[15px] leading-7 text-[color:var(--exec-text)]">{children}</p>;
}

export function SegmentDetailDrawer({
  open,
  onClose,
  segment,
  loading = false,
  headerSegmentId,
  title = "Segment detail",
  className,
}: SegmentDetailDrawerProps) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);

  if (!mounted || !open) return null;

  const panel = (
    <div className="fixed inset-0 z-[100] flex" aria-hidden={false}>
      <button type="button" aria-label="Close segment detail" className={execBackdrop} onClick={onClose} />
      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="segment-detail-title"
        className={cn(execDrawerPanel, className)}
      >
        <header className="flex shrink-0 items-start justify-between gap-3 border-b border-[color:var(--exec-border-subtle)] px-5 py-4">
          <div className="min-w-0">
            <p id="segment-detail-title" className="text-base font-semibold text-[color:var(--exec-text)]">
              {title}
            </p>
            {segment ? (
              <p className={cn("mt-0.5", execMonoMuted)}>
                ID: {segment.id}
                {segment.ordinal != null ? ` · #${segment.ordinal}` : null}
              </p>
            ) : headerSegmentId ? (
              <p className={cn("mt-0.5", execMonoMuted)}>ID: {headerSegmentId}</p>
            ) : (
              <p className={cn("mt-0.5", execHint)}>Select a segment to inspect.</p>
            )}
          </div>
          <button type="button" onClick={onClose} className={execIconButtonQuiet} aria-label="Close">
            <span className="text-lg leading-none">×</span>
          </button>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {loading ? (
            <LoadingState message="Loading segment detail…" />
          ) : !segment ? (
            <p className={execHint}>No segment selected.</p>
          ) : (
            <div className="space-y-6">
              {textContainsDemoPlaceholder(segment.sourceText) ? (
                <div
                  className="rounded-lg border border-amber-800/35 bg-amber-500/[0.08] px-3 py-2.5 text-xs leading-snug text-amber-950 dark:border-amber-700/40 dark:bg-amber-950/25 dark:text-amber-50/90"
                  role="status"
                >
                  <p className="font-semibold">{DEMO_PLACEHOLDER_BADGE_LABEL} source</p>
                  <p className="mt-1 text-[color:var(--exec-text-secondary)] dark:text-amber-100/85">{DEMO_PLACEHOLDER_EXPLANATION}</p>
                </div>
              ) : null}
              <DetailBlock heading="Source text">
                <ProseText>{segment.sourceText}</ProseText>
              </DetailBlock>

              <DetailBlock heading="TM candidates">
                {segment.tmCandidates.length === 0 ? (
                  <p className={execHint}>No TM hits for this segment.</p>
                ) : (
                  <ul className="space-y-3">
                    {segment.tmCandidates.map((c, i) => (
                      <li key={c.id ?? `${c.target}-${i}`} className={execInsetRow}>
                        <div className="flex flex-wrap items-baseline justify-between gap-2">
                          <span className={cn(execMetaValue, "font-medium")}>{c.target}</span>
                          {c.score != null ? (
                            <span className={cn("text-xs tabular-nums", execHint)}>score {formatTmScore(c.score)}</span>
                          ) : null}
                        </div>
                        {c.source ? (
                          <p className="mt-1 text-xs text-[color:var(--exec-text-muted)]">
                            <span className="font-medium text-[color:var(--exec-text-muted)]">Source: </span>
                            {c.source}
                          </p>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </DetailBlock>

              <DetailBlock heading="Glossary matches">
                {segment.glossaryMatches.length === 0 ? (
                  <p className={execHint}>No glossary terms matched.</p>
                ) : (
                  <ul className="space-y-2">
                    {segment.glossaryMatches.map((g, i) => (
                      <li key={`${g.term}-${i}`} className="flex flex-col gap-0.5 text-sm">
                        <span className="font-semibold text-[color:var(--exec-text)]">{g.term}</span>
                        {g.translation ? (
                          <span className="text-[color:var(--exec-text-secondary)]">→ {g.translation}</span>
                        ) : null}
                        {g.note ? <span className={execHint}>{g.note}</span> : null}
                      </li>
                    ))}
                  </ul>
                )}
              </DetailBlock>

              <DetailBlock heading="Translation output">
                {segment.generationMeta ? (
                  <div
                    className="mb-3 rounded-md border border-dashed border-[color:var(--exec-border-strong)] bg-[color:var(--exec-surface-muted)] px-3 py-2.5"
                    title={translationGenerationTooltip(segment.generationMeta)}
                  >
                    <p className={execMetaLabel}>Generation (debug)</p>
                    <dl className="mt-2 grid gap-x-4 gap-y-1.5 font-mono text-[11px] leading-relaxed text-[color:var(--exec-text)] sm:grid-cols-2">
                      <div>
                        <dt className={execHint}>generation_mode</dt>
                        <dd className="mt-0.5 break-all">{segment.generationMeta.generation_mode}</dd>
                      </div>
                      <div>
                        <dt className={execHint}>provider_name</dt>
                        <dd className="mt-0.5 break-all">{segment.generationMeta.provider_name}</dd>
                      </div>
                      <div className="sm:col-span-2">
                        <dt className={execHint}>used_tm_entry_id</dt>
                        <dd className="mt-0.5 break-all">{segment.generationMeta.used_tm_entry_id ?? "—"}</dd>
                      </div>
                      <div className="sm:col-span-2">
                        <dt className={execHint}>result_source</dt>
                        <dd className="mt-0.5 break-all">{segment.generationMeta.result_source}</dd>
                      </div>
                      {segment.generationMeta.provider_error_kind ? (
                        <div className="sm:col-span-2">
                          <dt className={execHint}>provider_error_kind</dt>
                          <dd className="mt-0.5 break-all">{segment.generationMeta.provider_error_kind}</dd>
                        </div>
                      ) : null}
                      {segment.generationMeta.provider_error_message ? (
                        <div className="sm:col-span-2">
                          <dt className={execHint}>provider_error_message</dt>
                          <dd className="mt-0.5 whitespace-pre-wrap break-words">{segment.generationMeta.provider_error_message}</dd>
                        </div>
                      ) : null}
                    </dl>
                    <p className="mt-2 text-xs leading-snug text-[color:var(--exec-text-secondary)]">
                      {translationGenerationSummaryLine(segment.generationMeta)}
                    </p>
                  </div>
                ) : null}
                {textContainsDemoPlaceholder(segment.sourceText) ? (
                  <p className="mb-2 text-xs font-medium text-amber-950 dark:text-amber-100/85">
                    Translation below is over prototype placeholder source — treat as pipeline demo, not production MT
                    quality.
                  </p>
                ) : null}
                <ProseText>{segment.translationOutput}</ProseText>
              </DetailBlock>

              <DetailBlock heading="QA result">
                <ProseText>{segment.qaResult}</ProseText>
              </DetailBlock>

              <DetailBlock heading="Revision result">
                <ProseText>{segment.revisionResult}</ProseText>
              </DetailBlock>

              <DetailBlock heading="Routing result">
                <ProseText>{segment.routingResult}</ProseText>
              </DetailBlock>
            </div>
          )}
        </div>
      </aside>
    </div>
  );

  return createPortal(panel, document.body);
}
