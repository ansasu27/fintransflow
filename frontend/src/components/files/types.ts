import type { ReactNode } from "react";

/**
 * Row shape for registered files — map API responses onto this for FileTable.
 */
export type FileTableRow = {
  id: string;
  fileName: string;
  mimeType: string;
  /** How the file was ingested (upload, email, API, etc.). */
  sourceType: string;
  /** Classifier output kind (financial, legal, …). */
  classificationKind: string;
  /** From classify-files; null until classified. */
  ocrRequired: boolean | null;
  /** Prefer classify `extractable_text`; else intake hint; null if unknown. */
  extractableText: boolean | null;
};

export type FileRegistrationPayload = {
  file: File;
  sourceType: string;
  notes?: string;
};

/** Metadata-only registration — matches `ProjectFileCreate` (no binary upload). */
export type FileRegistrationMetadataPayload = {
  file_name: string;
  mime_type: string;
  source_type: string;
  text_extractable: boolean | null;
};

export type PreprocessingJobStatus =
  | "queued"
  | "running"
  | "succeeded"
  | "failed"
  | "cancelled";

/**
 * OCR pipeline state shown alongside review — align names with your backend.
 */
export type OcrPipelineState =
  | "not_required"
  | "pending"
  | "in_progress"
  | "completed"
  | "failed"
  | "needs_review";

/**
 * Human / QA review state for preprocessed content.
 */
export type ReviewPipelineState =
  | "not_required"
  | "pending"
  | "in_progress"
  | "completed"
  | "failed";

export type TranslationEnqueuePayload = {
  sourceLocale: string;
  targetLocale: string;
  priority: "normal" | "high";
  /** File IDs to enqueue; usually from selection or parent state. */
  fileIds: string[];
};

export type PreprocessingStatusCardProps = {
  jobId: string;
  jobStatus: PreprocessingJobStatus;
  ocrState: OcrPipelineState;
  reviewState: ReviewPipelineState;
  /** Optional detail line (error message, step name, etc.). */
  detail?: string | null;
  actions?: ReactNode;
  className?: string;
};
