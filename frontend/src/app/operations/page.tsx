import { OperationsConsoleClient } from "./OperationsConsoleClient";

export default function OperationsPage({ searchParams }: { searchParams?: { quoteRequestId?: string } }) {
  const quoteRequestId = searchParams?.quoteRequestId ?? null;
  return <OperationsConsoleClient quoteRequestId={quoteRequestId} />;
}
