/** Review indexed B2 placement and browse the container's unified SurrealFS/B2 view.
 * Uses existing Studio placement routes. No processing or closing prerequisite.
 * Codex · GPT-6 · 2026-11-13.
 */
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { STUDIO_API_BASE } from "@/lib/studio-client";

type Plan = { plan_id: string; plan_digest: string; home: string; counts: { objects: number; bytes: number }; members: { key: string; destination: string }[]; status: { state: string; error?: string }; workflow?: { state: string } };
type Tree = { membership_revision: number; home: string; files: { path: string; kind: string; size?: number }[] };

async function call<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(STUDIO_API_BASE + path, { credentials: "same-origin", method: body ? "POST" : "GET",
    headers: body ? { "Content-Type": "application/json" } : undefined, body: body ? JSON.stringify(body) : undefined });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message || data.detail || `Request failed (${response.status})`);
  return data as T;
}

export function StudioConsolidation({ containerId }: { containerId: string }) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [showFiles, setShowFiles] = useState(false);
  const [savedId, setSavedId] = useState<string | null>(null);
  const tree = useQuery({ queryKey: ["studio", "filesystem", containerId],
    queryFn: () => call<Tree>(`/containers/${encodeURIComponent(containerId)}/filesystem`), enabled: showFiles, retry: false });
  const planId = plan?.plan_id || savedId;
  const progress = useQuery({ queryKey: ["studio", "placement", planId],
    queryFn: () => call<Plan>(`/placement/plans/${planId}`), enabled: !!planId,
    refetchInterval: q => ["published", "planned"].includes(q.state.data?.status.state || "planned") || ["failed", "terminated", "canceled"].includes(q.state.data?.workflow?.state || "") ? false : 3000 });
  useEffect(() => { setPlan(null); setError(""); setShowFiles(false); setSavedId(sessionStorage.getItem(`studio-placement:${containerId}`)); }, [containerId]);
  const current = progress.data || plan;
  const review = async () => {
    setBusy(true); setError("");
    try {
      const listing = await call<{ membership_revision: number }>(`/listing/containers/${containerId}`);
      const next = await call<Plan>(`/containers/${containerId}/placement-plans`, { request_key: crypto.randomUUID(),
        membership_revision: listing.membership_revision, container_directory: containerId });
      setPlan(next);
      sessionStorage.setItem(`studio-placement:${containerId}`, next.plan_id);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not plan consolidation"); }
    finally { setBusy(false); }
  };
  const start = async () => {
    if (!current) return;
    setBusy(true); setError("");
    try { setPlan(await call<Plan>(`/placement/plans/${current.plan_id}/start`, { plan_digest: current.plan_digest })); await progress.refetch(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not start consolidation"); }
    finally { setBusy(false); }
  };
  return <section className="studio-panel" aria-label="Container vault">
    <h3>Container vault</h3>
    <p className="studio-muted">Bring the selected packages into this container’s clean B2 home. Processing and closing are not required.</p>
    <button type="button" className="pw-button" disabled={busy} onClick={() => void review()}>{busy ? "Working…" : "Review consolidation"}</button>
    <button type="button" className="pw-button" onClick={() => { setShowFiles(true); if (showFiles) void tree.refetch(); }}>Browse container files</button>
    {error && <p role="alert">{error}</p>}
    {progress.error && <p role="alert">{progress.error.message}</p>}
    {current && <div>
      <p>{current.counts.objects} objects · {current.counts.bytes.toLocaleString()} bytes → {current.home}</p>
      <details><summary>Review source and destination paths</summary><ul>{current.members.map(m => <li key={m.destination}>{m.key} → {m.destination}</li>)}</ul></details>
      <p role="status">{current.status.state === "published" ? "Destination copies verified. Source copies are retained; cleanup has not run." : `Status: ${current.status.state}`}</p>
      {current.status.error && <p role="alert">{current.status.error}</p>}
      {current.workflow && <p>Workflow: {current.workflow.state}</p>}
      {(current.status.state === "planned" || ["failed", "not_started", "terminated", "canceled"].includes(current.workflow?.state || "")) && <button type="button" className="pw-button" disabled={busy} onClick={() => void start()}>Copy and verify in container vault</button>}
    </div>}
    {showFiles && <div>
      {tree.isPending && <p role="status">Reading indexed sources and container files…</p>}
      {tree.error && <p role="alert">{tree.error.message}</p>}
      <ul>{tree.data?.files.map(f => <li key={f.path}><a href={`${STUDIO_API_BASE}/containers/${containerId}/filesystem/content?path=${encodeURIComponent(f.path)}`}>{f.path.replace(`/containers/${containerId}/`, "")}</a> <small>{f.kind}{f.size == null ? "" : ` · ${f.size.toLocaleString()} bytes`}</small></li>)}</ul>
    </div>}
  </section>;
}
