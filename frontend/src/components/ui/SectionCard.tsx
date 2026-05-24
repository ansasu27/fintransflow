import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { execCardHeaderDivider, execCardSurface } from "@/lib/execUi";

export type SectionCardProps = {
  title?: string;
  description?: string;
  /** Optional badge or small control next to the title */
  headerAction?: ReactNode;
  children: ReactNode;
  className?: string;
  /** Padding for main content */
  padded?: boolean;
};

export function SectionCard({
  title,
  description,
  headerAction,
  children,
  className,
  padded = true,
}: SectionCardProps) {
  const hasHeader = title != null || description != null || headerAction != null;

  return (
    <section className={cn(execCardSurface, className)}>
      {hasHeader ? (
        <div
          className={cn(
            "flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between",
            execCardHeaderDivider,
          )}
        >
          <div className="min-w-0">
            {title ? (
              <h2 className="text-sm font-semibold tracking-tight text-[color:var(--exec-text)]">{title}</h2>
            ) : null}
            {description ? (
              <p className="mt-0.5 text-xs leading-snug text-[color:var(--exec-text-muted)]">{description}</p>
            ) : null}
          </div>
          {headerAction ? <div className="shrink-0">{headerAction}</div> : null}
        </div>
      ) : null}
      <div className={cn(padded && "px-4 py-4", "text-sm text-[color:var(--exec-text-secondary)]")}>{children}</div>
    </section>
  );
}
