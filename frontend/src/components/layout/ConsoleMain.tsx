import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const widths = {
  default: "max-w-6xl",
  narrow: "max-w-3xl",
  wide: "max-w-7xl",
} as const;

export type ConsoleMainWidth = keyof typeof widths;

export type ConsoleMainProps = {
  children: ReactNode;
  width?: ConsoleMainWidth;
  className?: string;
};

/** Primary content column for console pages (max-width + horizontal padding). */
export function ConsoleMain({ children, width = "default", className }: ConsoleMainProps) {
  return (
    <main className={cn("mx-auto w-full px-4 pb-12 pt-6 sm:px-6 lg:px-8", widths[width], className)}>
      {children}
    </main>
  );
}
