"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiError,
  getProject,
  getProjectDeliveryStatus,
  getProjectOperationsSummary,
  getProjectWorkflow,
  tryGetTranslationJob,
  type ProjectDeliveryStatusReadDto,
  type ProjectOperationsSummaryReadDto,
  type ProjectReadDto,
  type ProjectWorkflowReadDto,
  type ProjectWorkflowStepReadDto,
  type TranslationJobReadDto,
} from "@/lib/api";
import { ConsoleMain } from "@/components/layout/ConsoleMain";
import {
  execButtonSecondary,
  execMetaLabel,
  execMetaMono,
  execMetaValue,
  execHint,
} from "@/lib/execUi";
import { cn } from "@/lib/utils";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { WorkflowStatusVariant } from "@/components/ui/StatusBadge";
import { SummaryCard } from "@/components/ui/SummaryCard";
import { WorkflowTimeline, type WorkflowTimelineStep } from "@/components/ui/WorkflowTimeline";

function errMsg(e: unknown): string {
  return e instanceof Error ? e.message : "Request failed";
}

function formatMaybeDate(s?: string | null): string | null {
  if (!s) return null;
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleString();
}

function projectVariant(status: string | null | undefined): WorkflowStatusVariant {
  switch (status) {
    case "delivered":
      return "delivered";
    case "ready_for_delivery":
      return "ready_for_delivery";
    case "review":
      return "review";
    case "in_translation":
      return "in_translation";
    case "ready_for_translation":
    case "queued":
      return "ready_for_translation";
    case "preprocessing":
      return "preprocessing";
    case "approved":
      return "approved";
    default:
      return "generated";
  }
}

function deliveryVariant(ds: ProjectDeliveryStatusReadDto): WorkflowStatusVariant {
  if (ds.delivered) return "delivered";
  if (ds.ready_for_delivery) return "ready_for_delivery";
  const tj = ds.translation_job_status;
  if (tj === "failed") return "high_risk";
  if (tj === "in_progress") return "in_translation";
  if (tj === "queued") return "ready_for_translation";
  if (tj === "completed") return "ready_for_delivery";
  return projectVariant(ds.project_status);
}

function normalizeStepState(
  step: ProjectWorkflowStepReadDto,
  workflow?: ProjectWorkflowReadDto | null,
): WorkflowTimelineStep["state"] {
  if (step.state) return step.state;
  if (workflow?.current_step_id && workflow.current_step_id === step.id) return "current";
  const s = (step.status ?? "").toLowerCase();
  if (["completed", "complete", "done", "success"].includes(s)) return "complete";
  if (["current", "active", "in_progress", "running"].includes(s)) return "current";
  return "pending";
}

function toTimeline(workflow: ProjectWorkflowReadDto | null): WorkflowTimelineStep[] {
  const steps = workflow?.steps ?? [];
  if (steps.length === 0) {
    return [
      { id: "intake", label: "Intake", state: "current" },
      { id: "files", label: "Files", state: "pending" },
      { id: "preprocessing", label: "Preprocessing", state: "pending" },
      { id: "translation", label: "Translation", state: "pending" },
      { id: "review", label: "Review", state: "pending" },
      { id: "delivery", label: "Delivery", state: "pending" },
    ];
  }
  return steps.map((s) => ({
    id: s.id,
    label: s.label,
    state: normalizeStepState(s, workflow),
    detail: s.detail ?? undefined,
  }));
}

function isPlainObject(v: unknown): v is Record<string, unknown> {
  return v != null && typeof v === "object" && !Array.isArray(v);
}

function pickNumericStats(obj: Record<string, unknown>, max = 4): { label: string; value: number | string }[] {
  const stats: { label: string; value: number | string }[] = [];
  for (const [k, v] of Object.entries(obj)) {
    if (k === "project_id" || k === "cards") continue;
    if (typeof v === "number") stats.push({ label: k.replaceAll("_", " "), value: v });
    if (typeof v === "string" && /^\d+$/.test(v)) stats.push({ label: k.replaceAll("_", " "), value: v });
    if (stats.length >= max) break;
  }
  return stats;
}

function opsCards(ops: ProjectOperationsSummaryReadDto | null): { id: string; title: string; stats: { label: string; value: number | string }[] }[] {
  if (!ops) return [];
  if (Array.isArray(ops.cards) && ops.cards.length > 0) return ops.cards;

  const cards: { id: string; title: string; stats: { label: string; value: number | string }[] }[] = [];
  // If backend nests groups (common pattern), create one card per object group.
  for (const [k, v] of Object.entries(ops)) {
    if (k === "project_id" || k === "cards") continue;
    if (isPlainObject(v)) {
      const stats = pickNumericStats(v);
      if (stats.length > 0) cards.push({ id: k, title: k.replaceAll("_", " "), stats });
    }
  }
  // Fallback: a single card from top-level numeric fields.
  if (cards.length === 0) {
    const stats = pickNumericStats(ops);
    if (stats.length > 0) cards.push({ id: "ops", title: "Operations", stats });
  }
  return cards.slice(0, 3);
}

type ProjectDashboardClientProps = { projectId: string };

export function ProjectDashboardClient({ projectId }: ProjectDashboardClientProps) {
  const [phase, setPhase] = useState<"idle" | "loading" | "ready" | "error" | "empty">("idle");
  const [error, setError] = useState<string | null>(null);

  const [project, setProject] = useState<ProjectReadDto | null>(null);
  const [workflow, setWorkflow] = useState<ProjectWorkflowReadDto | null>(null);
  const [ops, setOps] = useState<ProjectOperationsSummaryReadDto | null>(null);
  const [delivery, setDelivery] = useState<ProjectDeliveryStatusReadDto | null>(null);
  const [translationJob, setTranslationJob] = useState<TranslationJobReadDto | null>(null);

  const refresh = useCallback(async () => {
    setPhase("loading");
    setError(null);
    try {
      const [p, wf, os, ds, tj] = await Promise.all([
        getProject(projectId),
        getProjectWorkflow(projectId),
        getProjectOperationsSummary(projectId),
        getProjectDeliveryStatus(projectId),
        tryGetTranslationJob(projectId),
      ]);
      setProject(p);
      setWorkflow(wf);
      setOps(os);
      setDelivery(ds);
      setTranslationJob(tj);
      setPhase("ready");
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) {
        setPhase("empty");
        return;
      }
      setPhase("error");
      setError(errMsg(e));
    }
  }, [projectId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const headerTitle = project?.title ?? project?.name ?? `Project ${projectId}`;
  const headerDescription = useMemo(() => {
    const parts: string[] = [];
    const src = project?.source_locale ?? null;
    const tgt = project?.target_locale ?? null;
    if (src || tgt) parts.push([src ?? "?", tgt ?? "?"].join(" → "));
    const created = formatMaybeDate(project?.created_at ?? null);
    if (created) parts.push(`Created ${created}`);
    return parts.length > 0 ? parts.join(" · ") : undefined;
  }, [project?.created_at, project?.source_locale, project?.target_locale]);

  const timelineSteps = useMemo(() => toTimeline(workflow), [workflow]);
  const opsCardData = useMemo(() => opsCards(ops), [ops]);

  const statusChip = useMemo(() => {
    const s = project?.status ?? workflow?.status ?? delivery?.project_status ?? null;
    if (!s) return null;
    return <StatusBadge variant={projectVariant(s)} label={s.replaceAll("_", " ")} />;
  }, [project?.status, workflow?.status, delivery?.project_status]);

  if (phase === "loading" || phase === "idle") {
    return (
      <ConsoleMain>
        <PageHeader title="Project dashboard" description="Loading project…" />
        <div className="mt-6">
          <LoadingState message="Loading project dashboard…" />
        </div>
      </ConsoleMain>
    );
  }

  if (phase === "empty") {
    return (
      <ConsoleMain>
        <PageHeader title="Project dashboard" description={`Project ${projectId}`} />
        <div className="mt-6">
          <EmptyState
            title="Project not found"
            description="This project ID doesn’t exist (or the API is not seeded yet)."
            action={
              <Link className={execButtonSecondary} href="/operations">
                Back to operations
              </Link>
            }
          />
        </div>
      </ConsoleMain>
    );
  }

  if (phase === "error") {
    return (
      <ConsoleMain>
        <PageHeader title="Project dashboard" description={`Project ${projectId}`} />
        <div className="mt-6">
          <ErrorState
            message={error ?? "Failed to load project dashboard"}
            action={
              <button className={execButtonSecondary} onClick={() => void refresh()}>
                Retry
              </button>
            }
          />
        </div>
      </ConsoleMain>
    );
  }

  const deliveryChip =
    delivery ? <StatusBadge variant={deliveryVariant(delivery)} label={deliveryVariant(delivery).replaceAll("_", " ")} /> : null;

  return (
    <ConsoleMain>
      <PageHeader
        title={headerTitle}
        description={headerDescription}
        actions={
          <>
            {statusChip}
            <Link className={execButtonSecondary} href={`/projects/${encodeURIComponent(projectId)}/files`}>
              Files
            </Link>
            <Link className={execButtonSecondary} href={`/projects/${encodeURIComponent(projectId)}/pipeline`}>
              Pipeline
            </Link>
            <Link className={execButtonSecondary} href={`/projects/${encodeURIComponent(projectId)}/review`}>
              Review
            </Link>
          </>
        }
      />

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <SectionCard
            title="Workflow"
            description="High-level progress across operations and translation."
            headerAction={workflow?.status ? <StatusBadge variant={projectVariant(workflow.status)} label={workflow.status.replaceAll("_", " ")} /> : undefined}
          >
            <WorkflowTimeline steps={timelineSteps} />
          </SectionCard>
        </div>

        <div className="lg:col-span-5 space-y-6">
          <SectionCard
            title="Delivery status"
            description="What’s ready to ship right now."
            headerAction={deliveryChip ?? undefined}
          >
            {delivery ? (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={execMetaLabel}>Ready</span>
                  <span className={execMetaValue}>
                    {delivery.ready_for_delivery ? "Yes" : "Not yet"}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className={execMetaLabel}>Delivered</span>
                  <span className={execMetaValue}>{delivery.delivered ? "Yes" : "No"}</span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className={execMetaLabel}>Translation job</span>
                  <span className={execMetaValue}>
                    {delivery.translation_job_status ?? "—"}
                  </span>
                </div>
              </div>
            ) : (
              <EmptyState title="No delivery status yet" description="Seed the backend and refresh to see delivery readiness." />
            )}
          </SectionCard>

          <SectionCard
            title="Translation job"
            description="Job presence and latest status (if created)."
            headerAction={
              translationJob ? (
                <StatusBadge variant={projectVariant(translationJob.status)} label={translationJob.status.replaceAll("_", " ")} />
              ) : undefined
            }
          >
            {translationJob ? (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className={execMetaLabel}>Job id</div>
                    <div className={cn("mt-0.5", execMetaMono)}>{translationJob.id}</div>
                  </div>
                  <div className="text-right">
                    <div className={execMetaLabel}>Updated</div>
                    <div className={cn("mt-0.5", execHint)}>
                      {formatMaybeDate(translationJob.updated_at) ?? "—"}
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <EmptyState
                title="No translation job yet"
                description="Once files are preprocessed and queued, this will appear."
                action={
                  <Link className={execButtonSecondary} href={`/projects/${encodeURIComponent(projectId)}/files`}>
                    Go to Files
                  </Link>
                }
              />
            )}
          </SectionCard>
        </div>
      </div>

      <div className="mt-6">
        <SectionCard title="Operations summary" description="Quick scan of key counts and readiness signals." padded={false}>
          {opsCardData.length > 0 ? (
            <div className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-3">
              {opsCardData.map((c) => (
                <SummaryCard
                  key={c.id}
                  title={c.title.replaceAll("_", " ").replace(/^\w/, (m) => m.toUpperCase())}
                  description="Snapshot"
                >
                  <dl className="grid gap-3">
                    {c.stats.slice(0, 4).map((s) => (
                      <div key={s.label} className="flex items-baseline justify-between gap-3">
                        <dt className={execMetaLabel}>
                          {s.label}
                        </dt>
                        <dd className="text-lg font-semibold tabular-nums text-[color:var(--exec-text)]">{s.value}</dd>
                      </div>
                    ))}
                  </dl>
                </SummaryCard>
              ))}
            </div>
          ) : (
            <div className="p-4">
              <EmptyState
                title="No operations summary yet"
                description="Once the backend aggregates counts, they’ll show up here."
              />
            </div>
          )}
        </SectionCard>
      </div>
    </ConsoleMain>
  );
}

