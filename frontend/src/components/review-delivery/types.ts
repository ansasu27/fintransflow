import type { ReactNode } from "react";

import type { TranslationGenerationObservability } from "@/lib/translationGenerationDebug";

export type ReviewSummaryStat = {
  label: string;
  value: ReactNode;
  hint?: string;
};

/** Row in the human review queue. */
export type ReviewQueueRow = {
  id: string;
  ordinal?: number;
  sourcePreview: string;
  /** True when full source_text matched prototype placeholder markers (object-storage stub, etc.). */
  sourceIsDemoPlaceholder?: boolean;
  status: "queued" | "in_progress" | "blocked";
  priority?: "normal" | "high";
  /** Optional label (e.g. high risk, terminology) */
  flag?: string | null;
};

/**
 * Editor state for a single segment — lift to parent and sync with API on save.
 */
export type ReviewEditorValue = {
  segmentId: string;
  sourceText: string;
  initialTranslation: string;
  /** Initial machine translation path (TM vs OpenAI vs mock) when the segment translation API returned. */
  initialGenerationMeta?: TranslationGenerationObservability | null;
  revisedTranslation: string;
  finalTranslation: string;
  reviewNotes: string;
  approved: boolean;
};

export type DeliveryBatchStatus =
  | "draft"
  | "preparing"
  | "ready"
  | "partial"
  | "delivered"
  | "failed";

/** Ordered final output for client / file assembly. */
export type DeliveryPreviewRow = {
  id: string;
  /** Display order (typically 1-based). */
  order: number;
  segmentId?: string;
  /** Short source line for context in the preview table */
  sourceExcerpt?: string;
  finalText: string;
  /** True when final text still contains parse placeholder markers (typical for mock MT over stub source). */
  finalReflectsDemoPlaceholder?: boolean;
};
