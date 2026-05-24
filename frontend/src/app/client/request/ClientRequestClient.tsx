"use client";

import { useRouter } from "next/navigation";
import { useId, useMemo, useState } from "react";
import { postQuoteRequest, type QuoteRequestReadDto } from "@/lib/api";
import { ConsoleMain } from "@/components/layout/ConsoleMain";
import {
  execBorderTopSubtle,
  execButtonPrimary,
  execButtonSecondary,
  execControlComfortable,
  execField,
  execHint,
  execLabel,
  execMetaLabel,
  execMetaValue,
} from "@/lib/execUi";
import { packIntakeDocumentText } from "@/lib/quoteIntakeMeta";
import { cn } from "@/lib/utils";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatusBadge } from "@/components/ui/StatusBadge";

function normalizeDeadlineInput(value: string): string {
  // Accept `YYYY-MM-DD` from <input type="date"> and convert to ISO.
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return new Date(`${value}T00:00:00Z`).toISOString();
  // If already a datetime-local value, convert to ISO.
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(value)) return new Date(value).toISOString();
  return value;
}

export function ClientRequestClient() {
  const router = useRouter();

  const companyId = useId();
  const contactNameId = useId();
  const contactEmailId = useId();
  const externalId = useId();
  const srcLangId = useId();
  const tgtLangId = useId();
  const deadlineId = useId();
  const notesId = useId();
  const fileNameId = useId();
  const docTextId = useId();

  const [companyName, setCompanyName] = useState("");
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [clientExternalId, setClientExternalId] = useState("");
  const [sourceLanguage, setSourceLanguage] = useState("zh-TW");
  const [targetLanguage, setTargetLanguage] = useState("en");
  const [deadline, setDeadline] = useState("");
  const [notes, setNotes] = useState("");
  const [fileName, setFileName] = useState("");
  const [documentText, setDocumentText] = useState("");

  const [phase, setPhase] = useState<"ready" | "submitting" | "success" | "error">("ready");
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<QuoteRequestReadDto | null>(null);

  const canSubmit = useMemo(() => {
    return (
      companyName.trim().length > 0 &&
      contactName.trim().length > 0 &&
      contactEmail.trim().length > 0 &&
      sourceLanguage.trim().length > 0 &&
      targetLanguage.trim().length > 0 &&
      deadline.trim().length > 0 &&
      fileName.trim().length > 0 &&
      documentText.trim().length > 0
    );
  }, [companyName, contactName, contactEmail, sourceLanguage, targetLanguage, deadline, fileName, documentText]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit || phase === "submitting") return;
    setPhase("submitting");
    setError(null);
    try {
      const packedDoc = packIntakeDocumentText(
        {
          company_name: companyName.trim(),
          contact_name: contactName.trim(),
          contact_email: contactEmail.trim(),
          client_external_id: clientExternalId.trim() ? clientExternalId.trim() : undefined,
          deadline: normalizeDeadlineInput(deadline.trim()),
          notes: notes.trim() ? notes.trim() : undefined,
          file_name: fileName.trim(),
        },
        documentText.trim(),
      );
      const data = await postQuoteRequest({
        source_lang: sourceLanguage.trim(),
        target_lang: targetLanguage.trim(),
        document_text: packedDoc,
        client_name: `${companyName.trim()} · ${contactName.trim()}`,
        client_external_id: clientExternalId.trim() ? clientExternalId.trim() : contactEmail.trim(),
      });
      setCreated(data);
      setPhase("success");

      // Next logical flow is Operations Core (quote triage & project creation).
      const next = `/operations?quoteRequestId=${encodeURIComponent(data.id)}`;
      setTimeout(() => router.push(next), 800);
    } catch (err) {
      setPhase("error");
      setError(err instanceof Error ? err.message : "Failed to submit quote request");
    }
  }

  if (phase === "submitting") {
    return (
      <ConsoleMain width="narrow">
        <PageHeader title="Translation request" description="Submitting your request…" />
        <div className="mt-6">
          <LoadingState message="Submitting quote request…" />
        </div>
      </ConsoleMain>
    );
  }

  if (phase === "success" && created) {
    return (
      <ConsoleMain width="narrow">
        <PageHeader
          title="Request received"
          description="We’ve created your quote request. Redirecting to the next step…"
          actions={<StatusBadge variant="generated" label="Submitted" />}
        />
        <div className="mt-6">
          <SectionCard title="Request details" description="Save this ID for reference.">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className={execMetaLabel}>Quote request id</div>
                  <div className={cn("mt-0.5 font-mono text-sm text-[color:var(--exec-text)]")}>{created.id}</div>
                </div>
                <div className="text-right">
                  <div className={execMetaLabel}>Client</div>
                  <div className={cn("mt-0.5", execMetaValue)}>{created.client_name ?? "—"}</div>
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button
                  className={cn(execButtonSecondary, execControlComfortable)}
                  onClick={() => {
                    navigator.clipboard?.writeText(created.id).catch(() => {});
                  }}
                  type="button"
                >
                  Copy ID
                </button>
                <button
                  className={cn(execButtonPrimary, execControlComfortable)}
                  onClick={() => router.push(`/operations?quoteRequestId=${encodeURIComponent(created.id)}`)}
                  type="button"
                >
                  Continue
                </button>
              </div>
            </div>
          </SectionCard>
        </div>
      </ConsoleMain>
    );
  }

  return (
    <ConsoleMain width="narrow">
      <PageHeader
        title="Translation request"
        description="Provide a few details so we can generate an accurate quote and timeline."
      />

      <div className="mt-6 space-y-6">
        {phase === "error" ? (
          <ErrorState
            message={error ?? "Failed to submit quote request"}
            action={
              <button className={cn(execButtonSecondary, execControlComfortable)} onClick={() => setPhase("ready")} type="button">
                Back to form
              </button>
            }
          />
        ) : null}

        <SectionCard title="Client intake" description="All fields are used only for this demo flow.">
          <form onSubmit={handleSubmit} className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor={companyId} className={execLabel}>
                  Company name
                </label>
                <input
                  id={companyId}
                  className={execField}
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  placeholder="TSMC"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor={contactNameId} className={execLabel}>
                  Contact name
                </label>
                <input
                  id={contactNameId}
                  className={execField}
                  value={contactName}
                  onChange={(e) => setContactName(e.target.value)}
                  placeholder="Alex Chen"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor={contactEmailId} className={execLabel}>
                  Contact email
                </label>
                <input
                  id={contactEmailId}
                  type="email"
                  className={execField}
                  value={contactEmail}
                  onChange={(e) => setContactEmail(e.target.value)}
                  placeholder="alex@company.com"
                  required
                />
              </div>

              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor={externalId} className={execLabel}>
                  Client external ID (optional)
                </label>
                <input
                  id={externalId}
                  className={execField}
                  value={clientExternalId}
                  onChange={(e) => setClientExternalId(e.target.value)}
                  placeholder="CRM-001239"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor={srcLangId} className={execLabel}>
                  Source language
                </label>
                <input
                  id={srcLangId}
                  className={execField}
                  value={sourceLanguage}
                  onChange={(e) => setSourceLanguage(e.target.value)}
                  placeholder="zh-TW"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor={tgtLangId} className={execLabel}>
                  Target language
                </label>
                <input
                  id={tgtLangId}
                  className={execField}
                  value={targetLanguage}
                  onChange={(e) => setTargetLanguage(e.target.value)}
                  placeholder="en"
                  required
                />
              </div>

              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor={deadlineId} className={execLabel}>
                  Deadline
                </label>
                <input
                  id={deadlineId}
                  type="date"
                  className={execField}
                  value={deadline}
                  onChange={(e) => setDeadline(e.target.value)}
                  required
                />
                <p className={execHint}>Used for quote scheduling; no calendar integration in this prototype.</p>
              </div>

              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor={notesId} className={execLabel}>
                  Notes
                </label>
                <textarea
                  id={notesId}
                  className={execField}
                  rows={3}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Any special instructions, style guide, terminology preferences, or formatting constraints…"
                />
              </div>
            </div>

            <div className="grid gap-4">
              <div className="space-y-1.5">
                <label htmlFor={fileNameId} className={execLabel}>
                  File name
                </label>
                <input
                  id={fileNameId}
                  className={execField}
                  value={fileName}
                  onChange={(e) => setFileName(e.target.value)}
                  placeholder="2024-annual-report.pdf"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor={docTextId} className={execLabel}>
                  Document text
                </label>
                <textarea
                  id={docTextId}
                  className={execField}
                  rows={10}
                  value={documentText}
                  onChange={(e) => setDocumentText(e.target.value)}
                  placeholder="Paste the document text here (prototype intake — no upload). Include a few paragraphs for demo purposes."
                  required
                />
                <p className={execHint}>
                  Prototype input. In production this would be a secure file upload + OCR/parse pipeline.
                </p>
              </div>
            </div>

            {!canSubmit ? (
              <div className="pt-2">
                <EmptyState
                  title="Missing required fields"
                  description="Fill in the required fields to enable submission."
                />
              </div>
            ) : null}

            <div className={cn("flex items-center justify-end gap-2 pt-4", execBorderTopSubtle)}>
              <button
                className={cn(execButtonSecondary, execControlComfortable)}
                type="button"
                onClick={() => {
                  setCompanyName("");
                  setContactName("");
                  setContactEmail("");
                  setClientExternalId("");
                  setSourceLanguage("zh-TW");
                  setTargetLanguage("en");
                  setDeadline("");
                  setNotes("");
                  setFileName("");
                  setDocumentText("");
                  setError(null);
                  setPhase("ready");
                  setCreated(null);
                }}
              >
                Reset
              </button>
              <button className={cn(execButtonPrimary, execControlComfortable)} type="submit" disabled={!canSubmit}>
                Submit request
              </button>
            </div>
          </form>
        </SectionCard>
      </div>
    </ConsoleMain>
  );
}

