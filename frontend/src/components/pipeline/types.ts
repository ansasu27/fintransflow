import type { ReactNode } from "react";

import type { TranslationGenerationObservability } from "@/lib/translationGenerationDebug";

/** How the segment translation was produced — align with backend enums. */
export type GenerationMode = "tm" | "mt" | "hybrid" | "human" | "unknown";

/** High-level QA outcome for table badges. */
export type SegmentQaStatus = "pass" | "fail" | "warning" | "pending" | "skipped";

export type SegmentTableRow = {
  id: string;
  /** 1-based or display index */
  ordinal?: number;
  /** Truncated source for the compact row */
  sourcePreview: string;
  /** Segment `text` is prototype placeholder / object-storage stub */
  sourceIsDemoPlaceholder?: boolean;
  tmCandidateCount: number;
  glossaryMatchCount: number;
  generationMode: GenerationMode;
  qaStatus: SegmentQaStatus;
  /** Short routing label (lane, model, vendor, …) */
  routingLabel: string;
  /** Initial translation metadata when GET /segments/{id}/translation succeeded */
  generationMeta?: TranslationGenerationObservability | null;
};

export type TmCandidate = {
  id?: string;
  /** Source side of the TM unit (optional if same as segment) */
  source?: string;
  target: string;
  /** 0–1 or backend-specific score */
  score?: number;
};

export type GlossaryMatch = {
  term: string;
  translation?: string;
  /** Optional note from glossary metadata */
  note?: string;
};

/** Full segment detail for the drawer — map API payloads onto this shape. */
export type SegmentDetail = {
  id: string;
  ordinal?: number;
  sourceText: string;
  tmCandidates: TmCandidate[];
  glossaryMatches: GlossaryMatch[];
  translationOutput: string;
  /** Same fields as segment translation API — for debug / observability */
  generationMeta?: TranslationGenerationObservability | null;
  /** Free-text or structured QA summary for demos */
  qaResult: string;
  revisionResult: string;
  routingResult: string;
};

export type PipelineTabItem = {
  id: string;
  label: string;
  /** Optional count badge */
  badge?: string | number;
  disabled?: boolean;
};

export type PipelineSummaryStat = {
  label: string;
  value: ReactNode;
  /** Subtext under the value */
  hint?: string;
};
