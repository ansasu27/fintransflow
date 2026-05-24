import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import {
  execTable,
  execTableRowInteractive,
  execTableTd,
  execTableTh,
  execTableThead,
  execTableTbody,
} from "@/lib/execUi";
import { SectionCard } from "@/components/ui/SectionCard";
import type { FileTableRow } from "./types";

export type FileTableProps = {
  rows: FileTableRow[];
  title?: string;
  description?: string;
  /** Extra header control (filters, refresh, etc.). */
  headerAction?: ReactNode;
  /** Called with row id when a row is activated (optional). */
  onRowClick?: (row: FileTableRow) => void;
  emptyMessage?: string;
  className?: string;
};

function BoolCell({ value }: { value: boolean | null }) {
  if (value === null) {
    return <span className="text-[color:var(--exec-text-placeholder)]">—</span>;
  }
    return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ring-[color:var(--exec-border)]",
        value
          ? "bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]"
          : "bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-muted)]",
      )}
    >
      {value ? "Yes" : "No"}
    </span>
  );
}

export function FileTable({
  rows,
  title = "Files",
  description,
  headerAction,
  onRowClick,
  emptyMessage = "No files yet.",
  className,
}: FileTableProps) {
  return (
    <SectionCard title={title} description={description} headerAction={headerAction} padded={false} className={className}>
      <div className="overflow-x-auto">
        <table className={execTable}>
          <thead className={execTableThead}>
            <tr>
              <th scope="col" className={execTableTh}>
                File name
              </th>
              <th scope="col" className={execTableTh}>
                MIME type
              </th>
              <th scope="col" className={execTableTh}>
                Source type
              </th>
              <th scope="col" className={execTableTh}>
                Classification
              </th>
              <th scope="col" className={execTableTh}>
                OCR required
              </th>
              <th scope="col" className={execTableTh}>
                Extractable text
              </th>
            </tr>
          </thead>
          <tbody className={execTableTbody}>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={6} className={cn(execTableTd, "py-10 text-center text-[color:var(--exec-text-muted)]")}>
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              rows.map((row) => {
                const interactive = Boolean(onRowClick);
                return (
                  <tr
                    key={row.id}
                    onClick={interactive ? () => onRowClick?.(row) : undefined}
                    className={cn(interactive && execTableRowInteractive)}
                  >
                    <td
                      className={cn(execTableTd, "max-w-[14rem] truncate font-medium text-[color:var(--exec-text)]")}
                      title={row.fileName}
                    >
                      {row.fileName}
                    </td>
                    <td className={cn(execTableTd, "whitespace-nowrap text-[color:var(--exec-text-muted)]")}>
                      {row.mimeType}
                    </td>
                    <td className={cn(execTableTd, "whitespace-nowrap text-[color:var(--exec-text-muted)]")}>
                      {row.sourceType}
                    </td>
                    <td className={cn(execTableTd, "whitespace-nowrap text-[color:var(--exec-text-muted)]")}>
                      {row.classificationKind}
                    </td>
                    <td className={cn(execTableTd, "whitespace-nowrap")}>
                      <BoolCell value={row.ocrRequired} />
                    </td>
                    <td className={cn(execTableTd, "whitespace-nowrap")}>
                      <BoolCell value={row.extractableText} />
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
