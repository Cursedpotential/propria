import { useState, type FormEvent, type ReactNode } from "react";
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, ChevronDown, Loader2, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ApiError } from "@/lib/api-client";
import type { Dataset, DatasetPage, Fields } from "@/lib/datasets-client";

export interface ViewProps { dataset: Dataset; onNavigate: (view: string, documentId?: string, chunkId?: string, pin?: { generationId: string; chunkRevision?: number }) => void }

/** Load cursor pages under the complete selection key; cancellation prevents stale dataset reads.
 * Inputs: dataset-scoped key and bounded fetcher. Output: server pages and next-page controls.
 * Effects: read requests only. Use for datasets/documents/chunks/artifacts/logs.
 */
export function useDatasetPages<T>(key: readonly unknown[], fetcher: (cursor: string | undefined, signal: AbortSignal) => Promise<DatasetPage<T>>, poll = false) {
  return useInfiniteQuery({ queryKey: key, initialPageParam: undefined as string | undefined, queryFn: ({ pageParam, signal }) => fetcher(pageParam, signal), getNextPageParam: (last) => last.next_cursor || undefined, staleTime: 15_000, refetchInterval: poll ? 5000 : false });
}

/** Refresh native dataset records after a guarded write; failed writes remain visible.
 * Inputs: mutation closure. Output: success boolean and pending/error state. Effects: server write/invalidation.
 * Pick for a single operator action; concurrent actions are blocked locally and guarded on server.
 */
export function useDatasetAction() {
  const client = useQueryClient(); const [pending, setPending] = useState(false); const [error, setError] = useState<Error | null>(null);
  async function run(action: () => Promise<unknown>, onSuccess?: () => void) {
    if (pending) return false;
    setPending(true); setError(null);
    try { await action(); await client.invalidateQueries({ queryKey: ["datasets"] }); onSuccess?.(); return true; }
    catch (cause) { setError(cause instanceof Error ? cause : new Error(String(cause))); if (cause instanceof ApiError && cause.status === 409) await client.invalidateQueries({ queryKey: ["datasets"] }); return false; }
    finally { setPending(false); }
  }
  return { run, pending, error, clearError: () => setError(null) };
}

/** Show an actionable exact request failure rather than masking it as empty data. */
export function RequestError({ error, retry }: { error: unknown; retry?: () => void }) {
  if (!error) return null;
  return <div className="ds-error" role="alert"><AlertCircle size={17} /><span>{error instanceof Error ? error.message : String(error)}{error instanceof ApiError && error.status === 409 && " The dataset changed. Current data has been refreshed; review and try again."}</span>{retry && <Button size="sm" variant="outline" onClick={retry}><RefreshCw size={14} />Retry</Button>}</div>;
}

/** Render explicit empty/loading states for a dataset section. */
export function Empty({ title, children, busy = false }: { title: string; children?: ReactNode; busy?: boolean }) { return <div className="ds-empty">{busy && <Loader2 className="ds-spin" size={22} />}<h3>{title}</h3>{children && <div>{children}</div>}</div>; }

/** Preserve cursor paging without assuming that a loaded page is the entire collection. */
export function More({ more, busy, load }: { more?: boolean; busy: boolean; load: () => void }) { return more ? <div className="ds-more"><Button variant="outline" disabled={busy} onClick={load}>{busy ? <Loader2 className="ds-spin" size={15} /> : <ChevronDown size={15} />}Load more</Button></div> : null; }

/** Accessible field layout for native forms. */
export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) { return <label className="ds-field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>; }

/** Display a bounded scalar or readable value; nested metadata stays supplementary. */
export function valueText(value: unknown): string { if (value === null || value === undefined) return "—"; if (typeof value === "string") return value; if (Array.isArray(value)) return value.map(valueText).join(", "); if (typeof value === "object") return Object.entries(value as Fields).map(([key, entry]) => `${key}: ${valueText(entry)}`).join("; "); return String(value); }
export function dateText(value?: string) { if (!value) return "Unknown"; const date = new Date(value); return Number.isNaN(date.valueOf()) ? value : date.toLocaleString(); }

/** Form modal owns submit error and closes only after actual successful persistence. */
export function FormDialog({ title, description, children, onClose, onSubmit, submit = "Save", pending, error }: { title: string; description?: string; children: ReactNode; onClose: () => void; onSubmit: (event: FormEvent<HTMLFormElement>) => void; submit?: string; pending: boolean; error?: unknown }) {
  return <Dialog open onOpenChange={(open) => { if (!open && !pending) onClose(); }}><DialogContent className="ds-dialog"><DialogHeader><DialogTitle>{title}</DialogTitle><DialogDescription>{description || "Changes retain the original source and exact version references."}</DialogDescription></DialogHeader><form onSubmit={onSubmit}><div className="ds-form-body">{children}</div><RequestError error={error} /><footer className="ds-form-footer"><Button variant="outline" type="button" onClick={onClose} disabled={pending}>Cancel</Button><Button type="submit" disabled={pending}>{pending && <Loader2 size={15} className="ds-spin" />}{submit}</Button></footer></form></DialogContent></Dialog>;
}

/** Read a JSON-object extension only when an advanced operator explicitly supplies one. */
export function parseObject(value: string, label: string): Fields { const parsed: unknown = JSON.parse(value || "{}"); if (!parsed || Array.isArray(parsed) || typeof parsed !== "object") throw new Error(`${label} must be an object.`); return parsed as Fields; }

/** Confirm reversible removal of a dataset member; no original bytes are deleted. */
export function RemoveDialog({ name, onClose, onConfirm, pending, error }: { name: string; onClose: () => void; onConfirm: () => void; pending: boolean; error?: unknown }) { return <FormDialog title={`Remove ${name}?`} description="This removes it from the active dataset and retrieval. Its history and original source remain retained." onClose={onClose} onSubmit={(event) => { event.preventDefault(); onConfirm(); }} pending={pending} error={error} submit="Remove"><p>Review the selected item before removing it.</p></FormDialog>; }
