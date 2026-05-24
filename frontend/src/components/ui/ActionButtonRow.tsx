import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type ActionButtonRowProps = {
  children: ReactNode;
  /** Align actions to the start or end of the row */
  align?: "start" | "end";
  className?: string;
};

export function ActionButtonRow({ children, align = "end", className }: ActionButtonRowProps) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center gap-3",
        align === "end" ? "justify-end" : "justify-start",
        className,
      )}
    >
      {children}
    </div>
  );
}
