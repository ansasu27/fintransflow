"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  getGlossarySummary,
  getParseSummary,
  getQASummary,
  getRevisionSummary,
  getRoutingSummary,
  getTMSummary,
  getTranslationJob,
  getTranslationSummary,
  postGlossaryMatch,
  postGenerateTranslation,
  postParse,
  postQA,
  postRevision,
  postRouting,
  postTMSearch,
  type GlossarySummaryReadDto,
  type IntelParseSummaryReadDto,
  type QASummaryReadDto,
  type RevisionSummaryReadDto,
  type RoutingSummaryReadDto,
  type TMSummaryReadDto,
  type TranslationJobReadDto,
  type TranslationSummaryReadDto,
} from "@/lib/api";
import { ConsoleMain } from "@/components/layout/ConsoleMain";
import { execButtonPrimary, execButtonPrimaryCta, execButtonSecondary, execControlComfortable } from "@/lib/execUi";
import { cn } from "@/lib/utils";
import { PipelineSegmentsPanel } from "./PipelineSegmentsPanel";
import { PipelineSummaryCard, PipelineTabs, type PipelineSummaryStat } from "@/components/pipeline";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { WorkflowStatusVariant } from "@/components/ui/StatusBadge";

type PipelineStage = "parse" | "tm" | "glossary" | "generate" | "qa" | "revision" | "routing";
type TabId = PipelineStage | "segments";

const TAB_LABELS: Record<TabId, string> = {
  parse: "Parse",
  tm: "TM",
  glossary: "Glossary",
  generate: "Generate",
  qa: "QA",
  revision: "Revision",
  routing: "Routing",
  segments: "Segments",
};

type SummaryBundle = {
  parse?: IntelParseSummaryReadDto | null;
  tm?: TMSummaryReadDto | null;
  glossary?: GlossarySummaryReadDto | null;
  generation?: TranslationSummaryReadDto | null;
  qa?: QASummaryReadDto | null;
  revision?: RevisionSummaryReadDto | null;
  routing?: RoutingSummaryReadDto | null;
};

type StageErrors = Partial<Record<PipelineStage, string>>;

function bundleKey(stage: PipelineStage): keyof SummaryBundle {
  return stage === "generate" ? "generation" : stage;
}

function errMsg(e: unknown): string {
  return e instanceof Error ? e.message : "Request failed";
}

function jobStatusVariant(status: string): WorkflowStatusVariant {
  switch (status) {
    case "queued":
      return "ready_for_translation";
    case "in_progress":
      return "in_translation";
    case "completed":
      return "delivered";
    case "failed":
      return "high_risk";
    default:
      return "generated";
  }
}

function parseStats(s: IntelParseSummaryReadDto): PipelineSummaryStat[] {
  return [
    { label: "Documents", value: s.documents.length },
    { label: "Sections", value: s.section_count },
    { label: "Segments", value: s.segment_count },
  ];
}

function tmStats(s: TMSummaryReadDto): PipelineSummaryStat[] {
  return [
    { label: "Segments", value: s.segment_count },
    { label: "With matches", value: s.segments_with_matches },
    { label: "Exact", value: s.exact_match_count },
    { label: "Fuzzy", value: s.fuzzy_match_count },
    { label: "Semantic", value: s.semantic_match_count, hint: "Reserved for future use" },
  ];
}

function glossaryStats(s: GlossarySummaryReadDto): PipelineSummaryStat[] {
  return [
    { label: "Segments", value: s.segment_count },
    { label: "With matches", value: s.segments_with_matches },
    { label: "Total matches", value: s.total_matches },
    { label: "Company terms", value: s.company_specific_match_count },
    { label: "Section terms", value: s.section_specific_match_count },
  ];
}

function generationStats(s: TranslationSummaryReadDto): PipelineSummaryStat[] {
  return [
    { label: "Segments", value: s.segment_count },
    { label: "Generated", value: s.generated_count },
    { label: "Missing", value: s.missing_count },
    { label: "TM exact", value: s.tm_exact_used_count },
    { label: "TM fuzzy", value: s.tm_fuzzy_used_count },
    { label: "Model", value: s.model_generated_count },
  ];
}

function qaStats(s: QASummaryReadDto): PipelineSummaryStat[] {
  return [
    { label: "Segments", value: s.segment_count },
    { label: "Checked", value: s.checked_count },
    { label: "Pass", value: s.pass_count },
    { label: "Review", value: s.review_count },
    { label: "High risk", value: s.high_risk_count },
    { label: "Glossary issues", value: s.glossary_violation_count },
  ];
}

function revisionStats(s: RevisionSummaryReadDto): PipelineSummaryStat[] {
  return [
    { label: "Segments", value: s.segment_count },
    { label: "Revised", value: s.revised_count },
    { label: "Unchanged", value: s.unchanged_count },
    { label: "Glossary fixes", value: s.glossary_fixed_count },
    { label: "High risk untouched", value: s.high_risk_left_untouched_count },
  ];
}

function routingStats(s: RoutingSummaryReadDto): PipelineSummaryStat[] {
  return [
    { label: "Segments", value: s.segment_count },
    { label: "Pass", value: s.pass_count },
    { label: "Review", value: s.review_count },
    { label: "High risk", value: s.high_risk_count },
    { label: "Human review", value: s.human_review_required_count },
  ];
}

function isParseEmpty(s: IntelParseSummaryReadDto): boolean {
  return s.documents.length === 0 && s.segment_count === 0;
}

function isSegmentEmpty(segmentCount: number): boolean {
  return segmentCount === 0;
}

/** Parse has been run when the parse summary exists with at least one document (backend returns 404 until then). */
function isParseDone(bundle: SummaryBundle, errs: StageErrors): boolean {
  return !errs.parse && bundle.parse != null && bundle.parse.documents.length > 0;
}

function isTmDone(bundle: SummaryBundle, errs: StageErrors): boolean {
  return !errs.tm && bundle.tm != null;
}

function isGlossaryDone(bundle: SummaryBundle, errs: StageErrors): boolean {
  return !errs.glossary && bundle.glossary != null;
}

function isGenerateDone(bundle: SummaryBundle, errs: StageErrors): boolean {
  return !errs.generate && bundle.generation != null;
}

function isQaDone(bundle: SummaryBundle, errs: StageErrors): boolean {
  return !errs.qa && bundle.qa != null;
}

function isRevisionDone(bundle: SummaryBundle, errs: StageErrors): boolean {
  return !errs.revision && bundle.revision != null;
}

function isRoutingDone(bundle: SummaryBundle, errs: StageErrors): boolean {
  return !errs.routing && bundle.routing != null;
}

type PipelineProjectClientProps = {
  projectId: string;
};

export function PipelineProjectClient({ projectId }: PipelineProjectClientProps) {
  const [job, setJob] = useState<TranslationJobReadDto | null>(null);
  const [jobError, setJobError] = useState<string | null>(null);
  const [jobLoading, setJobLoading] = useState(true);

  const [tab, setTab] = useState<TabId>("parse");
  const [summaries, setSummaries] = useState<SummaryBundle>({});
  const [errors, setErrors] = useState<StageErrors>({});
  const [summariesLoading, setSummariesLoading] = useState(false);
  const [running, setRunning] = useState<PipelineStage | null>(null);
  const [bulkPipeline, setBulkPipeline] = useState<{ label: string } | null>(null);
  const [bulkError, setBulkError] = useState<string | null>(null);

  const translationJobId = job?.id ?? null;
  const bulkRunning = bulkPipeline != null;
  const bulkInFlightRef = useRef(false);

  const loadAllSummaries = useCallback(async (tjid: string, options?: { manageLoading?: boolean }) => {
    const manageLoading = options?.manageLoading !== false;
    if (manageLoading) setSummariesLoading(true);
    if (manageLoading) setErrors({});
    const next: SummaryBundle = {};
    const nextErr: StageErrors = {};

    const settled = await Promise.allSettled([
      getParseSummary(tjid),
      getTMSummary(tjid),
      getGlossarySummary(tjid),
      getTranslationSummary(tjid),
      getQASummary(tjid),
      getRevisionSummary(tjid),
      getRoutingSummary(tjid),
    ]);

    const keys: PipelineStage[] = ["parse", "tm", "glossary", "generate", "qa", "revision", "routing"];
    settled.forEach((result, i) => {
      const stage = keys[i];
      if (result.status !== "fulfilled") {
        nextErr[stage] = errMsg(result.reason);
        return;
      }
      const v = result.value;
      switch (stage) {
        case "parse":
          next.parse = v as IntelParseSummaryReadDto;
          break;
        case "tm":
          next.tm = v as TMSummaryReadDto;
          break;
        case "glossary":
          next.glossary = v as GlossarySummaryReadDto;
          break;
        case "generate":
          next.generation = v as TranslationSummaryReadDto;
          break;
        case "qa":
          next.qa = v as QASummaryReadDto;
          break;
        case "revision":
          next.revision = v as RevisionSummaryReadDto;
          break;
        case "routing":
          next.routing = v as RoutingSummaryReadDto;
          break;
      }
    });

    setSummaries(next);
    setErrors(nextErr);
    if (manageLoading) setSummariesLoading(false);
    return { bundle: next, errs: nextErr };
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function loadJob() {
      setJobLoading(true);
      setJobError(null);
      try {
        const j = await getTranslationJob(projectId);
        if (!cancelled) {
          setJob(j);
        }
      } catch (e) {
        if (!cancelled) setJobError(errMsg(e));
      } finally {
        if (!cancelled) setJobLoading(false);
      }
    }
    loadJob();
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  useEffect(() => {
    if (!translationJobId) return;
    void loadAllSummaries(translationJobId, { manageLoading: true });
  }, [translationJobId, loadAllSummaries]);

  const refreshStage = useCallback(
    async (stage: PipelineStage) => {
      if (!translationJobId) return;
      try {
        let data: unknown;
        switch (stage) {
          case "parse":
            data = await getParseSummary(translationJobId);
            setSummaries((s) => ({ ...s, parse: data as IntelParseSummaryReadDto }));
            break;
          case "tm":
            data = await getTMSummary(translationJobId);
            setSummaries((s) => ({ ...s, tm: data as TMSummaryReadDto }));
            break;
          case "glossary":
            data = await getGlossarySummary(translationJobId);
            setSummaries((s) => ({ ...s, glossary: data as GlossarySummaryReadDto }));
            break;
          case "generate":
            data = await getTranslationSummary(translationJobId);
            setSummaries((s) => ({ ...s, generation: data as TranslationSummaryReadDto }));
            break;
          case "qa":
            data = await getQASummary(translationJobId);
            setSummaries((s) => ({ ...s, qa: data as QASummaryReadDto }));
            break;
          case "revision":
            data = await getRevisionSummary(translationJobId);
            setSummaries((s) => ({ ...s, revision: data as RevisionSummaryReadDto }));
            break;
          case "routing":
            data = await getRoutingSummary(translationJobId);
            setSummaries((s) => ({ ...s, routing: data as RoutingSummaryReadDto }));
            break;
        }
        setErrors((e) => ({ ...e, [stage]: undefined }));
      } catch (e) {
        setErrors((prev) => ({ ...prev, [stage]: errMsg(e) }));
      }
    },
    [translationJobId],
  );

  const runStage = useCallback(
    async (stage: PipelineStage) => {
      if (!translationJobId || bulkInFlightRef.current) return;
      setRunning(stage);
      try {
        switch (stage) {
          case "parse":
            await postParse(translationJobId);
            break;
          case "tm":
            await postTMSearch(translationJobId);
            break;
          case "glossary":
            await postGlossaryMatch(translationJobId);
            break;
          case "generate":
            await postGenerateTranslation(translationJobId);
            break;
          case "qa":
            await postQA(translationJobId);
            break;
          case "revision":
            await postRevision(translationJobId);
            break;
          case "routing":
            await postRouting(translationJobId);
            break;
        }
        await refreshStage(stage);
      } catch (e) {
        setErrors((prev) => ({ ...prev, [stage]: errMsg(e) }));
      } finally {
        setRunning(null);
      }
    },
    [translationJobId, refreshStage],
  );

  const runRemainingPipeline = useCallback(async () => {
    const tjid = translationJobId;
    if (!tjid || bulkInFlightRef.current || running != null) return;
    bulkInFlightRef.current = true;
    setBulkError(null);
    setBulkPipeline({ label: "Checking pipeline state…" });
    try {
      type Step = {
        skip: (bundle: SummaryBundle, errs: StageErrors) => boolean;
        skipLabel: string;
        runLabel: string;
        run: () => Promise<unknown>;
      };
      const steps: Step[] = [
        {
          skip: isParseDone,
          skipLabel: "Skipping parse (already complete)…",
          runLabel: "Running parse…",
          run: () => postParse(tjid),
        },
        {
          skip: isTmDone,
          skipLabel: "Skipping TM search (already complete)…",
          runLabel: "Running TM search…",
          run: () => postTMSearch(tjid),
        },
        {
          skip: isGlossaryDone,
          skipLabel: "Skipping glossary match (already complete)…",
          runLabel: "Running glossary match…",
          run: () => postGlossaryMatch(tjid),
        },
        {
          skip: isGenerateDone,
          skipLabel: "Skipping generation (already complete)…",
          runLabel: "Running generation…",
          run: () => postGenerateTranslation(tjid),
        },
        {
          skip: isQaDone,
          skipLabel: "Skipping QA (already complete)…",
          runLabel: "Running QA…",
          run: () => postQA(tjid),
        },
        {
          skip: isRevisionDone,
          skipLabel: "Skipping revision (already complete)…",
          runLabel: "Running revision…",
          run: () => postRevision(tjid),
        },
        {
          skip: isRoutingDone,
          skipLabel: "Skipping routing (already complete)…",
          runLabel: "Running routing…",
          run: () => postRouting(tjid),
        },
      ];

      for (const step of steps) {
        const { bundle, errs } = await loadAllSummaries(tjid, { manageLoading: false });
        if (step.skip(bundle, errs)) {
          setBulkPipeline({ label: step.skipLabel });
          continue;
        }
        setBulkPipeline({ label: step.runLabel });
        await step.run();
        await loadAllSummaries(tjid, { manageLoading: false });
      }

      setBulkPipeline({ label: "Refreshing summaries…" });
      await loadAllSummaries(tjid, { manageLoading: true });
    } catch (e) {
      setBulkError(errMsg(e));
      await loadAllSummaries(tjid, { manageLoading: false });
    } finally {
      bulkInFlightRef.current = false;
      setBulkPipeline(null);
    }
  }, [translationJobId, running, loadAllSummaries]);

  const parseSegCount = summaries.parse?.segment_count ?? 0;

  const routingComplete = useMemo(() => isRoutingDone(summaries, errors), [summaries, errors]);
  const reviewHref = `/projects/${encodeURIComponent(projectId)}/review`;
  const showReviewHandoff = routingComplete && !bulkRunning;

  const tabItems = useMemo(
    () =>
      (Object.keys(TAB_LABELS) as TabId[]).map((id) => ({
        id,
        label: TAB_LABELS[id],
        badge:
          id === "parse" && parseSegCount > 0
            ? parseSegCount
            : id === "segments" && parseSegCount > 0
              ? parseSegCount
              : undefined,
        disabled: false,
      })),
    [parseSegCount],
  );

  function renderStagePanel(stage: PipelineStage) {
    const err = errors[stage];
    const busy = running === stage;
    const controlsLocked = busy || summariesLoading || bulkRunning;
    const sk = bundleKey(stage);
    const loadingBlock = summariesLoading && summaries[sk] == null;

    if (err) {
      return (
        <div className="space-y-4">
          <ErrorState title={`${TAB_LABELS[stage]} failed`} message={err} />
          <button
            type="button"
            className={cn(execButtonPrimary, execControlComfortable)}
            disabled={controlsLocked}
            onClick={() => void runStage(stage)}
          >
            {busy ? "Running…" : "Retry run"}
          </button>
        </div>
      );
    }

    if (loadingBlock) {
      return <LoadingState message={`Loading ${TAB_LABELS[stage]} summary…`} />;
    }

    const data = summaries[sk];
    if (data == null && !summariesLoading) {
      return (
        <EmptyState
          title="No summary yet"
          description="Load summaries or run the pipeline step to populate metrics."
        />
      );
    }

    let stats: PipelineSummaryStat[] = [];
    let emptyHint = "";
    let empty = false;

    switch (stage) {
      case "parse": {
        const s = summaries.parse;
        if (!s) break;
        stats = parseStats(s);
        empty = isParseEmpty(s);
        emptyHint = "Run parse to create documents and segments from the translation job.";
        break;
      }
      case "tm": {
        const s = summaries.tm;
        if (!s) break;
        stats = tmStats(s);
        empty = isSegmentEmpty(s.segment_count);
        emptyHint = "No segments yet — complete parse first, then run TM search.";
        break;
      }
      case "glossary": {
        const s = summaries.glossary;
        if (!s) break;
        stats = glossaryStats(s);
        empty = isSegmentEmpty(s.segment_count);
        emptyHint = "No segments yet — run parse and upstream steps first.";
        break;
      }
      case "generate": {
        const s = summaries.generation;
        if (!s) break;
        stats = generationStats(s);
        empty = isSegmentEmpty(s.segment_count);
        emptyHint = "No segments to generate — ensure parse has produced segments.";
        break;
      }
      case "qa": {
        const s = summaries.qa;
        if (!s) break;
        stats = qaStats(s);
        empty = isSegmentEmpty(s.segment_count);
        emptyHint = "No QA data — generate translations first, then run QA.";
        break;
      }
      case "revision": {
        const s = summaries.revision;
        if (!s) break;
        stats = revisionStats(s);
        empty = isSegmentEmpty(s.segment_count);
        emptyHint = "No revision stats — run QA, then revision.";
        break;
      }
      case "routing": {
        const s = summaries.routing;
        if (!s) break;
        stats = routingStats(s);
        empty = isSegmentEmpty(s.segment_count);
        emptyHint = "No routing data — complete revision, then run routing.";
        break;
      }
    }

    const runLabels: Record<PipelineStage, string> = {
      parse: "Run parse",
      tm: "Run TM search",
      glossary: "Run glossary match",
      generate: "Run generation",
      qa: "Run QA",
      revision: "Run revision",
      routing: "Run routing",
    };

    return (
      <div className="space-y-4">
        {busy && !bulkRunning ? <LoadingState message={`Running ${TAB_LABELS[stage]}…`} /> : null}
        {stats.length > 0 ? (
          <PipelineSummaryCard
            title={`${TAB_LABELS[stage]} summary`}
            description={`Translation job ${translationJobId}`}
            stats={stats}
          />
        ) : null}
        {empty ? (
          <EmptyState title="Nothing to show yet" description={emptyHint} />
        ) : null}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={cn(execButtonPrimary, execControlComfortable)}
            disabled={controlsLocked}
            onClick={() => void runStage(stage)}
          >
            {busy ? "Running…" : runLabels[stage]}
          </button>
        </div>
      </div>
    );
  }

  return (
    <ConsoleMain>
      <PageHeader
        title="Translation pipeline"
        description={`Project ${projectId} · orchestrate parse, TM, glossary, MT, QA, revision, and routing.`}
        actions={
          job ? (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                className={cn(execButtonSecondary, execControlComfortable)}
                disabled={
                  jobLoading ||
                  summariesLoading ||
                  bulkRunning ||
                  running != null ||
                  !translationJobId
                }
                onClick={() => void runRemainingPipeline()}
              >
                Run remaining pipeline
              </button>
              <StatusBadge variant={jobStatusVariant(job.status)} label={job.status.replace(/_/g, " ")} />
            </div>
          ) : null
        }
      />

      {jobLoading ? (
        <div className="mt-6">
          <LoadingState message="Loading translation job…" />
        </div>
      ) : null}

      {jobError ? (
        <div className="mt-6">
          <ErrorState title="Translation job" message={jobError} />
        </div>
      ) : null}

      {job && translationJobId ? (
        <div className="mt-6 space-y-4">
          {bulkPipeline ? (
            <div className="rounded-lg border border-[color:var(--exec-border-strong)] bg-[color:var(--exec-surface-muted)] px-4 py-3">
              <LoadingState message={bulkPipeline.label} />
              <p className="mt-2 text-xs text-[color:var(--exec-text-muted)]">
                Running parse (if needed), then TM search, glossary match, generation, QA, revision, and routing.
                Per-stage buttons stay available; they are temporarily disabled while this sequence runs.
              </p>
            </div>
          ) : null}
          {bulkError ? (
            <div className="rounded-lg border border-red-200/80 bg-red-50/80 px-4 py-3 dark:border-red-900/50 dark:bg-red-950/30">
              <ErrorState title="Remaining pipeline stopped" message={bulkError} />
            </div>
          ) : null}
          {showReviewHandoff ? (
            <div className="rounded-lg border border-indigo-600/25 bg-indigo-600/[0.07] px-4 py-4 text-[color:var(--exec-text)]">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-[color:var(--exec-text)]">Routing complete — review is next</p>
                  <p className="mt-1 text-xs leading-relaxed text-[color:var(--exec-text-secondary)]">
                    Parse through routing finished successfully for this translation job. Open the Review workspace to
                    work the queue, finalize, and move toward delivery.
                  </p>
                </div>
                <Link
                  href={reviewHref}
                  className={cn(
                    execButtonPrimaryCta,
                    "hidden shrink-0 no-underline transition-opacity hover:opacity-95 sm:inline-flex",
                  )}
                >
                  Go to Review
                </Link>
              </div>
              <div className="mt-3 sm:hidden">
                <Link
                  href={reviewHref}
                  className={cn(execButtonPrimaryCta, "flex w-full justify-center no-underline")}
                >
                  Go to Review
                </Link>
              </div>
            </div>
          ) : null}
          <SectionCard padded={false} title="Pipeline stages" description="Select a stage to view metrics and run the job step.">
            <div className="border-t border-[color:var(--exec-border-subtle)]">
              <PipelineTabs
                tabs={tabItems}
                value={tab}
                onChange={(id) => setTab(id as TabId)}
                ariaLabel="Pipeline stages"
              />
              <div className="px-4 py-4">
                {tab === "segments" ? (
                  <PipelineSegmentsPanel
                    translationJobId={translationJobId}
                    parseSummary={summaries.parse ?? undefined}
                    summariesLoading={summariesLoading}
                  />
                ) : (
                  renderStagePanel(tab)
                )}
              </div>
            </div>
          </SectionCard>

          {showReviewHandoff ? (
            <div className="flex flex-col gap-3 rounded-lg border border-[color:var(--exec-border-strong)] bg-[color:var(--exec-surface-muted)] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-sm text-[color:var(--exec-text-secondary)]">
                <span className="font-semibold text-[color:var(--exec-text)]">Next step:</span> human review and
                sign-off on the Review page.
              </p>
              <Link
                href={reviewHref}
                className={cn(execButtonPrimaryCta, "shrink-0 text-center no-underline sm:text-left")}
              >
                Go to Review
              </Link>
            </div>
          ) : null}
        </div>
      ) : null}
    </ConsoleMain>
  );
}
