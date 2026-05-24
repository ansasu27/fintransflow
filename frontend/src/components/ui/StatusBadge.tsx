import { cn } from "@/lib/utils";

/** Workflow / pipeline statuses used across dashboard, pipeline, review, delivery */
export type WorkflowStatusVariant =
  | "generated"
  | "approved"
  | "awaiting_payment"
  | "preprocessing"
  | "ready_for_translation"
  | "in_translation"
  | "review"
  | "high_risk"
  | "ready_for_delivery"
  | "delivered";

/** Muted, enterprise tone: neutral base + restrained left accent per state */
const variantStyles: Record<WorkflowStatusVariant, string> = {
  generated: "border-l-slate-400 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-muted)]",
  approved: "border-l-emerald-700/45 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
  awaiting_payment: "border-l-amber-800/35 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
  preprocessing: "border-l-slate-500/50 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
  ready_for_translation: "border-l-slate-500/45 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
  in_translation: "border-l-slate-600/50 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
  review: "border-l-slate-600/45 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
  high_risk: "border-l-rose-800/45 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
  ready_for_delivery: "border-l-teal-900/35 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
  delivered: "border-l-emerald-900/40 bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-secondary)]",
};

const defaultLabels: Record<WorkflowStatusVariant, string> = {
  generated: "Generated",
  approved: "Approved",
  awaiting_payment: "Awaiting payment",
  preprocessing: "Preprocessing",
  ready_for_translation: "Ready for translation",
  in_translation: "In translation",
  review: "Review",
  high_risk: "High risk",
  ready_for_delivery: "Ready for delivery",
  delivered: "Delivered",
};

export type StatusBadgeProps = {
  variant: WorkflowStatusVariant;
  /** Override visible label (defaults to human-readable title case) */
  label?: string;
  className?: string;
};

export function StatusBadge({ variant, label, className }: StatusBadgeProps) {
  const text = label ?? defaultLabels[variant];
  return (
    <span
      className={cn(
        "inline-flex max-w-full items-center rounded border border-[color:var(--exec-border)] border-l-2 py-0.5 pl-2 pr-2 text-xs font-medium tracking-tight",
        variantStyles[variant],
        className,
      )}
      title={text}
    >
      <span className="truncate">{text}</span>
    </span>
  );
}
