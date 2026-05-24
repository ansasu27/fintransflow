"use client";

import { cn } from "@/lib/utils";
import type { PipelineTabItem } from "./types";

export type PipelineTabsProps = {
  tabs: PipelineTabItem[];
  value: string;
  onChange: (id: string) => void;
  className?: string;
  /** Accessible label for the tablist */
  ariaLabel?: string;
};

export function PipelineTabs({ tabs, value, onChange, className, ariaLabel = "Pipeline sections" }: PipelineTabsProps) {
  return (
    <div className={cn("border-b border-[color:var(--exec-border)] bg-[color:var(--exec-surface)]", className)}>
      <div role="tablist" aria-label={ariaLabel} className="flex flex-wrap gap-0.5 px-1 pb-0 pt-1 sm:px-2">
        {tabs.map((tab) => {
          const selected = value === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-disabled={tab.disabled}
              disabled={tab.disabled}
              onClick={() => !tab.disabled && onChange(tab.id)}
              className={cn(
                "relative flex items-center gap-2 rounded-t-md px-3 py-2 text-sm font-medium transition-colors",
                selected
                  ? "bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text)] after:absolute after:bottom-0 after:left-2 after:right-2 after:h-0.5 after:rounded-full after:bg-[color:var(--exec-ring)]"
                  : "text-[color:var(--exec-text-muted)] hover:bg-[color:var(--exec-surface-muted)] hover:text-[color:var(--exec-text)]",
                tab.disabled && "cursor-not-allowed opacity-50",
              )}
            >
              <span>{tab.label}</span>
              {tab.badge != null && tab.badge !== "" ? (
                <span
                  className={cn(
                    "rounded-full px-1.5 py-0.5 text-xs font-medium tabular-nums",
                    selected
                      ? "bg-[color:var(--exec-border-subtle)] text-[color:var(--exec-text-secondary)]"
                      : "bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text-muted)]",
                  )}
                >
                  {tab.badge}
                </span>
              ) : null}
            </button>
          );
        })}
      </div>
    </div>
  );
}
