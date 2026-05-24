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
import { DEMO_PLACEHOLDER_EXPLANATION } from "@/lib/demoPlaceholderText";
import type { ReviewQueueRow } from "./types";

export type ReviewQueueTableProps = {
  rows: ReviewQueueRow[];
  title?: string;
  description?: string;
  onRowSelect?: (row: ReviewQueueRow) => void;
  selectedId?: string | null;
  emptyMessage?: string;
  className?: string;
};

function RowStatusBadge({ status }: { status: ReviewQueueRow["status"] }) {
  const map: Record<ReviewQueueRow["status"], { label: string; className: string }> = {
    queued: {
      label: "Queued",
      className: "border-l-slate-400 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-muted)] ring-[color:var(--exec-border)]",
    },
    in_progress: {
      label: "In progress",
      className:
        "border-l-slate-600/50 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]",
    },
    blocked: {
      label: "Blocked",
      className:
        "border-l-amber-900/30 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)] ring-[color:var(--exec-border)]",
    },
  };
  const m = map[status];
  return (
    <span
      className={cn(
        "inline-flex rounded-md border-l-2 px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
        m.className,
      )}
    >
      {m.label}
    </span>
  );
}

function PriorityBadge({ p }: { p: NonNullable<ReviewQueueRow["priority"]> }) {
  if (p === "high") {
    return (
      <span className="rounded-md border-l-2 border-l-rose-800/40 bg-[color:var(--exec-surface-muted)] px-1.5 py-0.5 text-xs font-medium text-[color:var(--exec-text-secondary)] ring-1 ring-[color:var(--exec-border)]">
        High
      </span>
    );
  }
  return (
    <span className="rounded-md bg-[color:var(--exec-surface-muted)] px-1.5 py-0.5 text-xs font-medium text-[color:var(--exec-text-muted)] ring-1 ring-[color:var(--exec-border)]">
      Normal
    </span>
  );
}

export function ReviewQueueTable({
  rows,
  title = "Human review queue",
  description = "Segments awaiting linguist review and sign-off.",
  onRowSelect,
  selectedId,
  emptyMessage = "No segments in the review queue.",
  className,
}: ReviewQueueTableProps) {
  return (
    <SectionCard title={title} description={description} padded={false} className={className}>
      <div className="overflow-x-auto">
        <table className={execTable}>
          <thead className={execTableThead}>
            <tr>
              <th scope="col" className={cn(execTableTh, "w-12 whitespace-nowrap")}>
                #
              </th>
              <th scope="col" className={cn(execTableTh, "min-w-[14rem]")}>
                Source preview
              </th>
              <th scope="col" className={cn(execTableTh, "whitespace-nowrap")}>
                Status
              </th>
              <th scope="col" className={cn(execTableTh, "whitespace-nowrap")}>
                Priority
              </th>
              <th scope="col" className={cn(execTableTh, "min-w-[6rem]")}>
                Flag
              </th>
            </tr>
          </thead>
          <tbody className={execTableTbody}>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={5} className={cn(execTableTd, "py-10 text-center text-[color:var(--exec-text-muted)]")}>
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              rows.map((row, index) => {
                const ord = row.ordinal ?? index + 1;
                const interactive = Boolean(onRowSelect);
                const selected = selectedId === row.id;
                const demoStub = Boolean(row.sourceIsDemoPlaceholder);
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
                    className={cn(
                      interactive && execTableRowInteractive,
                      selected && execTableRowSelected,
                      demoStub &&
                        "border-l-2 border-l-amber-800/25 bg-[color:var(--exec-surface-muted)]/80 text-[color:var(--exec-text-secondary)]",
                    )}
                  >
                    <td className={cn(execTableTd, "whitespace-nowrap font-mono text-xs text-[color:var(--exec-text-muted)]")}>
                      {ord}
                    </td>
                    <td
                      className={cn(
                        execTableTd,
                        "max-w-md text-[color:var(--exec-text)]",
                        row.sourceIsDemoPlaceholder && "bg-amber-500/[0.06]",
                      )}
                      title={row.sourcePreview}
                    >
                      <div className="flex min-w-0 items-start gap-2">
                        {row.sourceIsDemoPlaceholder ? (
                          <span
                            title={DEMO_PLACEHOLDER_EXPLANATION}
                            className="mt-0.5 shrink-0 rounded border border-amber-800/35 bg-amber-500/10 px-1 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-950 dark:text-amber-100/90"
                          >
                            Demo-only
                          </span>
                        ) : null}
                        <span className="min-w-0 truncate">{row.sourcePreview}</span>
                      </div>
                    </td>
                    <td className={cn(execTableTd, "whitespace-nowrap")}>
                      <RowStatusBadge status={row.status} />
                    </td>
                    <td className={cn(execTableTd, "whitespace-nowrap")}>
                      <PriorityBadge p={row.priority ?? "normal"} />
                    </td>
                    <td
                      className={cn(execTableTd, "max-w-[10rem] truncate text-xs text-[color:var(--exec-text-muted)]")}
                      title={row.flag ?? ""}
                    >
                      {row.flag ?? "—"}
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
