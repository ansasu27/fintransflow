"use client";

import { cn } from "@/lib/utils";
import {
  execTable,
  execTableRowInteractive,
  execTableRowSelected,
  execTableTd,
  execTableTh,
  execTableThead,
  execTableTbody,
} from "@/lib/execUi";
import { SectionCard } from "@/components/ui/SectionCard";
import { DEMO_PLACEHOLDER_BADGE_LABEL } from "@/lib/demoPlaceholderText";
import { translationGenerationShortLabel, translationGenerationTooltip } from "@/lib/translationGenerationDebug";
import type { GenerationMode, SegmentQaStatus, SegmentTableRow } from "./types";

export type SegmentTableProps = {
  rows: SegmentTableRow[];
  title?: string;
  description?: string;
  /** Called when a row is activated */
  onRowSelect?: (row: SegmentTableRow) => void;
  selectedId?: string | null;
  emptyMessage?: string;
  className?: string;
};

function CountPill({ label, count }: { label: string; count: number }) {
  const tone =
    count > 0
      ? "bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]"
      : "bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-muted)] ring-[color:var(--exec-border)]";
  return (
    <span
      title={`${label}: ${count}`}
      className={cn(
        "inline-flex min-w-[2.25rem] justify-center rounded-md px-1.5 py-0.5 text-xs font-semibold tabular-nums ring-1 ring-inset",
        tone,
      )}
    >
      {count}
    </span>
  );
}

function ModeBadge({ mode }: { mode: GenerationMode }) {
  const map: Record<GenerationMode, { label: string; className: string }> = {
    tm: { label: "TM", className: "border-l-slate-500/60 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]" },
    mt: { label: "MT", className: "border-l-slate-600/50 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]" },
    hybrid: { label: "Hybrid", className: "border-l-slate-500/40 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]" },
    human: { label: "Human", className: "border-l-emerald-900/35 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]" },
    unknown: {
      label: "—",
      className:
        "border-l-transparent bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-muted)] ring-[color:var(--exec-border)]",
    },
  };
  const m = map[mode];
  return (
    <span
      className={cn(
        "inline-flex min-w-[3rem] justify-center rounded-md border-l-2 px-1.5 py-0.5 text-xs font-medium ring-1 ring-inset",
        m.className,
      )}
    >
      {m.label}
    </span>
  );
}

function QaBadge({ status }: { status: SegmentQaStatus }) {
  const map: Record<SegmentQaStatus, string> = {
    pass: "border-l-emerald-900/35 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]",
    fail: "border-l-rose-800/45 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]",
    warning: "border-l-amber-900/30 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]",
    pending:
      "border-l-transparent bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-muted)] ring-[color:var(--exec-border)]",
    skipped:
      "border-l-transparent bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-muted)] ring-[color:var(--exec-border)]",
  };
  const labels: Record<SegmentQaStatus, string> = {
    pass: "Pass",
    fail: "Fail",
    warning: "Warn",
    pending: "…",
    skipped: "Skip",
  };
  return (
    <span
      title={`QA: ${status}`}
      className={cn(
        "inline-flex min-w-[2.75rem] justify-center rounded-md border-l-2 px-1.5 py-0.5 text-xs font-semibold ring-1 ring-inset",
        map[status],
      )}
    >
      {labels[status]}
    </span>
  );
}

function RoutingPill({ label }: { label: string }) {
  return (
    <span
      title={label}
      className="inline-block max-w-[8rem] truncate rounded-md bg-[color:var(--exec-surface-muted)] px-1.5 py-0.5 text-xs font-medium text-[color:var(--exec-text-secondary)] ring-1 ring-[color:var(--exec-border)]"
    >
      {label || "—"}
    </span>
  );
}

function GenSourcePill({ row }: { row: SegmentTableRow }) {
  const meta = row.generationMeta;
  if (!meta) {
    return (
      <span
        title="Translation not loaded or generation has not run yet."
        className="inline-flex min-w-[3.25rem] justify-center rounded-md border-l-2 border-l-transparent bg-[color:var(--exec-surface-muted)] px-1.5 py-0.5 text-xs font-medium text-[color:var(--exec-text-muted)] ring-1 ring-inset ring-[color:var(--exec-border)]"
      >
        —
      </span>
    );
  }
  const { text, variant } = translationGenerationShortLabel(meta);
  const tone =
    variant === "tm"
      ? "border-l-slate-500/60 text-[color:var(--exec-text-secondary)]"
      : variant === "openai"
        ? "border-l-indigo-700/50 text-[color:var(--exec-text-secondary)]"
        : variant === "mock"
          ? "border-l-amber-800/45 text-[color:var(--exec-text-secondary)]"
          : "border-l-transparent text-[color:var(--exec-text-muted)]";
  return (
    <span
      title={translationGenerationTooltip(meta)}
      className={cn(
        "inline-flex max-w-[5.5rem] min-w-[3.25rem] justify-center truncate rounded-md border-l-2 bg-[color:var(--exec-surface-muted)] px-1.5 py-0.5 text-xs font-semibold ring-1 ring-inset ring-[color:var(--exec-border)]",
        tone,
      )}
    >
      {text}
    </span>
  );
}

export function SegmentTable({
  rows,
  title = "Segments",
  description = "Translation units with TM, glossary, generation source (debug), mode, QA, and routing.",
  onRowSelect,
  selectedId,
  emptyMessage = "No segments loaded.",
  className,
}: SegmentTableProps) {
  return (
    <SectionCard title={title} description={description} padded={false} className={className}>
      <div className="overflow-x-auto">
        <table className={execTable}>
          <thead className={execTableThead}>
            <tr>
              <th scope="col" className={cn(execTableTh, "w-12 whitespace-nowrap")}>
                #
              </th>
              <th scope="col" className={cn(execTableTh, "min-w-[12rem]")}>
                Source preview
              </th>
              <th scope="col" className={cn(execTableTh, "whitespace-nowrap px-2 text-center sm:px-2")}>
                TM
              </th>
              <th scope="col" className={cn(execTableTh, "whitespace-nowrap px-2 text-center sm:px-2")}>
                Gloss
              </th>
              <th scope="col" className={cn(execTableTh, "whitespace-nowrap px-2 text-center sm:px-2")}>
                Mode
              </th>
              <th scope="col" className={cn(execTableTh, "min-w-[5rem] whitespace-nowrap px-2 text-center sm:px-2")}>
                Gen source
              </th>
              <th scope="col" className={cn(execTableTh, "whitespace-nowrap px-2 text-center sm:px-2")}>
                QA
              </th>
              <th scope="col" className={cn(execTableTh, "min-w-[6rem]")}>
                Routing
              </th>
            </tr>
          </thead>
          <tbody className={execTableTbody}>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={8} className={cn(execTableTd, "py-10 text-center text-[color:var(--exec-text-muted)]")}>
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              rows.map((row, index) => {
                const ord = row.ordinal ?? index + 1;
                const interactive = Boolean(onRowSelect);
                const selected = selectedId === row.id;
                return (
                  <tr
                    key={row.id}
                    onClick={interactive ? () => onRowSelect?.(row) : undefined}
                    onKeyDown={
                      interactive
                        ? (e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              onRowSelect?.(row);
                            }
                          }
                        : undefined
                    }
                    tabIndex={interactive ? 0 : undefined}
                    className={cn(interactive && execTableRowInteractive, selected && execTableRowSelected)}
                  >
                    <td className={cn(execTableTd, "whitespace-nowrap font-mono text-xs text-[color:var(--exec-text-muted)]")}>
                      {ord}
                    </td>
                    <td
                      className={cn(
                        execTableTd,
                        "max-w-xs text-[color:var(--exec-text)]",
                        row.sourceIsDemoPlaceholder && "bg-amber-500/[0.06]",
                      )}
                      title={row.sourcePreview}
                    >
                      <div className="flex min-w-0 items-start gap-2">
                        {row.sourceIsDemoPlaceholder ? (
                          <span
                            title="Prototype placeholder source (file metadata stub, not extracted document text)."
                            className="mt-0.5 shrink-0 rounded border border-amber-800/35 bg-amber-500/10 px-1 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-950 dark:text-amber-100/90"
                          >
                            Demo
                          </span>
                        ) : null}
                        <span className="min-w-0 truncate">{row.sourcePreview}</span>
                      </div>
                    </td>
                    <td className={cn(execTableTd, "px-2 text-center sm:px-2")}>
                      <CountPill label="TM candidates" count={row.tmCandidateCount} />
                    </td>
                    <td className={cn(execTableTd, "px-2 text-center sm:px-2")}>
                      <CountPill label="Glossary matches" count={row.glossaryMatchCount} />
                    </td>
                    <td className={cn(execTableTd, "px-2 text-center sm:px-2")}>
                      <ModeBadge mode={row.generationMode} />
                    </td>
                    <td className={cn(execTableTd, "px-2 text-center sm:px-2")}>
                      <GenSourcePill row={row} />
                    </td>
                    <td className={cn(execTableTd, "px-2 text-center sm:px-2")}>
                      <QaBadge status={row.qaStatus} />
                    </td>
                    <td className={execTableTd}>
                      <RoutingPill label={row.routingLabel} />
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </SectionCard>
  );
}
