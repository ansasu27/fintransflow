import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type EmptyStateProps = {
  title: string;
  description?: string;
  icon?: ReactNode;
  action?: ReactNode;
  className?: string;
};

export function EmptyState({ title, description, icon, action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-lg border border-dashed border-[color:var(--exec-border-strong)] bg-[color:var(--exec-surface-muted)]/60 px-6 py-12 text-center",
        className,
      )}
    >
      {icon ? (
        <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-md bg-[color:var(--exec-surface)] text-[color:var(--exec-text-placeholder)] shadow-[var(--exec-shadow-xs)] ring-1 ring-[color:var(--exec-border)]">
          {icon}
        </div>
      ) : null}
      <h3 className="text-sm font-semibold text-[color:var(--exec-text)]">{title}</h3>
      {description ? (
        <p className="mt-1 max-w-sm text-sm text-[color:var(--exec-text-muted)]">{description}</p>
      ) : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
