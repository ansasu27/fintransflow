import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { execCardHeaderDivider, execCardSurface } from "@/lib/execUi";

export type SummaryCardProps = {
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
};

export function SummaryCard({ title, description, children, footer, className }: SummaryCardProps) {
  return (
    <section className={cn(execCardSurface, className)}>
      <div className={cn("px-4 py-3", execCardHeaderDivider)}>
        <h2 className="text-sm font-semibold tracking-tight text-[color:var(--exec-text)]">{title}</h2>
        {description ? (
          <p className="mt-0.5 text-xs leading-snug text-[color:var(--exec-text-muted)]">{description}</p>
        ) : null}
      </div>
      <div className="px-4 py-4 text-sm text-[color:var(--exec-text-secondary)]">{children}</div>
      {footer ? (
        <div
          className={cn(
            "border-t border-[color:var(--exec-border-subtle)] px-4 py-3 text-sm text-[color:var(--exec-text-muted)]",
          )}
        >
          {footer}
        </div>
      ) : null}
    </section>
  );
}
