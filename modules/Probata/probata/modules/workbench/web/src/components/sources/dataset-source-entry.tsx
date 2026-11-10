import { useEffect, useRef, useState } from "react";
import { Database, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { getProfferSourceVersion } from "@/lib/api-client";
import { useAppNavigate } from "@/lib/router-compat";
import type { ProfferSourceObject } from "@/lib/shared/types";
import type { DatasetSourceSelection } from "@/lib/datasets-client";

/** Carry the actual selected original/provider version into explicit dataset membership.
 * Inputs: Sources' selected object, root and optional restored/current provider pin.
 * Outputs: bounded session handoff and dataset navigation. Effects: metadata-only version
 * verification; neither source IDs nor bytes are invented, imported, or written here.
 */
export function DatasetSourceEntry({ source, rootId, expectedVersion }: { source: ProfferSourceObject; rootId: string; expectedVersion?: string | null }) {
  const navigate = useAppNavigate(); const [busy, setBusy] = useState(false); const [error, setError] = useState<Error | null>(null);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  async function openDataset() {
    if (busy || !rootId) return;
    setBusy(true); setError(null); const controller = new AbortController(); request.current = controller;
    try {
      const version = await getProfferSourceVersion(source, rootId, controller.signal, expectedVersion);
      if (controller.signal.aborted) return;
      const selection: DatasetSourceSelection = { name: source.name, source_ref: version.source_ref, provider_version_id: version.provider_version_id, root_id: rootId, key: source.key, expected_byte_length: version.byte_length, expected_etag: version.etag, selected_at: new Date().toISOString() };
      const handle = crypto.randomUUID(); sessionStorage.setItem(`propria.dataset-source.v1:${handle}`, JSON.stringify(selection));
      await navigate.push(`/workspace?view=units&source_selection=${encodeURIComponent(handle)}`);
    } catch (cause) { if (!controller.signal.aborted) setError(cause instanceof Error ? cause : new Error(String(cause))); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }
  return <div className="flex flex-wrap items-center gap-2 border-b bg-pw-surface px-3 py-2 text-xs"><Button size="sm" variant="outline" disabled={busy || !rootId} onClick={() => void openDataset()}>{busy ? <Loader2 className="h-3 w-3 animate-spin" /> : <Database className="h-3 w-3" />}{busy ? "Confirming selected version…" : "Open selected original in Intake"}</Button><span className="truncate text-pw-text-muted" title={source.name}>{source.name}</span>{error && <span role="alert" className="text-pw-danger">{error.message}</span>}</div>;
}
