import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import {
  execBorderTopSubtle,
  execInsetMuted,
  execLabel,
  execMetaCell,
  execMetaValue,
  execMonoMuted,
  execPillMd,
} from "@/lib/execUi";
import { ActionButtonRow } from "@/components/ui/ActionButtonRow";
import { SectionCard } from "@/components/ui/SectionCard";
import type { DeliveryBatchStatus } from "./types";

export type DeliveryStatusCardProps = {
  batchId: string;
  status: DeliveryBatchStatus;
  /** e.g. file name, client, channel */
  subtitle?: string;
  detail?: string | null;
  /** Optional metrics: segments, files, bytes */
  meta?: { label: string; value: string }[];
  actions?: ReactNode;
  className?: string;
};

function accentStatus(s: DeliveryBatchStatus): string {
  const map: Record<DeliveryBatchStatus, string> = {
    draft: "border-l-slate-400",
    preparing: "border-l-slate-500/60",
    ready: "border-l-slate-600/55",
    partial: "border-l-amber-900/35",
    delivered: "border-l-emerald-900/40",
    failed: "border-l-rose-800/45",
  };
  return map[s] ?? "border-l-slate-400";
}

function statusLabel(s: DeliveryBatchStatus): string {
  const labels: Record<DeliveryBatchStatus, string> = {
    draft: "Draft",
    preparing: "Preparing",
    ready: "Ready to send",
    partial: "Partially delivered",
    delivered: "Delivered",
    failed: "Failed",
  };
  return labels[s] ?? s;
}

export function DeliveryStatusCard({
  batchId,
  status,
  subtitle,
  detail,
  meta,
  actions,
  className,
}: DeliveryStatusCardProps) {
  return (
    <SectionCard title="Delivery" description={subtitle ?? `Batch ${batchId}`} className={className}>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <span className={cn(execPillMd, accentStatus(status))}>{statusLabel(status)}</span>
          <span className={execMonoMuted}>{batchId}</span>
        </div>

        {detail ? <p className={cn(execInsetMuted, "px-3 py-2 text-sm")}>{detail}</p> : null}

        {meta && meta.length > 0 ? (
          <dl className="grid gap-2 sm:grid-cols-3">
            {meta.map((m) => (
              <div key={m.label} className={execMetaCell}>
                <dt className={execLabel}>{m.label}</dt>
                <dd className={cn("mt-0.5", execMetaValue)}>{m.value}</dd>
              </div>
            ))}
          </dl>
        ) : null}

        {actions ? (
          <div className={cn("pt-4", execBorderTopSubtle)}>
            <ActionButtonRow align="end">{actions}</ActionButtonRow>
          </div>
        ) : null}
      </div>
    </SectionCard>
  );
}
