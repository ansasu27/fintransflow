"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  getProjectFiles,
  postClassifyProjectFiles,
  postEnqueueTranslation,
  postProjectFile,
  postResolveReviewBlock,
  postStartPreprocessing,
  tryGetPreprocessingJob,
  tryGetTranslationJob,
  type ClassifiedFileReadDto,
  type PreprocessingJobReadDto,
  type ProjectFileReadDto,
  type TranslationJobReadDto,
} from "@/lib/api";
import { ConsoleMain } from "@/components/layout/ConsoleMain";
import { execButtonPrimary, execButtonPrimaryCta, execButtonSecondary, execHint, execMetaLabel } from "@/lib/execUi";
import {
  FileRegistrationForm,
  FileTable,
  PreprocessingStatusCard,
  TranslationEnqueueCard,
  type FileRegistrationMetadataPayload,
  type FileTableRow,
  type PreprocessingJobStatus,
  type OcrPipelineState,
  type ReviewPipelineState,
} from "@/components/files";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { WorkflowStatusVariant } from "@/components/ui/StatusBadge";
import { cn } from "@/lib/utils";

function errMsg(e: unknown): string {
  return e instanceof Error ? e.message : "Request failed";
}

function translationJobVariant(status: string): WorkflowStatusVariant {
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

function mapPreprocessingCard(job: PreprocessingJobReadDto): {
  jobStatus: PreprocessingJobStatus;
  ocrState: OcrPipelineState;
  reviewState: ReviewPipelineState;
  detail?: string;
} {
  const s = job.status;
  if (s === "review_required") {
    return {
      jobStatus: "running",
      ocrState: "needs_review",
      reviewState: "pending",
      detail: "Preprocessor requires review (OCR / text extraction). Use “Resolve review block” when ready.",
    };
  }
  if (s === "completed") {
    return {
      jobStatus: "succeeded",
      ocrState: "completed",
      reviewState: "completed",
    };
  }
  if (s === "in_progress") {
    return {
      jobStatus: "running",
      ocrState: "in_progress",
      reviewState: "in_progress",
    };
  }
  return {
    jobStatus: "queued",
    ocrState: "pending",
    reviewState: "pending",
  };
}

function toFileRows(
  files: ProjectFileReadDto[],
  classifiedByFileId: Record<string, ClassifiedFileReadDto>,
): FileTableRow[] {
  return files.map((f) => {
    const c = classifiedByFileId[f.id];
    return {
      id: f.id,
      fileName: f.file_name,
      mimeType: f.mime_type,
      sourceType: f.source_type,
      classificationKind: c ? c.kind : "—",
      ocrRequired: c ? c.ocr_required : null,
      extractableText: c ? c.extractable_text : f.text_extractable,
    };
  });
}

type ProjectFilesClientProps = {
  projectId: string;
};

export function ProjectFilesClient({ projectId }: ProjectFilesClientProps) {
  const [loadError, setLoadError] = useState<string | null>(null);
  const [initialLoading, setInitialLoading] = useState(true);

  const [files, setFiles] = useState<ProjectFileReadDto[]>([]);
  const [classifiedByFileId, setClassifiedByFileId] = useState<Record<string, ClassifiedFileReadDto>>({});
  const [preprocessing, setPreprocessing] = useState<PreprocessingJobReadDto | null>(null);
  const [translationJob, setTranslationJob] = useState<TranslationJobReadDto | null>(null);

  const [actionError, setActionError] = useState<string | null>(null);
  const [actionKey, setActionKey] = useState<string | null>(null);

  const refreshFiles = useCallback(async () => {
    const list = await getProjectFiles(projectId);
    setFiles(list);
  }, [projectId]);

  const refreshPreprocessing = useCallback(async () => {
    setPreprocessing(await tryGetPreprocessingJob(projectId));
  }, [projectId]);

  const refreshTranslationJob = useCallback(async () => {
    setTranslationJob(await tryGetTranslationJob(projectId));
  }, [projectId]);

  const loadAll = useCallback(async () => {
    setLoadError(null);
    try {
      const [fList, prep, tj] = await Promise.all([
        getProjectFiles(projectId),
        tryGetPreprocessingJob(projectId),
        tryGetTranslationJob(projectId),
      ]);
      setFiles(fList);
      setPreprocessing(prep);
      setTranslationJob(tj);
    } catch (e) {
      setLoadError(errMsg(e));
    } finally {
      setInitialLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const tableRows = useMemo(
    () => toFileRows(files, classifiedByFileId),
    [files, classifiedByFileId],
  );

  const fileIds = useMemo(() => files.map((f) => f.id), [files]);

  const runAction = useCallback(async (key: string, fn: () => Promise<void>) => {
    setActionError(null);
    setActionKey(key);
    try {
      await fn();
    } catch (e) {
      setActionError(errMsg(e));
    } finally {
      setActionKey(null);
    }
  }, []);

  const onRegisterMetadata = useCallback(
    async (payload: FileRegistrationMetadataPayload) => {
      await runAction("register", async () => {
        await postProjectFile(projectId, {
          file_name: payload.file_name,
          mime_type: payload.mime_type,
          source_type: payload.source_type,
          text_extractable: payload.text_extractable,
        });
        await refreshFiles();
      });
    },
    [projectId, refreshFiles, runAction],
  );

  const onClassify = useCallback(() => {
    void runAction("classify", async () => {
      const res = await postClassifyProjectFiles(projectId);
      const next: Record<string, ClassifiedFileReadDto> = {};
      res.classified.forEach((c) => {
        next[c.file_id] = c;
      });
      setClassifiedByFileId(next);
      setPreprocessing(res.preprocessing_job);
      await refreshFiles();
    });
  }, [projectId, refreshFiles, runAction]);

  const onStartPreprocessing = useCallback(() => {
    void runAction("startPrep", async () => {
      const job = await postStartPreprocessing(projectId);
      setPreprocessing(job);
    });
  }, [projectId, runAction]);

  const onResolveReview = useCallback(() => {
    void runAction("resolve", async () => {
      const res = await postResolveReviewBlock(projectId);
      setPreprocessing(res.preprocessing_job);
    });
  }, [projectId, runAction]);

  const onEnqueueTranslation = useCallback(() => {
    void runAction("enqueue", async () => {
      const job = await postEnqueueTranslation(projectId);
      setTranslationJob(job);
    });
  }, [projectId, runAction]);

  const prepCard = preprocessing ? mapPreprocessingCard(preprocessing) : null;

  const pipelineHref = `/projects/${encodeURIComponent(projectId)}/pipeline`;
  const hasTranslationJob = Boolean(translationJob);
  const preprocessingComplete = preprocessing?.status === "completed";

  const translationBadge = translationJob ? (
    <StatusBadge
      variant={translationJobVariant(translationJob.status)}
      label={translationJob.status.replace(/_/g, " ")}
    />
  ) : (
    <span className={execHint}>No translation job</span>
  );

  const preprocessingBadge = preprocessing ? (
    <StatusBadge variant="preprocessing" label={preprocessing.status.replace(/_/g, " ")} />
  ) : (
    <span className={execHint}>No preprocessing job</span>
  );

  return (
    <ConsoleMain>
      <PageHeader
        title="Files & preprocessing"
        description={`Project ${projectId} — register files, classify, preprocess, and hand off to translation.`}
      />

      {initialLoading ? (
        <div className="mt-6">
          <LoadingState message="Loading project files and job status…" />
        </div>
      ) : null}

      {loadError ? (
        <div className="mt-6">
          <ErrorState title="Could not load page data" message={loadError} />
        </div>
      ) : null}

      {!initialLoading && !loadError ? (
        <div className="mt-6 space-y-6">
          {actionError ? (
            <ErrorState title="Action failed" message={actionError} />
          ) : null}

          <SectionCard
            title="Pipeline status"
            description={
              hasTranslationJob
                ? "Files and preprocessing are complete for this handoff. Continue on the Pipeline page."
                : "Preprocessing and translation job snapshots for this project."
            }
            headerAction={
              hasTranslationJob ? (
                <Link
                  href={pipelineHref}
                  className={cn(
                    execButtonPrimaryCta,
                    "no-underline transition-opacity hover:opacity-95",
                  )}
                >
                  Go to Pipeline
                </Link>
              ) : null
            }
          >
            {translationJob ? (
              <div className="mb-4 rounded-lg border border-emerald-600/25 bg-emerald-600/[0.06] px-3 py-3 text-[color:var(--exec-text)]">
                <p className="text-sm font-medium text-[color:var(--exec-text)]">Ready for pipeline work</p>
                <p className="mt-1 text-xs leading-relaxed text-[color:var(--exec-text-secondary)]">
                  A translation job is already linked to this project ({translationJob.status.replace(/_/g, " ")}).
                  Use the Pipeline page to run parse, TM, glossary, MT, QA, and routing.
                </p>
                <div className="mt-3 sm:hidden">
                  <Link href={pipelineHref} className={cn(execButtonPrimaryCta, "inline-flex no-underline")}>
                    Go to Pipeline
                  </Link>
                </div>
              </div>
            ) : preprocessingComplete ? (
              <div className="mb-4 rounded-lg border border-[color:var(--exec-border-strong)] bg-[color:var(--exec-surface-muted)] px-3 py-2 text-xs text-[color:var(--exec-text-secondary)]">
                <span className="font-medium text-[color:var(--exec-text)]">Preprocessing complete.</span>{" "}
                When you are ready, enqueue a translation job below to open the pipeline.
              </div>
            ) : null}
            <div className="flex flex-wrap items-center gap-6">
              <div>
                <p className={execMetaLabel}>Preprocessing</p>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  {preprocessingComplete ? (
                    <span
                      className="inline-flex items-center rounded border border-emerald-600/30 bg-emerald-600/[0.08] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-800 dark:text-emerald-200/90"
                      title="Preprocessor finished successfully"
                    >
                      Complete
                    </span>
                  ) : null}
                  {preprocessingBadge}
                </div>
              </div>
              <div>
                <p className={execMetaLabel}>Translation job</p>
                <div className="mt-1">{translationBadge}</div>
              </div>
            </div>
          </SectionCard>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className={execButtonPrimary}
              disabled={actionKey !== null || files.length === 0}
              onClick={onClassify}
            >
              {actionKey === "classify" ? "Classifying…" : "Classify files"}
            </button>
            <button
              type="button"
              className={execButtonPrimary}
              disabled={actionKey !== null}
              onClick={onStartPreprocessing}
            >
              {actionKey === "startPrep" ? "Starting…" : "Start preprocessing"}
            </button>
            <button
              type="button"
              className={execButtonSecondary}
              disabled={actionKey !== null}
              onClick={onResolveReview}
            >
              {actionKey === "resolve" ? "Resolving…" : "Resolve review block"}
            </button>
          </div>

          <FileRegistrationForm
            variant="metadata"
            title="Register file (metadata)"
            description="Create a file record (metadata-only). Then classify to set OCR and document kind."
            onRegisterMetadata={onRegisterMetadata}
            submitLabel="Register file"
            disabled={actionKey !== null}
          />

          {files.length === 0 ? (
            <EmptyState
              title="No files yet"
              description="Register at least one file, then run classify and preprocessing."
            />
          ) : (
            <FileTable
              rows={tableRows}
              title="Project files"
              description="Classification and OCR columns populate after “Classify files”. Intake “Text extractable” shows until then. Until real extraction exists, parse uses prototype placeholder segment text (see Pipeline / Review — marked as demo placeholder)."
            />
          )}

          {preprocessing && prepCard ? (
            <PreprocessingStatusCard
              jobId={preprocessing.id}
              jobStatus={prepCard.jobStatus}
              ocrState={prepCard.ocrState}
              reviewState={prepCard.reviewState}
              detail={prepCard.detail}
              actions={
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    className={execButtonPrimary}
                    disabled={actionKey !== null || hasTranslationJob}
                    onClick={onStartPreprocessing}
                  >
                    {actionKey === "startPrep" ? "Starting…" : "Start preprocessing"}
                  </button>
                  <button
                    type="button"
                    className={execButtonSecondary}
                    disabled={actionKey !== null || hasTranslationJob}
                    onClick={onResolveReview}
                  >
                    {actionKey === "resolve" ? "Resolving…" : "Resolve review block"}
                  </button>
                </div>
              }
            />
          ) : (
            <SectionCard title="Preprocessing job" description="No preprocessing job yet. Classify files, then start preprocessing.">
              <p className="text-sm text-[color:var(--exec-text-secondary)]">
                Preprocessing appears after the first classify/start flow creates a job record.
              </p>
            </SectionCard>
          )}

          {hasTranslationJob ? (
            <div className="flex flex-col gap-3 rounded-lg border border-[color:var(--exec-border-strong)] bg-[color:var(--exec-surface)] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-sm text-[color:var(--exec-text-secondary)]">
                <span className="font-medium text-[color:var(--exec-text)]">Next step:</span> open the Pipeline page to
                run parse, TM, and downstream stages for this translation job.
              </p>
              <Link
                href={pipelineHref}
                className={cn(execButtonPrimaryCta, "shrink-0 no-underline text-center sm:text-left")}
              >
                Go to Pipeline
              </Link>
            </div>
          ) : null}

          <div className={cn(hasTranslationJob && "opacity-[0.62] transition-opacity")}>
            <TranslationEnqueueCard
              fileIds={fileIds}
              title="Translation queue"
              description={
                hasTranslationJob
                  ? "A translation job already exists for this project. Enqueue is disabled — continue on the Pipeline page."
                  : "Enqueue a translation job for this project. File IDs from the table are included for handoff (backend may use project scope)."
              }
              onEnqueue={async () => {
                await onEnqueueTranslation();
              }}
              isSubmitting={actionKey === "enqueue"}
              disabled={actionKey !== null || hasTranslationJob}
            />
          </div>
        </div>
      ) : null}
    </ConsoleMain>
  );
}
