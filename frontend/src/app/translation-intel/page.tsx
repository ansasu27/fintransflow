import { ConsoleMain } from "@/components/layout/ConsoleMain";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";

export default function TranslationIntelPage() {
  return (
    <ConsoleMain>
      <PageHeader
        title="Translation intelligence"
        description="Diagnostics and orchestration views for the intelligence core (API wiring pending)."
      />
      <SectionCard title="Status" description="This route is reserved for operator-facing intel tools.">
        <p className="text-sm text-[color:var(--exec-text-muted)]">
          When backend routes are exposed under <span className="font-mono text-xs">/api/v1/translation-intel</span>, this
          page can surface health, queue depth, and model configuration readouts.
        </p>
      </SectionCard>
    </ConsoleMain>
  );
}
