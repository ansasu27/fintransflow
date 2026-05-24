import { cn } from "@/lib/utils";
import { execTable, execTableTd, execTableTh, execTableThead, execTableTbody } from "@/lib/execUi";
import { DEMO_PLACEHOLDER_BADGE_LABEL, DEMO_PLACEHOLDER_EXPLANATION } from "@/lib/demoPlaceholderText";
import { SectionCard } from "@/components/ui/SectionCard";
import type { DeliveryPreviewRow } from "./types";

export type DeliveryPreviewTableProps = {
  rows: DeliveryPreviewRow[];
  title?: string;
  description?: string;
  /** Sort rows by `order` ascending before display if true (default). */
  sortByOrder?: boolean;
  /**
   * When true, rows whose final text still carries demo stub markers are shown after real segments
   * (document `order` is preserved within each group).
   */
  placeDemoStubsLast?: boolean;
  emptyMessage?: string;
  className?: string;
};

export function DeliveryPreviewTable({
  rows,
  title = "Delivery preview",
  description = "Final segment order as packaged for export or client delivery.",
  sortByOrder = true,
  placeDemoStubsLast = false,
  emptyMessage = "No final segments yet.",
  className,
}: DeliveryPreviewTableProps) {
  const displayRows = (() => {
    const base = sortByOrder ? [...rows].sort((a, b) => a.order - b.order) : [...rows];
    if (!placeDemoStubsLast) return base;
    const demo = (r: DeliveryPreviewRow) => Boolean(r.finalReflectsDemoPlaceholder);
    return base.sort((a, b) => {
      const da = demo(a) ? 1 : 0;
      const db = demo(b) ? 1 : 0;
      if (da !== db) return da - db;
      return a.order - b.order;
    });
  })();

  return (
    <SectionCard title={title} description={description} padded={false} className={className}>
      <div className="overflow-x-auto">
        <table className={execTable}>
          <thead className={execTableThead}>
            <tr>
              <th scope="col" className={cn(execTableTh, "w-14 whitespace-nowrap")}>
                Order
              </th>
              <th scope="col" className={cn(execTableTh, "w-36 whitespace-nowrap")}>
                Segment
              </th>
              <th scope="col" className={cn(execTableTh, "min-w-[12rem]")}>
                Source excerpt
              </th>
              <th scope="col" className={cn(execTableTh, "min-w-[18rem]")}>
                Final output
              </th>
            </tr>
          </thead>
          <tbody className={execTableTbody}>
            {displayRows.length === 0 ? (
              <tr>
                <td colSpan={4} className={cn(execTableTd, "py-10 text-center text-[color:var(--exec-text-muted)]")}>
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              displayRows.map((row) => {
                const demoStub = Boolean(row.finalReflectsDemoPlaceholder);
                return (
                  <tr
                    key={row.id}
                    className={cn(
                      "align-top",
                      demoStub &&
                        "border-l-2 border-l-amber-800/25 bg-[color:var(--exec-surface-muted)]/70 text-[color:var(--exec-text-secondary)]",
                    )}
                  >
                    <td
                      className={cn(
                        execTableTd,
                        "whitespace-nowrap py-3 font-mono text-xs tabular-nums text-[color:var(--exec-text-muted)]",
                      )}
                    >
                      {row.order}
                    </td>
                    <td
                      className={cn(
                        execTableTd,
                        "whitespace-nowrap py-3 font-mono text-xs text-[color:var(--exec-text-secondary)]",
                      )}
                    >
                      {row.segmentId ?? "—"}
                      {demoStub ? (
                        <span
                          className="ml-2 inline-block rounded border border-amber-800/35 bg-amber-500/10 px-1 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-950 dark:text-amber-100/90"
                          title={DEMO_PLACEHOLDER_EXPLANATION}
                        >
                          Demo-only
                        </span>
                      ) : null}
                    </td>
                    <td className={cn(execTableTd, "max-w-xs py-3 text-sm text-[color:var(--exec-text-muted)]")}>
                      <p className="line-clamp-3 whitespace-pre-wrap break-words" title={row.sourceExcerpt}>
                        {row.sourceExcerpt ?? "—"}
                      </p>
                    </td>
                    <td
                      className={cn(
                        execTableTd,
                        "py-3 text-sm leading-relaxed text-[color:var(--exec-text)]",
                        row.finalReflectsDemoPlaceholder && "bg-amber-500/[0.06]",
                      )}
                    >
                      {row.finalReflectsDemoPlaceholder ? (
                        <p
                          className="mb-2 text-xs font-medium text-amber-950 dark:text-amber-100/90"
                          title={DEMO_PLACEHOLDER_EXPLANATION}
                        >
                          {DEMO_PLACEHOLDER_BADGE_LABEL} output — prototype stub markers remain; not representative final
                          copy.
                        </p>
                      ) : null}
                      <p className="whitespace-pre-wrap break-words">{row.finalText}</p>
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
