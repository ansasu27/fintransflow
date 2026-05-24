"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiError,
  getOrder,
  getProject,
  getQuote,
  getQuoteRequest,
  postApproveQuote,
  postConfirmPayment,
  postCreateOrderFromQuote,
  postCreateProjectFromOrder,
  postGenerateQuote,
  postMockCheckout,
  type OrderReadDto,
  type PaymentReadDto,
  type ProjectReadDto,
  type QuoteReadDto,
  type QuoteRequestReadDto,
} from "@/lib/api";
import { ConsoleMain } from "@/components/layout/ConsoleMain";
import { parseIntakeDocumentText } from "@/lib/quoteIntakeMeta";
import {
  execBorderTopSubtle,
  execButtonPrimary,
  execButtonPrimaryCta,
  execButtonSecondary,
  execMetaLabel,
  execMetaValue,
  execMetaValueRegular,
  execMetaValueSecondary,
  execMetaMono,
  execMonoMuted,
  execSpinnerSm,
} from "@/lib/execUi";
import { cn } from "@/lib/utils";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { WorkflowStatusVariant } from "@/components/ui/StatusBadge";
import { SummaryCard } from "@/components/ui/SummaryCard";

function errMsg(e: unknown): string {
  return e instanceof Error ? e.message : "Request failed";
}

function prettyStatus(s: string | null | undefined): string {
  if (!s) return "—";
  return s.replaceAll("_", " ");
}

function variantFor(kind: "quote" | "payment" | "order" | "project", status: string | null | undefined): WorkflowStatusVariant {
  const s = (status ?? "").toLowerCase();
  if (s.includes("deliver")) return "delivered";

  if (kind === "payment") {
    if (["confirmed", "paid", "succeeded", "success"].includes(s)) return "approved";
    if (["pending", "awaiting", "requires_action", "requires_payment_method"].includes(s)) return "awaiting_payment";
    return "awaiting_payment";
  }

  if (kind === "quote") {
    if (["approved", "accepted"].includes(s)) return "approved";
    if (["awaiting_payment"].includes(s)) return "awaiting_payment";
    if (["generated", "draft", "created"].includes(s)) return "generated";
    return "generated";
  }

  if (kind === "order") {
    if (["created", "ready"].includes(s)) return "approved";
    return "approved";
  }

  // project
  if (["in_review", "review"].includes(s)) return "review";
  if (["preprocessing"].includes(s)) return "preprocessing";
  if (["ready_for_translation", "queued"].includes(s)) return "ready_for_translation";
  if (["in_translation", "in_progress"].includes(s)) return "in_translation";
  if (["ready_for_delivery"].includes(s)) return "ready_for_delivery";
  return "generated";
}

function formatMoneyMajorUnits(amount: number | null | undefined, currency: string | null | undefined): string {
  if (amount == null) return "—";
  const cur = currency ?? "USD";
  try {
    return new Intl.NumberFormat(undefined, { style: "currency", currency: cur }).format(amount);
  } catch {
    return `${cur} ${amount.toFixed(2)}`;
  }
}

function formatDeadline(value: string | null | undefined): string {
  if (!value?.trim()) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString();
}

type FlowPersist = {
  quoteId?: string;
  paymentId?: string;
  orderId?: string;
  projectId?: string;
};

function flowStorageKey(quoteRequestId: string): string {
  return `fintransflow.opsFlow.${quoteRequestId}`;
}

function readFlowPersist(quoteRequestId: string): FlowPersist {
  if (typeof window === "undefined") return {};
  try {
    const raw = localStorage.getItem(flowStorageKey(quoteRequestId));
    if (!raw) return {};
    return JSON.parse(raw) as FlowPersist;
  } catch {
    return {};
  }
}

function writeFlowPersist(quoteRequestId: string, patch: Partial<FlowPersist>): void {
  if (typeof window === "undefined") return;
  const prev = readFlowPersist(quoteRequestId);
  localStorage.setItem(flowStorageKey(quoteRequestId), JSON.stringify({ ...prev, ...patch }));
}

function requestSummaryFields(req: QuoteRequestReadDto) {
  const { meta } = parseIntakeDocumentText(req.document_text);

  let company = meta?.company_name?.trim() || req.company_name?.trim() || null;
  if (!company && req.client_name?.trim()) {
    const cn = req.client_name.trim();
    company = cn.includes("·") ? cn.split("·")[0]?.trim() || cn : cn;
  }
  company = company || "—";

  let contactName = meta?.contact_name?.trim() || req.contact_name?.trim() || null;
  if (!contactName && req.client_name?.includes("·")) {
    contactName = req.client_name.split("·").map((p) => p.trim())[1] ?? null;
  }
  contactName = contactName || "—";

  const emailGuess = (v: string | undefined) => (v && v.includes("@") ? v : null);

  const contactEmail =
    meta?.contact_email?.trim() ||
    req.contact_email?.trim() ||
    emailGuess(req.client_external_id) ||
    req.client_external_id?.trim() ||
    "—";

  const languageDirection =
    req.language_direction?.trim() ||
    (req.source_language && req.target_language
      ? `${req.source_language} → ${req.target_language}`
      : `${req.source_lang} → ${req.target_lang}`);

  const deadline = formatDeadline(meta?.deadline ?? req.deadline ?? null);
  const fileName = meta?.file_name?.trim() || req.file_name?.trim() || "—";
  const notes = (meta?.notes ?? req.notes)?.trim() || null;

  return { company, contactName, contactEmail, languageDirection, deadline, fileName, notes };
}

type OperationsConsoleClientProps = {
  quoteRequestId: string | null;
};

type FlowPrimaryStep =
  | "generate_quote"
  | "approve_quote"
  | "mock_checkout"
  | "confirm_payment"
  | "create_order"
  | "create_project";

function computePrimaryStep(
  request: QuoteRequestReadDto | null,
  quote: QuoteReadDto | null,
  payment: PaymentReadDto | null,
  order: OrderReadDto | null,
  project: ProjectReadDto | null,
): FlowPrimaryStep | null {
  if (!request) return null;
  if (project?.id) return null;

  if (!quote?.id) {
    if (request.status === "received") return "generate_quote";
    return null;
  }

  if (order?.id) return "create_project";

  if (quote.status === "generated") return "approve_quote";

  if (quote.payment_required && quote.status === "awaiting_payment") {
    if (!payment || payment.status === "failed") return "mock_checkout";
    if (payment.status === "pending") return "confirm_payment";
  }

  /** Backend flips quote to `approved` after paid mock confirm; tolerate brief stale `awaiting_payment` + `paid`. */
  const quoteApprovedForOrder =
    quote.status === "approved" ||
    (quote.payment_required && payment?.status === "paid" && quote.status === "awaiting_payment");

  const orderEligible =
    quoteApprovedForOrder && (!quote.payment_required || payment?.status === "paid");
  if (orderEligible && !order?.id) return "create_order";

  return null;
}

export function OperationsConsoleClient({ quoteRequestId }: OperationsConsoleClientProps) {
  const [phase, setPhase] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [error, setError] = useState<string | null>(null);

  const [request, setRequest] = useState<QuoteRequestReadDto | null>(null);
  const [quote, setQuote] = useState<QuoteReadDto | null>(null);
  const [payment, setPayment] = useState<PaymentReadDto | null>(null);
  const [order, setOrder] = useState<OrderReadDto | null>(null);
  const [project, setProject] = useState<ProjectReadDto | null>(null);

  const [busy, setBusy] = useState<
    | null
    | "refresh"
    | "generate_quote"
    | "approve_quote"
    | "mock_checkout"
    | "confirm_payment"
    | "create_order"
    | "create_project"
  >(null);

  const requestSummary = useMemo(
    () => (request ? requestSummaryFields(request) : null),
    [request],
  );

  const primaryStep = useMemo(
    () => computePrimaryStep(request, quote, payment, order, project),
    [request, quote, payment, order, project],
  );

  const refreshAll = useCallback(async () => {
    if (!quoteRequestId) return;
    setPhase("loading");
    setError(null);
    try {
      const req = await getQuoteRequest(quoteRequestId);
      setRequest(req);

      const persisted = readFlowPersist(quoteRequestId);

      let q: QuoteReadDto | null = null;
      if (persisted.quoteId) {
        q = await getQuote(persisted.quoteId).catch(() => null);
        if (!q) {
          writeFlowPersist(quoteRequestId, { quoteId: undefined });
        }
      }
      if (!q && req.status === "quoted") {
        q = await postGenerateQuote({ quote_request_id: req.id });
        writeFlowPersist(quoteRequestId, { quoteId: q.id });
      }

      setQuote(q);
      setPayment(null);
      setOrder(null);
      setProject(null);

      let hydratedPayment: PaymentReadDto | null = null;
      if (q?.payment_required && (q.status === "awaiting_payment" || q.status === "approved")) {
        try {
          const pay = await postMockCheckout({ quote_id: q.id });
          hydratedPayment = pay;
          setPayment(pay);
          writeFlowPersist(quoteRequestId, { paymentId: pay.id });
        } catch {
          // leave empty; operator can click mock checkout
        }
      }

      if (hydratedPayment?.status === "paid" && q?.id) {
        const qAfterPay = await getQuote(q.id).catch(() => null);
        if (qAfterPay) setQuote(qAfterPay);
      }

      if (persisted.orderId) {
        const o = await getOrder(persisted.orderId).catch(() => null);
        setOrder(o);
        if (!o) writeFlowPersist(quoteRequestId, { orderId: undefined });
      }

      if (persisted.projectId) {
        const p = await getProject(persisted.projectId).catch(() => null);
        setProject(p);
        if (!p) writeFlowPersist(quoteRequestId, { projectId: undefined });
      }

      setPhase("ready");
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) {
        setPhase("ready");
        setRequest(null);
        return;
      }
      setPhase("error");
      setError(errMsg(e));
    }
  }, [quoteRequestId]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  const headerActions = useMemo(() => {
    if (!quoteRequestId) return undefined;
    return (
      <button className={execButtonSecondary} onClick={() => void refreshAll()} disabled={busy != null} type="button">
        Refresh
      </button>
    );
  }, [quoteRequestId, refreshAll, busy]);

  const canGenerateQuote =
    Boolean(request?.id) && request?.status === "received" && quote == null && busy == null;
  const canApproveQuote = Boolean(quote?.id) && busy == null && quote?.status === "generated";
  const canMockCheckout =
    Boolean(quote?.id) &&
    busy == null &&
    quote?.payment_required === true &&
    quote?.status === "awaiting_payment" &&
    payment == null;
  const canConfirmPayment = Boolean(payment?.id) && busy == null && payment?.status === "pending";
  const quoteApprovedForOrder =
    quote?.status === "approved" ||
    (Boolean(quote?.payment_required) && payment?.status === "paid" && quote?.status === "awaiting_payment");

  const canCreateOrder =
    Boolean(quote?.id) &&
    busy == null &&
    order == null &&
    quoteApprovedForOrder &&
    (!quote?.payment_required || payment?.status === "paid");
  const canCreateProject = Boolean(order?.id) && project == null && busy == null;

  async function runAction<T>(id: NonNullable<typeof busy>, fn: () => Promise<T>): Promise<T | null> {
    if (busy) return null;
    setBusy(id);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(errMsg(e));
      return null;
    } finally {
      setBusy(null);
    }
  }

  const handleGenerateQuote = async () => {
    if (!request?.id || !quoteRequestId) return;
    const res = await runAction("generate_quote", async () => postGenerateQuote({ quote_request_id: request.id }));
    if (!res) return;
    setQuote(res);
    setPayment(null);
    setOrder(null);
    setProject(null);
    writeFlowPersist(quoteRequestId, {
      quoteId: res.id,
      paymentId: undefined,
      orderId: undefined,
      projectId: undefined,
    });
  };

  const handleApproveQuote = async () => {
    if (!quote?.id || !quoteRequestId) return;
    const res = await runAction("approve_quote", async () => {
      const approved = await postApproveQuote(quote.id);
      let pay: PaymentReadDto | null = null;
      if (approved.payment_required && approved.status === "awaiting_payment") {
        try {
          pay = await postMockCheckout({ quote_id: approved.id });
        } catch {
          pay = null;
        }
      }
      return { approved, pay };
    });
    if (!res) return;
    setQuote(res.approved);
    if (res.pay) {
      setPayment(res.pay);
      writeFlowPersist(quoteRequestId, { paymentId: res.pay.id });
    }
  };

  const handleMockCheckout = async () => {
    if (!quote?.id || !quoteRequestId) return;
    const res = await runAction("mock_checkout", async () => postMockCheckout({ quote_id: quote.id }));
    if (!res) return;
    setPayment(res);
    writeFlowPersist(quoteRequestId, { paymentId: res.id });
  };

  const handleConfirmPayment = async () => {
    if (!payment?.id || !quote?.id || !quoteRequestId) return;
    const res = await runAction("confirm_payment", async () => postConfirmPayment(payment.id, { success: true }));
    if (!res) return;
    setPayment(res);
    const qFresh = await getQuote(quote.id).catch(() => null);
    if (qFresh) setQuote(qFresh);
    const persisted = readFlowPersist(quoteRequestId);
    if (persisted.orderId) {
      const o = await getOrder(persisted.orderId).catch(() => null);
      if (o) setOrder(o);
    }
  };

  const handleCreateOrder = async () => {
    if (!quote?.id || !quoteRequestId) return;
    const res = await runAction("create_order", async () => postCreateOrderFromQuote(quote.id));
    if (!res) return;
    setOrder(res);
    writeFlowPersist(quoteRequestId, { orderId: res.id });
  };

  const handleCreateProject = async () => {
    if (!order?.id || !quoteRequestId) return;
    const res = await runAction("create_project", async () => postCreateProjectFromOrder(order.id));
    if (!res) return;
    setProject(res);
    writeFlowPersist(quoteRequestId, { projectId: res.id });
  };

  if (!quoteRequestId) {
    return (
      <ConsoleMain>
        <PageHeader title="Quote flow console" description="Internal handoff from client intake." />
        <div className="mt-6">
          <EmptyState
            title="No quote request selected"
            description="Open `/client/request` to submit an intake request, then you’ll land here with context."
          />
        </div>
      </ConsoleMain>
    );
  }

  if (phase === "loading" || phase === "idle") {
    return (
      <ConsoleMain>
        <PageHeader title="Quote flow console" description={`Quote request ${quoteRequestId}`} actions={headerActions} />
        <div className="mt-6">
          <LoadingState message="Loading quote request…" />
        </div>
      </ConsoleMain>
    );
  }

  if (phase === "error") {
    return (
      <ConsoleMain>
        <PageHeader title="Quote flow console" description={`Quote request ${quoteRequestId}`} actions={headerActions} />
        <div className="mt-6">
          <ErrorState
            message={error ?? "Failed to load quote flow"}
            action={
              <button className={execButtonSecondary} onClick={() => void refreshAll()} type="button">
                Retry
              </button>
            }
          />
        </div>
      </ConsoleMain>
    );
  }

  const quoteBadge = quote ? (
    <StatusBadge variant={variantFor("quote", quote.status)} label={`Quote: ${prettyStatus(quote.status)}`} />
  ) : (
    <StatusBadge variant="generated" label="Quote: none" />
  );

  const paymentBadge = payment ? (
    <StatusBadge variant={variantFor("payment", payment.status)} label={`Payment: ${prettyStatus(payment.status)}`} />
  ) : (
    <StatusBadge variant="awaiting_payment" label="Payment: none" />
  );

  const orderBadge = order ? (
    <StatusBadge variant={variantFor("order", order.status)} label={`Order: ${prettyStatus(order.status)}`} />
  ) : (
    <StatusBadge variant="approved" label="Order: none" />
  );

  const projectBadge = project ? (
    <StatusBadge variant={variantFor("project", project.status)} label={`Project: ${prettyStatus(project.status)}`} />
  ) : (
    <StatusBadge variant="generated" label="Project: none" />
  );

  return (
    <ConsoleMain>
      <PageHeader
        title="Quote flow console"
        description="Internal handoff from client intake into approvals, payment, order, and project creation."
        actions={headerActions}
      />

      <div className="mt-4 flex flex-wrap gap-2">
        {quoteBadge}
        {paymentBadge}
        {orderBadge}
        {projectBadge}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-5 space-y-6">
          <SectionCard title="Request summary" description="Client-submitted intake data.">
            {request && requestSummary ? (
              <dl className="grid gap-3 sm:grid-cols-2">
                <div>
                  <dt className={execMetaLabel}>Company name</dt>
                  <dd className={cn("mt-0.5", execMetaValue)}>{requestSummary.company}</dd>
                </div>
                <div>
                  <dt className={execMetaLabel}>Deadline</dt>
                  <dd className={cn("mt-0.5", execMetaValueRegular)}>{requestSummary.deadline}</dd>
                </div>
                <div>
                  <dt className={execMetaLabel}>Contact name</dt>
                  <dd className={cn("mt-0.5", execMetaValueRegular)}>{requestSummary.contactName}</dd>
                </div>
                <div>
                  <dt className={execMetaLabel}>Contact email</dt>
                  <dd className={cn("mt-0.5", execMetaValueRegular)}>{requestSummary.contactEmail}</dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className={execMetaLabel}>Language direction</dt>
                  <dd className={cn("mt-0.5", execMetaValueRegular)}>{requestSummary.languageDirection}</dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className={execMetaLabel}>File name</dt>
                  <dd className={cn("mt-0.5", execMetaValueRegular)}>{requestSummary.fileName}</dd>
                </div>
                {requestSummary.notes ? (
                  <div className="sm:col-span-2">
                    <dt className={execMetaLabel}>Notes</dt>
                    <dd className={cn("mt-0.5", execMetaValueSecondary)}>{requestSummary.notes}</dd>
                  </div>
                ) : null}
                <div className={cn("sm:col-span-2", execBorderTopSubtle, "pt-3")}>
                  <dt className={execMetaLabel}>Client external id</dt>
                  <dd className={cn("mt-0.5", execMonoMuted)}>{request.client_external_id}</dd>
                </div>
              </dl>
            ) : (
              <EmptyState title="Quote request not found" description="The ID may be invalid or the backend is not seeded." />
            )}
          </SectionCard>

          <SectionCard title="Actions" description="Run the internal workflow in order.">
            <div className="grid gap-3">
              <button
                className={cn(execButtonSecondary, primaryStep === "generate_quote" && execButtonPrimaryCta)}
                onClick={() => void handleGenerateQuote()}
                disabled={!canGenerateQuote}
                type="button"
                aria-busy={busy === "generate_quote"}
              >
                {busy === "generate_quote" ? (
                  <span
                    className={
                      primaryStep === "generate_quote"
                        ? "inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
                        : execSpinnerSm
                    }
                    aria-hidden
                  />
                ) : null}
                <span>Generate quote</span>
              </button>
              <button
                className={cn(execButtonSecondary, primaryStep === "approve_quote" && execButtonPrimaryCta)}
                onClick={() => void handleApproveQuote()}
                disabled={!canApproveQuote}
                type="button"
                aria-busy={busy === "approve_quote"}
              >
                {busy === "approve_quote" ? (
                  <span
                    className={
                      primaryStep === "approve_quote"
                        ? "inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
                        : execSpinnerSm
                    }
                    aria-hidden
                  />
                ) : null}
                <span>Approve quote</span>
              </button>
              <button
                className={cn(execButtonSecondary, primaryStep === "mock_checkout" && execButtonPrimaryCta)}
                onClick={() => void handleMockCheckout()}
                disabled={!canMockCheckout}
                type="button"
                aria-busy={busy === "mock_checkout"}
              >
                {busy === "mock_checkout" ? (
                  <span
                    className={
                      primaryStep === "mock_checkout"
                        ? "inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
                        : execSpinnerSm
                    }
                    aria-hidden
                  />
                ) : null}
                <span>Create mock checkout</span>
              </button>
              <button
                className={cn(execButtonSecondary, primaryStep === "confirm_payment" && execButtonPrimaryCta)}
                onClick={() => void handleConfirmPayment()}
                disabled={!canConfirmPayment}
                type="button"
                aria-busy={busy === "confirm_payment"}
              >
                {busy === "confirm_payment" ? (
                  <span
                    className={
                      primaryStep === "confirm_payment"
                        ? "inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
                        : execSpinnerSm
                    }
                    aria-hidden
                  />
                ) : null}
                <span>Confirm payment</span>
              </button>
              <button
                className={cn(execButtonSecondary, primaryStep === "create_order" && execButtonPrimaryCta)}
                onClick={() => void handleCreateOrder()}
                disabled={!canCreateOrder}
                type="button"
                aria-busy={busy === "create_order"}
              >
                {busy === "create_order" ? (
                  <span
                    className={
                      primaryStep === "create_order"
                        ? "inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
                        : execSpinnerSm
                    }
                    aria-hidden
                  />
                ) : null}
                <span>Create order</span>
              </button>
              <button
                className={cn(execButtonSecondary, primaryStep === "create_project" && execButtonPrimaryCta)}
                onClick={() => void handleCreateProject()}
                disabled={!canCreateProject}
                type="button"
                aria-busy={busy === "create_project"}
              >
                {busy === "create_project" ? (
                  <span
                    className={
                      primaryStep === "create_project"
                        ? "inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
                        : execSpinnerSm
                    }
                    aria-hidden
                  />
                ) : null}
                <span>Create project</span>
              </button>

              {error ? <ErrorState message={error} /> : null}

              {project?.id ? (
                <div className="mt-2 rounded-lg border border-[color:var(--exec-border)] bg-[color:var(--exec-surface-muted)] p-4">
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <p className="text-sm font-semibold text-[color:var(--exec-text)]">Project created</p>
                      <p className="mt-0.5 text-xs text-[color:var(--exec-text-muted)]">
                        Continue the workflow in the project dashboard.
                      </p>
                    </div>
                    <Link
                      className={execButtonPrimary}
                      href={`/projects/${encodeURIComponent(project.id)}`}
                    >
                      Open project dashboard
                    </Link>
                  </div>
                </div>
              ) : null}
            </div>
          </SectionCard>
        </div>

        <div className="lg:col-span-7 space-y-6">
          <SectionCard
            title="Quote summary"
            description="Pricing snapshot used to drive approvals and billing."
            headerAction={quote ? <StatusBadge variant={variantFor("quote", quote.status)} label={prettyStatus(quote.status)} /> : undefined}
          >
            {quote ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <SummaryCard title="Total" description="Billed amount (prototype estimate)">
                  <div className="text-2xl font-semibold tabular-nums text-[color:var(--exec-text)]">
                    {formatMoneyMajorUnits(quote.total_amount, quote.currency)}
                  </div>
                </SummaryCard>
                <SummaryCard title="Sizing" description="Billable units × unit price">
                  <div className="space-y-1 text-sm text-[color:var(--exec-text-secondary)]">
                    <div className="flex justify-between gap-3">
                      <span className="text-[color:var(--exec-text-muted)]">Billable units</span>
                      <span className="font-semibold tabular-nums">
                        {quote.unit_count ?? quote.word_count}
                      </span>
                    </div>
                    <div className="flex justify-between gap-3">
                      <span className="text-[color:var(--exec-text-muted)]">Unit basis</span>
                      <span className="font-semibold">
                        {quote.unit_type === "character" ? "Characters" : "Words"}
                      </span>
                    </div>
                    <div className="flex justify-between gap-3">
                      <span className="text-[color:var(--exec-text-muted)]">Unit price</span>
                      <span className="font-semibold tabular-nums">
                        {formatMoneyMajorUnits(quote.unit_price, quote.currency)}
                      </span>
                    </div>
                    <div className="flex justify-between gap-3">
                      <span className="text-[color:var(--exec-text-muted)]">Payment required</span>
                      <span className="font-semibold">{quote.payment_required ? "Yes" : "No"}</span>
                    </div>
                  </div>
                </SummaryCard>
              </div>
            ) : (
              <EmptyState title="No quote yet" description="Generate a quote to see pricing and unlock the rest of the flow." />
            )}
          </SectionCard>

          <SectionCard
            title="Payment"
            description="Prototype payment object created by mock checkout."
            headerAction={payment ? <StatusBadge variant={variantFor("payment", payment.status)} label={prettyStatus(payment.status)} /> : undefined}
          >
            {payment ? (
              <dl className="grid gap-3 sm:grid-cols-2">
                <div>
                  <dt className={execMetaLabel}>Payment id</dt>
                  <dd className={cn("mt-0.5", execMetaMono)}>{payment.id}</dd>
                </div>
                <div>
                  <dt className={execMetaLabel}>Status</dt>
                  <dd className={cn("mt-0.5", execMetaValue)}>{prettyStatus(payment.status)}</dd>
                </div>
                <div>
                  <dt className={execMetaLabel}>Amount</dt>
                  <dd className={cn("mt-0.5", execMetaValue)}>
                    {formatMoneyMajorUnits(payment.amount, payment.currency)}
                  </dd>
                </div>
              </dl>
            ) : (
              <EmptyState title="No payment yet" description="Approve the quote, then create a mock checkout to start payment." />
            )}
          </SectionCard>

          <SectionCard
            title="Order"
            description="Commercial order derived from an approved, paid quote."
            headerAction={order ? <StatusBadge variant={variantFor("order", order.status)} label={prettyStatus(order.status)} /> : undefined}
          >
            {order ? (
              <dl className="grid gap-3 sm:grid-cols-2">
                <div>
                  <dt className={execMetaLabel}>Order id</dt>
                  <dd className={cn("mt-0.5", execMetaMono)}>{order.id}</dd>
                </div>
                <div>
                  <dt className={execMetaLabel}>Status</dt>
                  <dd className={cn("mt-0.5", execMetaValue)}>{prettyStatus(order.status)}</dd>
                </div>
              </dl>
            ) : (
              <EmptyState
                title="No order yet"
                description="Once the quote is approved (and any required mock payment is paid), create the order from the quote."
              />
            )}
          </SectionCard>

          <SectionCard
            title="Project"
            description="Operational container for files, preprocessing, pipeline, review, and delivery."
            headerAction={project ? <StatusBadge variant={variantFor("project", project.status)} label={prettyStatus(project.status)} /> : undefined}
          >
            {project ? (
              <dl className="grid gap-3 sm:grid-cols-2">
                <div>
                  <dt className={execMetaLabel}>Project id</dt>
                  <dd className={cn("mt-0.5", execMetaMono)}>{project.id}</dd>
                </div>
                <div>
                  <dt className={execMetaLabel}>Status</dt>
                  <dd className={cn("mt-0.5", execMetaValue)}>{prettyStatus(project.status)}</dd>
                </div>
                <div className="sm:col-span-2">
                  <Link className={execButtonPrimary} href={`/projects/${encodeURIComponent(project.id)}`}>
                    Open project dashboard
                  </Link>
                </div>
              </dl>
            ) : (
              <EmptyState title="No project yet" description="Create a project from the order to start the operational workflow." />
            )}
          </SectionCard>
        </div>
      </div>
    </ConsoleMain>
  );
}

