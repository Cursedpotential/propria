// Byline: Codex · GPT-6 · 2026-10-24.
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { AppLink } from "@/lib/router-compat";
import {
  documentReadHref,
  resumeDocumentSource,
  documentStatusText,
  safeDocumentReturn,
  getDocumentProgress,
  getRetainedDocument,
  type DocumentLocation,
} from "@/lib/document-context";

/** Reopen complete prose with an optional exact Unicode-codepoint passage.
 * Inputs: returned workflow/version and half-open offsets. Output: retained source text and independent status.
 * Effects: actor-bound reads and explicit terminal recovery; use for prose, never synthetic chat turns.
 */
export function DocumentReader({ location }: { location: DocumentLocation }) {
  const mode = "LIVE";
  const [resuming, setResuming] = useState(false);
  const [resumeError, setResumeError] = useState<string | null>(null);
  const [resumed, setResumed] = useState<{ workflow_id: string; run_id: string } | null>(null);
  const resumeLock = useRef(false);
  const selected = useRef<HTMLElement>(null);
  const document = useQuery({
    queryKey: ["retained-document", location.workflow, location.version, location.bodyRef],
    queryFn: ({ signal }) => getRetainedDocument(location, signal),
    retry: false,
  });
  const progress = useQuery({
    queryKey: ["document-progress", location.workflow],
    queryFn: ({ signal }) => getDocumentProgress(location.workflow, signal),
    retry: false,
    refetchInterval: (query) =>
      query.state.data && !["complete", "partial", "failed", "needs_parser"].includes(query.state.data.status)
        ? 3000
        : false,
  });
  const points = document.data ? Array.from(document.data.text) : [];
  const hasPassage = location.start !== undefined || location.end !== undefined;
  const validPassage =
    hasPassage &&
    Boolean(location.version) &&
    Number.isSafeInteger(location.start) &&
    Number.isSafeInteger(location.end) &&
    location.start! >= 0 &&
    location.end! > location.start! &&
    location.end! <= points.length &&
    (location.quote === undefined || points.slice(location.start, location.end).join("") === location.quote);
  useEffect(() => {
    if (validPassage && document.data) selected.current?.scrollIntoView({ block: "center" });
  }, [validPassage, document.data, location.start, location.end]);
  /** Recover the exact observed attempt and offer its returned execution, without a new source submission. */
  async function resume() {
    if (!progress.data || resumeLock.current || resumed) return;
    resumeLock.current = true;
    setResuming(true);
    setResumeError(null);
    try {
      setResumed(await resumeDocumentSource(progress.data, mode));
    } catch (error) {
      setResumeError(error instanceof Error ? error.message : "Document recovery failed");
    } finally {
      resumeLock.current = false;
      setResuming(false);
    }
  }
  return (
    <section aria-label="Retained document" className="mx-auto w-full min-w-0 max-w-4xl space-y-4 p-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="min-w-0 break-words text-xl font-semibold">{document.data?.title || "Document"}</h1>
        <AppLink href={safeDocumentReturn(location.returnTo) ?? "/sources"} className="underline">
          {safeDocumentReturn(location.returnTo) ? "Back to search" : "Back to Sources"}
        </AppLink>
      </header>
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="outline"
          onClick={() => {
            void document.refetch();
            void progress.refetch();
          }}
          disabled={document.isFetching || progress.isFetching}
        >
          Refresh document
        </Button>
        <p role="status">{progress.data ? documentStatusText(progress.data) : "Checking processing status"}</p>
      </div>
      {progress.error && (
        <p role="alert">Processing status unavailable: {progress.error.message}. The document read is independent.</p>
      )}
      {progress.data?.reason && <p role="status">{progress.data.reason}</p>}
      {progress.data && ["partial", "failed"].includes(progress.data.status) && (
        <div className="space-y-2">
          <p>Processing stopped before completion. Resume reuses this source and its retained stage results.</p>
          <Button
            variant="outline"
            disabled={
              resuming ||
              Boolean(resumed) ||
              mode !== "LIVE" ||
              !progress.data.run_id ||
              !progress.data.source_version_ref
            }
            onClick={() => void resume()}
          >
            Resume document processing
          </Button>
        </div>
      )}
      {resumeError && <p role="alert">{resumeError}</p>}
      {resumed && (
        <p role="status">
          Recovery requested.{" "}
          <AppLink className="underline" href={documentReadHref({ ...location, workflow: resumed.workflow_id }, mode)}>
            Open resumed document
          </AppLink>
        </p>
      )}
      {document.isPending && <p role="status">Opening retained text…</p>}
      {document.error && (
        <div role="alert">
          <p>{document.error.message}</p>
          <Button variant="outline" disabled={document.isFetching} onClick={() => void document.refetch()}>
            Retry document read
          </Button>
        </div>
      )}
      {document.data && (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-pw-text-muted">
              Complete retained text · {points.length.toLocaleString()} characters
            </p>
            <AppLink
              className="underline"
              href={
                "/m/search?" +
                new URLSearchParams({
                  search_corpus: "document",
                  document_workflow: location.workflow,
                  document_version: document.data.source_version_ref,
                  document_body_ref: document.data.body_ref,
                  mode,
                })
              }
            >
              Search this document
            </AppLink>
          </div>
          {hasPassage && !validPassage && (
            <p role="alert">
              This passage link has no exact version, valid character range, or matching quote. The full document is
              shown without a highlighted passage.
            </p>
          )}
          <article
            aria-label="Full document text"
            className="whitespace-pre-wrap break-words rounded-pw-control border bg-pw-surface p-4 leading-relaxed [overflow-wrap:anywhere]"
          >
            {validPassage ? (
              <>
                {points.slice(0, location.start).join("")}
                <mark
                  ref={selected}
                  tabIndex={-1}
                  aria-label="Requested passage"
                  className="bg-pw-attention/10 text-pw-on-accent"
                >
                  {points.slice(location.start, location.end).join("")}
                </mark>
                {points.slice(location.end).join("")}
              </>
            ) : (
              document.data.text
            )}
          </article>
          <details className="text-sm">
            <summary>Source and processing details</summary>
            <dl className="mt-2 space-y-2 break-all">
              <dt>Workflow</dt>
              <dd>{document.data.workflow_id}</dd>
              <dt>Source version</dt>
              <dd>{document.data.source_version_ref}</dd>
              <dt>Retained body</dt>
              <dd>{document.data.body_ref}</dd>
              <dt>Search state</dt>
              <dd>{document.data.search_status || "Not returned"}</dd>
            </dl>
            <dl className="mt-3 space-y-2 break-all">
              <dt>Attribution</dt>
              <dd>{document.data.attribution || "Not returned"}</dd>
              <dt>Original source</dt>
              <dd>{document.data.source_ref || "Not returned"}</dd>
              <dt>Original workflow</dt>
              <dd>{document.data.source_workflow_id || "Not returned"}</dd>
              {document.data.run_id && (
                <>
                  <dt>Current run</dt>
                  <dd>{document.data.run_id}</dd>
                </>
              )}
              {document.data.pipeline_recipe && (
                <>
                  <dt>Processing recipe</dt>
                  <dd>{document.data.pipeline_recipe}</dd>
                </>
              )}
              {document.data.generation_ref && (
                <>
                  <dt>Generation</dt>
                  <dd>{document.data.generation_ref}</dd>
                </>
              )}
            </dl>
            {progress.data && (
              <pre className="mt-3 overflow-auto whitespace-pre-wrap break-all">
                {JSON.stringify(progress.data, null, 2)}
              </pre>
            )}
          </details>
        </>
      )}
    </section>
  );
}
