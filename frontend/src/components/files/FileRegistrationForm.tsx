"use client";

import type { FormEvent } from "react";
import { useId, useState } from "react";
import {
  execBorderTopSubtle,
  execButtonPrimary,
  execControlComfortable,
  execField,
  execFileInput,
  execHint,
  execLabel,
} from "@/lib/execUi";
import { cn } from "@/lib/utils";
import { SectionCard } from "@/components/ui/SectionCard";
import type { FileRegistrationMetadataPayload, FileRegistrationPayload } from "./types";

const defaultUploadSourceOptions: { value: string; label: string }[] = [
  { value: "upload", label: "Upload" },
  { value: "email", label: "Email" },
  { value: "api", label: "API" },
  { value: "connector", label: "Connector" },
];

/** Values align with backend `FileSourceType`. */
const metadataSourceOptions: { value: string; label: string }[] = [
  { value: "client_upload", label: "Client upload" },
  { value: "email", label: "Email" },
  { value: "api", label: "API" },
  { value: "other", label: "Other" },
];

type UploadProps = {
  variant?: "upload";
  onRegister: (payload: FileRegistrationPayload) => void | Promise<void>;
  onRegisterMetadata?: never;
};

type MetadataProps = {
  variant: "metadata";
  onRegister?: never;
  onRegisterMetadata: (payload: FileRegistrationMetadataPayload) => void | Promise<void>;
};

export type FileRegistrationFormProps = (UploadProps | MetadataProps) & {
  title?: string;
  description?: string;
  submitLabel?: string;
  disabled?: boolean;
  className?: string;
  /** Used when variant is upload */
  sourceTypeOptions?: { value: string; label: string }[];
  defaultSourceType?: string;
};

export function FileRegistrationForm(props: FileRegistrationFormProps) {
  const {
    variant = "upload",
    title = "Register file",
    description,
    submitLabel = "Register",
    disabled = false,
    className,
    sourceTypeOptions = defaultUploadSourceOptions,
    defaultSourceType = "upload",
  } = props;

  const isMetadata = variant === "metadata";

  const id = useId();
  const fileId = `${id}-file`;
  const sourceId = `${id}-source`;
  const notesId = `${id}-notes`;
  const nameId = `${id}-file_name`;
  const mimeId = `${id}-mime`;
  const metaSourceId = `${id}-meta-source`;
  const extractId = `${id}-extract`;

  const [file, setFile] = useState<File | null>(null);
  const [sourceType, setSourceType] = useState(defaultSourceType);
  const [notes, setNotes] = useState("");
  const [fileName, setFileName] = useState("");
  const [mimeType, setMimeType] = useState("application/pdf");
  const [metaSource, setMetaSource] = useState("client_upload");
  const [textExtractable, setTextExtractable] = useState<string>("unknown");
  const [submitting, setSubmitting] = useState(false);

  const busy = disabled || submitting;

  const defaultDescription = isMetadata
    ? "Register file metadata (no binary upload in this prototype)."
    : "Upload a file and record how it entered the system.";

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setSubmitting(true);
    try {
      if (isMetadata) {
        const onMeta = props.onRegisterMetadata;
        if (!onMeta) return;
        const te =
          textExtractable === "unknown" ? null : textExtractable === "yes" ? true : false;
        await onMeta({
          file_name: fileName.trim(),
          mime_type: mimeType.trim(),
          source_type: metaSource,
          text_extractable: te,
        });
      } else {
        const onUp = props.onRegister;
        if (!file || !onUp) return;
        await onUp({
          file,
          sourceType,
          notes: notes.trim() ? notes.trim() : undefined,
        });
      }
    } finally {
      setSubmitting(false);
    }
  }

  const canSubmitMetadata = fileName.trim().length > 0 && mimeType.trim().length > 0;

  if (isMetadata) {
    return (
      <SectionCard title={title} description={description ?? defaultDescription} className={className}>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5 sm:col-span-2">
              <label htmlFor={nameId} className={execLabel}>
                File name
              </label>
              <input
                id={nameId}
                name="file_name"
                type="text"
                required
                value={fileName}
                disabled={busy}
                onChange={(e) => setFileName(e.target.value)}
                placeholder="report.docx"
                className={execField}
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <label htmlFor={mimeId} className={execLabel}>
                MIME type
              </label>
              <input
                id={mimeId}
                name="mime_type"
                type="text"
                required
                value={mimeType}
                disabled={busy}
                onChange={(e) => setMimeType(e.target.value)}
                placeholder="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                className={execField}
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor={metaSourceId} className={execLabel}>
                Source type
              </label>
              <select
                id={metaSourceId}
                name="source_type"
                value={metaSource}
                disabled={busy}
                onChange={(e) => setMetaSource(e.target.value)}
                className={execField}
              >
                {metadataSourceOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1.5">
              <label htmlFor={extractId} className={execLabel}>
                Text extractable
              </label>
              <select
                id={extractId}
                name="text_extractable"
                value={textExtractable}
                disabled={busy}
                onChange={(e) => setTextExtractable(e.target.value)}
                className={execField}
              >
                <option value="unknown">Unknown</option>
                <option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
              <p className={execHint}>Hint for PDFs (ignored for non-PDF in backend).</p>
            </div>
          </div>

          <div className={cn("flex justify-end pt-4", execBorderTopSubtle)}>
            <button
              type="submit"
              disabled={busy || !canSubmitMetadata}
              className={cn(execButtonPrimary, execControlComfortable)}
            >
              {submitting ? "Registering…" : submitLabel}
            </button>
          </div>
        </form>
      </SectionCard>
    );
  }

  return (
    <SectionCard title={title} description={description ?? defaultDescription} className={className}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5 sm:col-span-2">
            <label htmlFor={fileId} className={execLabel}>
              File
            </label>
            <input
              id={fileId}
              name="file"
              type="file"
              disabled={busy}
              required
              onChange={(ev) => {
                const f = ev.target.files?.[0];
                setFile(f ?? null);
              }}
              className={cn(execFileInput, busy && "opacity-60")}
            />
            {file ? (
              <p className={execHint}>
                Selected: <span className="font-medium text-[color:var(--exec-text-secondary)]">{file.name}</span> (
                {(file.size / 1024).toFixed(1)} KB)
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label htmlFor={sourceId} className={execLabel}>
              Source type
            </label>
            <select
              id={sourceId}
              name="sourceType"
              value={sourceType}
              disabled={busy}
              onChange={(e) => setSourceType(e.target.value)}
              className={execField}
            >
              {sourceTypeOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5 sm:col-span-2">
            <label htmlFor={notesId} className={execLabel}>
              Notes <span className="font-normal text-[color:var(--exec-text-placeholder)]">(optional)</span>
            </label>
            <textarea
              id={notesId}
              name="notes"
              rows={2}
              value={notes}
              disabled={busy}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Internal reference, client matter ID, …"
              className={execField}
            />
          </div>
        </div>

        <div className={cn("flex justify-end pt-4", execBorderTopSubtle)}>
          <button
            type="submit"
            disabled={busy || !file}
            className={cn(execButtonPrimary, execControlComfortable)}
          >
            {submitting ? "Registering…" : submitLabel}
          </button>
        </div>
      </form>
    </SectionCard>
  );
}
