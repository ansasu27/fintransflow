"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

const nav = [
  { href: "/", label: "Home" },
  { href: "/client/request", label: "Client intake" },
  { href: "/operations", label: "Operations" },
  { href: "/translation-intel", label: "Intel" },
] as const;

function NavLink({ href, label, pathname }: { href: string; label: string; pathname: string | null }) {
  const active =
    href === "/"
      ? pathname === "/"
      : pathname === href || (pathname?.startsWith(href) ?? false);
  return (
    <Link
      href={href}
      className={cn(
        "rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors",
        active
          ? "bg-[color:var(--exec-surface-muted)] text-[color:var(--exec-text)]"
          : "text-[color:var(--exec-text-muted)] hover:bg-[color:var(--exec-surface-muted)] hover:text-[color:var(--exec-text)]",
      )}
    >
      {label}
    </Link>
  );
}

export type AppShellProps = {
  children: ReactNode;
};

/** Application chrome: top bar, navigation, canvas background. */
export function AppShell({ children }: AppShellProps) {
  const pathname = usePathname();
  return (
    <div className="flex min-h-screen flex-col bg-[color:var(--exec-canvas)] text-[color:var(--exec-text)]">
      <header className="sticky top-0 z-40 border-b border-[color:var(--exec-border)] bg-[color:var(--exec-surface-header)]/95 backdrop-blur-sm">
        <div className="mx-auto flex h-14 w-full max-w-[90rem] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-6">
            <Link
              href="/"
              className="shrink-0 text-sm font-semibold tracking-tight text-[color:var(--exec-text)]"
            >
              FinTransFlow
            </Link>
            <span className="hidden h-5 w-px shrink-0 bg-[color:var(--exec-border)] sm:block" aria-hidden />
            <nav className="hidden min-w-0 items-center gap-0.5 sm:flex" aria-label="Primary">
              {nav.map((item) => (
                <NavLink key={item.href} href={item.href} label={item.label} pathname={pathname} />
              ))}
            </nav>
          </div>
          <p className="hidden text-xs text-[color:var(--exec-text-muted)] lg:block">Executive console</p>
        </div>
        <nav
          className="flex gap-0.5 overflow-x-auto border-t border-[color:var(--exec-border-subtle)] px-4 py-2 sm:hidden"
          aria-label="Primary mobile"
        >
          {nav.map((item) => (
            <NavLink key={item.href} href={item.href} label={item.label} pathname={pathname} />
          ))}
        </nav>
      </header>
      <div className="flex flex-1 flex-col">{children}</div>
    </div>
  );
}
