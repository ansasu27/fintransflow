import { cn } from "@/lib/utils";

export type LoadingStateProps = {
  message?: string;
  className?: string;
};

export function LoadingState({ message = "Loading…", className }: LoadingStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-lg border border-[color:var(--exec-border)] bg-[color:var(--exec-surface)] px-6 py-12 text-center shadow-[var(--exec-shadow-sm)]",
        className,
      )}
      role="status"
      aria-live="polite"
    >
      <span
        className="inline-block h-8 w-8 animate-spin rounded-full border-2 border-[color:var(--exec-border-strong)] border-t-[color:var(--exec-text-muted)]"
        aria-hidden
      />
      <p className="text-sm text-[color:var(--exec-text-muted)]">{message}</p>
    </div>
  );
}
