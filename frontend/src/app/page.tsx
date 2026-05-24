import Link from "next/link";
import { ConsoleMain } from "@/components/layout/ConsoleMain";
import { execButtonSecondary, execControlComfortable } from "@/lib/execUi";
import { cn } from "@/lib/utils";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";

const destinations = [
  { href: "/client/request", title: "Client intake", body: "Submit a translation request and capture document context." },
  { href: "/operations", title: "Operations console", body: "Run quotes, payment, orders, and project creation." },
  { href: "/translation-intel", title: "Translation intel", body: "Placeholder for intelligence-core diagnostics." },
] as const;

export default function HomePage() {
  return (
    <ConsoleMain>
      <PageHeader
        title="FinTransFlow"
        description="Executive console for translation operations — intake through delivery."
      />
      <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {destinations.map((d) => (
          <SectionCard key={d.href} title={d.title} description={d.body}>
            <Link href={d.href} className={cn(execButtonSecondary, execControlComfortable)}>
              Open
            </Link>
          </SectionCard>
        ))}
      </div>
    </ConsoleMain>
  );
}
