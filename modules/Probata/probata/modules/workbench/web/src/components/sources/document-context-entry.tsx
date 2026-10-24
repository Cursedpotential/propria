// Byline: Codex · GPT-6 · 2026-10-24.
import { forwardRef, useImperativeHandle, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { AppLink } from "@/lib/router-compat";
import { getProfferSourceVersion, uploadProfferSource } from "@/lib/api-client";
import { documentReadHref, isTextDocument, documentStatusText, getDocumentProgress, startDocumentSource, resumeDocumentSource, type DocumentSourceRequest } from "@/lib/document-context";
import type { MatterMode, ProfferSourceObject, ProfferUploadResponse } from "@/lib/shared/types";

type Submission = { key: string; request: DocumentSourceRequest; upload?: ProfferUploadResponse; name: string; workflow_id?: string; run_id?: string };
export type SelectedDocument = { object: ProfferSourceObject; rootId: string; providerVersion?: string | null };
export type DocumentContextEntryHandle = { submit: () => Promise<void> };
type EntryProps = { mode: MatterMode; matterId?: string; courtCaseId?: string; selection?: SelectedDocument };
/** Restore only reference/metadata tracking, never a document body or an invented workflow.
 * Input: browser session storage. Output: prior retained submission or null. Effects: storage read only.
 */
function restore(storageKey: string, selection?: SelectedDocument): Submission | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(storageKey) || "null") as Submission | null;
    if (!value || typeof value.key !== "string" || typeof value.request?.source_ref !== "string") return null;
    const bound = selection ? value.request.source_ref === selection.object.source_ref && Boolean(value.request.provider_version_id) && (!selection.providerVersion || value.request.provider_version_id === selection.providerVersion) : value.request.source_ref === value.upload?.acquisition_ref;
    return bound ? value : null;
  } catch { return null; }
}

/** Add ordinary prose through existing upload retention and typed Go submission.
 * Inputs: paste/file or allowlisted object/version, attribution and mode; outputs: actual references.
 * Effects: upload or metadata-only version HEAD, then reference-only submit; retries reuse exact pins/key.
 * Use for narratives/documents, independently of placement and evidence admission.
 */
export const DocumentContextEntry = forwardRef<DocumentContextEntryHandle, EntryProps>(function DocumentContextEntry({ mode, matterId, courtCaseId, selection }, ref) {
  const storageKey = "propria.document-context.submission.v1" + (selection ? ":" + JSON.stringify([selection.rootId, selection.object.source_ref, selection.object.byte_length, selection.object.etag, selection.providerVersion ?? null]) : "");
  const [submission, setSubmission] = useState<Submission | null>(() => restore(storageKey, selection));
  const [input, setInput] = useState<"paste" | "file">("paste");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState(submission?.request.title ?? selection?.object.name ?? "");
  const [kind, setKind] = useState<DocumentSourceRequest["source_kind"]>(submission?.request.source_kind ?? (selection ? "document" : "narrative"));
  const [format, setFormat] = useState<DocumentSourceRequest["declared_format"]>(submission?.request.declared_format ?? (selection && /\.(md|markdown)$/i.test(selection.object.name) ? "markdown" : "plain_text"));
  const [attribution, setAttribution] = useState<DocumentSourceRequest["attribution"]>(submission?.request.attribution ?? "unspecified");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [persistenceError, setPersistenceError] = useState(false);
  const [percent, setPercent] = useState<number | null>(null);
  const lock = useRef(false);
  const status = useQuery({ queryKey: ["document-progress", submission?.workflow_id], queryFn: ({ signal }) => getDocumentProgress(submission!.workflow_id!, signal), enabled: Boolean(submission?.workflow_id), retry: false,
    refetchInterval: query => query.state.data && !["complete", "partial", "failed", "needs_parser"].includes(query.state.data.status) ? 3000 : false });
  const frozen = busy || Boolean(submission);
  const style = "w-full rounded border bg-background px-3 py-2";
  /** Persist server references before further submission; no text is stored in browser storage. */
  function keep(value: Submission) {
    setSubmission(value);
    try { sessionStorage.setItem(storageKey, JSON.stringify(value)); setPersistenceError(false); } catch { setPersistenceError(true); }
  }
  /** Retain bytes or pin the selected provider version, then submit one typed source with stable retry. */
  async function add() {
    if (lock.current || mode !== "LIVE" || submission?.workflow_id) return;
    lock.current = true; setBusy(true); setError(null);
    try {
      let current = submission;
      if (!current && selection) {
        if (!selection.rootId || !isTextDocument(selection.object.name)) throw new Error("Select a text or Markdown document in a configured source root.");
        const version = await getProfferSourceVersion(selection.object, selection.rootId, undefined, selection.providerVersion);
        current = { key: crypto.randomUUID(), name: selection.object.name, request: { source_ref: version.source_ref, provider_version_id: version.provider_version_id, source_kind: kind, declared_format: format, title: title || selection.object.name, attribution,
          ...(matterId && courtCaseId ? { matter_id: matterId, court_case_id: courtCaseId } : {}) } };
        keep(current);
      }
      if (!current) {
        const source = input === "file" ? file : new File([text], format === "markdown" ? "narrative.md" : "narrative.txt", { type: format === "markdown" ? "text/markdown" : "text/plain" });
        if (!source || !source.size) throw new Error("Paste text or choose a nonempty UTF-8 text/Markdown file.");
        if (source.size > 2 * 1024 * 1024) throw new Error("The document reader supports up to 2 MiB of UTF-8 text. This source has not been uploaded.");
        new TextDecoder("utf-8", { fatal: true }).decode(await source.arrayBuffer());
        const upload = await uploadProfferSource(source, mode, setPercent);
        current = { key: crypto.randomUUID(), upload, name: source.name, request: { source_ref: upload.acquisition_ref!, provider_version_id: "", source_kind: kind, declared_format: format, title: title || source.name, attribution,
          ...(matterId && courtCaseId ? { matter_id: matterId, court_case_id: courtCaseId } : {}) } };
        keep(current);
      }
      const execution = await startDocumentSource(current.request, current.key, mode);
      keep({ ...current, ...execution });
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Document submission failed"); }
    finally { lock.current = false; setBusy(false); setPercent(null); }
  }
  /** Resume only the observed terminal attempt; retain returned execution IDs before refreshing. */
  async function resume() {
    if (lock.current || !submission || !status.data) return;
    lock.current = true; setBusy(true); setError(null);
    try { const execution = await resumeDocumentSource(status.data, mode); keep({ ...submission, ...execution }); await status.refetch(); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "Document recovery failed"); }
    finally { lock.current = false; setBusy(false); }
  }
  useImperativeHandle(ref, () => ({ submit: add }));
  return <details open={selection ? true : undefined} className="border-b bg-card px-3 py-2" data-testid="document-context-entry">
    <summary className="cursor-pointer text-sm font-medium">{selection ? "Selected document context" : "Add narrative or document"}</summary>
    <div className="max-h-[75vh] space-y-4 overflow-auto py-3">
      <p className="text-sm">{selection ? "Process this selected text/Markdown object as a complete document. Its exact source version is checked before submission." : "Paste your account or add a UTF-8 text/Markdown document. It remains a complete document with your selected attribution."}</p>
      {selection && <p className="break-all text-sm">{selection.object.name} · {selection.providerVersion ? "Pinned provider version: " + selection.providerVersion : "Current listed object"}</p>}
      {mode === "DEV" && <p role="status">Document upload and processing are unavailable in Dev until isolated storage is implemented.</p>}
      <fieldset disabled={frozen || mode === "DEV"} className="space-y-3">
        <legend className="sr-only">Document input</legend>
        {!selection && <><div className="flex flex-wrap gap-4"><label><input type="radio" name="document-input" checked={input === "paste"} onChange={() => setInput("paste")} /> Paste text</label><label><input type="radio" name="document-input" checked={input === "file"} onChange={() => setInput("file")} /> Upload text file</label></div>
        {input === "paste" ? <label className="block">Document text<textarea className={style + " mt-1 min-h-40"} value={text} onChange={e => setText(e.target.value)} /></label> : <label className="block">Text or Markdown file<input type="file" accept=".txt,.md,.markdown,text/plain,text/markdown" className={style + " mt-1"} onChange={e => { const selected = e.target.files?.[0] ?? null; setFile(selected); if (selected) setFormat(/\.(md|markdown)$/i.test(selected.name) ? "markdown" : "plain_text"); }} /></label>}</>}
        <label className="block">Title (optional)<input maxLength={512} className={style + " mt-1"} value={title} onChange={e => setTitle(e.target.value)} /></label>
        <div className="grid gap-3 sm:grid-cols-3">
          <label>Document kind<select className={style} value={kind} onChange={e => setKind(e.target.value as typeof kind)}><option value="narrative">Narrative</option><option value="document">Document</option><option value="ai_derived_document">AI-derived document</option></select></label>
          <label>Text format<select className={style} value={format} onChange={e => setFormat(e.target.value as typeof format)}><option value="plain_text">Plain text</option><option value="markdown">Markdown</option></select></label>
          <label>Attribution<select className={style} value={attribution} onChange={e => setAttribution(e.target.value as typeof attribution)}><option value="unspecified">Not specified</option><option value="owner_account">My account</option><option value="ai_derived">AI-derived</option><option value="mixed">Mixed</option></select></label>
        </div>
      </fieldset>
      {!submission?.workflow_id && <Button disabled={busy || mode !== "LIVE"} onClick={() => void add()}>{busy ? percent !== null ? "Uploading " + percent + "%" : "Submitting document…" : submission ? "Retry document submission" : "Add document to context"}</Button>}
      {error && <p role="alert">{error}</p>}
      {submission && <div className="space-y-3">
        <p role="status">{status.data ? documentStatusText(status.data) : submission.workflow_id ? "Processing requested; checking document status" : selection ? "Exact source version pinned. Processing submission is not confirmed; retry uses the same request." : "Original bytes retained. Processing submission is not confirmed; retry uses the same request."}</p>
        {status.error && <p role="alert">{status.error.message}</p>}
        {status.data?.reason && <p>{status.data.reason}</p>}
        {submission.workflow_id && <div className="flex flex-wrap gap-3"><AppLink className="underline" href={documentReadHref({ workflow: submission.workflow_id, version: status.data?.source_version_ref }, mode)}>Open full document</AppLink><Button variant="outline" disabled={status.isFetching} onClick={() => void status.refetch()}>Refresh processing status</Button></div>}
        {status.data && ["partial", "failed"].includes(status.data.status) && <div className="space-y-2"><p>Processing stopped. Resume uses this source and its retained stage results.</p><Button variant="outline" disabled={busy || mode !== "LIVE" || !status.data.run_id || !status.data.source_version_ref} onClick={() => void resume()}>Resume document processing</Button></div>}
        {persistenceError && <p role="alert">This browser could not retain the submission references for reload. Keep the source details before leaving.</p>}
        <details><summary>Source and submission details</summary><pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all text-xs">{JSON.stringify({ ...submission, status: status.data }, null, 2)}</pre></details>
        {submission.workflow_id && !selection && <Button variant="outline" disabled={busy} onClick={() => { setSubmission(null); setText(""); setFile(null); setTitle(""); setError(null); try { sessionStorage.removeItem(storageKey); } catch { setPersistenceError(true); } }}>Add another document</Button>}
      </div>}
    </div>
  </details>;
});
