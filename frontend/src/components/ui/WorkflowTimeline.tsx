import { cn } from "@/lib/utils";

export type WorkflowStepState = "complete" | "current" | "pending";

export type WorkflowTimelineStep = {
  id: string;
  label: string;
  state: WorkflowStepState;
  /** Optional detail shown under the label */
  detail?: string;
};

export type WorkflowTimelineProps = {
  steps: WorkflowTimelineStep[];
  className?: string;
};

function StepDot({ state }: { state: WorkflowStepState }) {
  return (
    <span
      className={cn(
        "relative z-[1] flex h-3 w-3 shrink-0 rounded-full ring-4 ring-[color:var(--exec-surface)]",
        state === "complete" && "bg-[color:var(--exec-timeline-dot-complete)]",
        state === "current" && "bg-[color:var(--exec-timeline-dot-current)] ring-[color:var(--exec-border-subtle)]",
        state === "pending" && "border border-[color:var(--exec-border-strong)] bg-[color:var(--exec-surface)]",
      )}
      aria-hidden
    />
  );
}

export function WorkflowTimeline({ steps, className }: WorkflowTimelineProps) {
  return (
    <ol className={cn("relative space-y-0", className)} role="list">
      {steps.map((step, index) => {
        const isLast = index === steps.length - 1;
        const lineToNext =
          !isLast &&
          (step.state === "complete"
            ? "bg-[color:var(--exec-timeline-line)]"
            : step.state === "current"
              ? "bg-[color:var(--exec-border-strong)]"
              : "bg-[color:var(--exec-border-strong)]");

        return (
          <li key={step.id} className="relative flex gap-3 pb-8 last:pb-0">
            {!isLast ? (
              <span
                className={cn(
                  "absolute left-[5px] top-3 z-0 h-[calc(100%-0.75rem)] w-px",
                  lineToNext ?? "bg-[color:var(--exec-border-strong)]",
                )}
                aria-hidden
              />
            ) : null}
            <div className="flex shrink-0 flex-col items-center pt-0.5">
              <StepDot state={step.state} />
            </div>
            <div className="min-w-0 pt-0">
              <p
                className={cn(
                  "text-sm font-medium",
                  step.state === "pending" ? "text-[color:var(--exec-text-muted)]" : "text-[color:var(--exec-text)]",
                )}
              >
                {step.label}
              </p>
              {step.detail ? <p className="mt-0.5 text-xs text-[color:var(--exec-text-muted)]">{step.detail}</p> : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
