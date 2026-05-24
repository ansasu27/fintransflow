import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type ErrorStateProps = {
  title?: string;
  message: string;
  /** e.g. retry button */
  action?: ReactNode;
  className?: string;
};

export function ErrorState({
  title = "Something went wrong",
  message,
  action,
  className,
}: ErrorStateProps) {
  return (
    <div
      className={cn(
        "rounded-lg border border-rose-200/90 bg-rose-50/40 px-4 py-4 text-left shadow-[var(--exec-shadow-xs)] ring-1 ring-rose-950/[0.04]",
        className,
      )}
      role="alert"
    >
      <div className="flex gap-3">
        <span
          className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-rose-100/90 text-xs font-semibold text-rose-800"
          aria-hidden
        >
          !
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold text-rose-950">{title}</h3>
          <p className="mt-1 text-sm text-rose-900/85">{message}</p>
          {action ? <div className="mt-3">{action}</div> : null}
        </div>
      </div>
    </div>
  );
}
