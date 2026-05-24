import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { execCardHeaderDivider, execCardSurface } from "@/lib/execUi";
import type { PipelineSummaryStat } from "./types";

export type PipelineSummaryCardProps = {
  title?: string;
  description?: string;
  stats: PipelineSummaryStat[];
  /** Optional footer (e.g. last updated) */
  footer?: ReactNode;
  className?: string;
};

export function PipelineSummaryCard({
  title = "Pipeline summary",
  description,
  stats,
  footer,
  className,
}: PipelineSummaryCardProps) {
  return (
    <section className={cn(execCardSurface, className)}>
      <div className={cn("px-4 py-3", execCardHeaderDivider)}>
        <h2 className="text-sm font-semibold tracking-tight text-[color:var(--exec-text)]">{title}</h2>
        {description ? (
          <p className="mt-0.5 text-xs leading-snug text-[color:var(--exec-text-muted)]">{description}</p>
        ) : null}
      </div>
      <dl className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((s) => (
          <div
            key={s.label}
            className="rounded-md border border-[color:var(--exec-border-subtle)] bg-[color:var(--exec-surface-muted)] px-3 py-3"
          >
            <dt className="text-xs font-medium uppercase tracking-wide text-[color:var(--exec-text-muted)]">
              {s.label}
            </dt>
            <dd className="mt-1 text-lg font-semibold tabular-nums text-[color:var(--exec-text)]">{s.value}</dd>
            {s.hint ? (
              <dd className="mt-1 text-xs leading-snug text-[color:var(--exec-text-muted)]">{s.hint}</dd>
            ) : null}
          </div>
        ))}
      </dl>
      {footer ? (
        <div className="border-t border-[color:var(--exec-border-subtle)] px-4 py-3 text-xs text-[color:var(--exec-text-muted)]">
          {footer}
        </div>
      ) : null}
    </section>
  );
}
