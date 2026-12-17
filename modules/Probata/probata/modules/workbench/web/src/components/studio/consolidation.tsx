/** Review placement in configured storage and browse the Cell's files.
 * Uses existing Studio placement routes. No processing or closing prerequisite.
 * Codex · GPT-6 · 2026-11-13.
 */
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { STUDIO_API_BASE } from "@/lib/studio-client";
import { typeLabel } from "@/lib/labels";

type Plan = {
  plan_id: string;
  plan_digest: string;
  home: string;
  counts: { objects: number; bytes: number };
  members: { key: string; destination: string }[];
  status: { state: string; error?: string; relocated?: boolean; sources_removed?: number };
  workflow?: { state: string };
};
type Tree = { membership_revision: number; home: string; files: { path: string; kind: string; size?: number }[] };

async function call<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(STUDIO_API_BASE + path, {
    credentials: "same-origin",
    method: body ? "POST" : "GET",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message || data.detail || `Request failed (${response.status})`);
  return data as T;
}

/** Remount per cell so plan, error and file-browser state start clean instead of being reset in an effect. */
export function StudioConsolidation({ containerId }: { containerId: string }) {
  return <ConsolidationBody key={containerId} containerId={containerId} />;
}

function ConsolidationBody({ containerId }: { containerId: string }) {
  const client = useQueryClient();
  const [plan, setPlan] = useState<Plan | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [showFiles, setShowFiles] = useState(false);
  const [savedId, setSavedId] = useState<string | null>(() =>
    sessionStorage.getItem(`studio-placement:${containerId}`)
  );
  const membership = useQuery({
    queryKey: ["studio", "whole-file-membership", containerId],
    queryFn: () =>
      call<{ membership_revision: number; entries: { package_id: string; source: { internal_locator?: unknown } }[] }>(
        `/containers/${containerId}/membership?limit=1000`
      ),
    retry: false,
  });
  const internalPackages = [
    ...new Set(
      (membership.data?.entries || []).filter((e) => e.source.internal_locator && e.package_id).map((e) => e.package_id)
    ),
  ];
  const repair = async () => {
    if (!membership.data) return;
    setBusy(true);
    setError("");
    try {
      await call(`/containers/${containerId}/membership`, {
        request_key: crypto.randomUUID(),
        expected_membership_revision: membership.data.membership_revision,
        edits: internalPackages.map((package_id) => ({ operation: "whole_files", package_id })),
      });
      setPlan(null);
      setSavedId(null);
      sessionStorage.removeItem(`studio-placement:${containerId}`);
      await client.invalidateQueries({ queryKey: ["studio"] });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not correct package membership");
    } finally {
      setBusy(false);
    }
  };
  const tree = useQuery({
    queryKey: ["studio", "filesystem", containerId],
    queryFn: () => call<Tree>(`/containers/${encodeURIComponent(containerId)}/filesystem`),
    enabled: showFiles,
    retry: false,
  });
  const planId = plan?.plan_id || savedId;
  const progress = useQuery({
    queryKey: ["studio", "placement", planId],
    queryFn: () => call<Plan>(`/placement/plans/${planId}`),
    enabled: !!planId,
    refetchInterval: (q) =>
      q.state.data?.status.state === "planned" ||
      (q.state.data?.status.state === "published" && q.state.data?.workflow?.state !== "running") ||
      ["failed", "terminated", "canceled"].includes(q.state.data?.workflow?.state || "")
        ? false
        : 3000,
  });
  const current = progress.data || plan;
  const review = async () => {
    setBusy(true);
    setError("");
    try {
      const listing = await call<{ membership_revision: number }>(`/listing/containers/${containerId}`);
      const next = await call<Plan>(`/containers/${containerId}/placement-plans`, {
        request_key: crypto.randomUUID(),
        membership_revision: listing.membership_revision,
        container_directory: containerId,
      });
      setPlan(next);
      sessionStorage.setItem(`studio-placement:${containerId}`, next.plan_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not plan consolidation");
    } finally {
      setBusy(false);
    }
  };
  const start = async () => {
    if (!current) return;
    setBusy(true);
    setError("");
    try {
      setPlan(await call<Plan>(`/placement/plans/${current.plan_id}/start`, { plan_digest: current.plan_digest }));
      await progress.refetch();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start consolidation");
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="studio-panel" aria-label="Cell vault">
      <h3>Cell vault</h3>
      {internalPackages.length > 0 && (
        <div>
          <p>
            Older discovery added internal records to {internalPackages.length} packages. Keep only their whole source
            files before consolidation.
          </p>
          <button type="button" className="pw-button" disabled={busy} onClick={() => void repair()}>
            Keep whole files only
          </button>
        </div>
      )}
      {membership.error && <p role="alert">{membership.error.message}</p>}
      <button
        type="button"
        className="pw-button"
        disabled={busy || !membership.isSuccess || internalPackages.length > 0}
        onClick={() => void review()}
      >
        {busy ? "Working…" : "Review Cell placement"}
      </button>
      <button
        type="button"
        className="pw-button"
        onClick={() => {
          setShowFiles(true);
          if (showFiles) void tree.refetch();
        }}
      >
        Browse cell files
      </button>
      {error && <p role="alert">{error}</p>}
      {progress.error && <p role="alert">{progress.error.message}</p>}
      {current && (
        <div>
          <p>
            {current.counts.objects} objects · {current.counts.bytes.toLocaleString()} bytes → {current.home}
          </p>
          <details>
            <summary>Review source and destination paths</summary>
            <ul>
              {current.members.map((m) => (
                <li key={m.destination}>
                  {m.key} → {m.destination}
                </li>
              ))}
            </ul>
          </details>
          <p role="status">
            {current.status.state === "published"
              ? current.status.relocated
                ? "Move recorded"
                : "Placement recorded"
              : typeLabel(current.status.state)}
            {!!current.status.sources_removed && (
              <> · {current.status.sources_removed.toLocaleString()} original locations retired</>
            )}
          </p>
          {current.status.error && <p role="alert">{current.status.error}</p>}
          {current.workflow && <p>Workflow: {current.workflow.state}</p>}
          {(current.status.state === "planned" ||
            ["failed", "not_started", "terminated", "canceled"].includes(current.workflow?.state || "")) && (
            <button type="button" className="pw-button" disabled={busy} onClick={() => void start()}>
              Move into Cell storage
            </button>
          )}
        </div>
      )}
      {showFiles && (
        <div>
          {tree.isPending && <p role="status">Reading indexed sources and cell files…</p>}
          {tree.error && <p role="alert">{tree.error.message}</p>}
          <ul>
            {tree.data?.files.map((f) => (
              <li key={f.path}>
                <a
                  href={`${STUDIO_API_BASE}/containers/${containerId}/filesystem/content?path=${encodeURIComponent(f.path)}`}
                >
                  {f.path.replace(`/containers/${containerId}/`, "")}
                </a>{" "}
                <small>
                  {f.kind}
                  {typeof f.size !== "number" ? "" : ` · ${f.size.toLocaleString()} bytes`}
                </small>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
