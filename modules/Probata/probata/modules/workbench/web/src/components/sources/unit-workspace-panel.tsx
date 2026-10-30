import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import type { PlacementReceipt, PlacementUnit } from "@/lib/placement-client";
import type { MatterMode } from "@/lib/shared/types";

interface WorkspaceMember {
  member_id: string;
  native_locator: string;
  originals: { provider: string; bucket: string; key: string; provider_version_id: string }[];
}
interface Workspace {
  status: "verified";
  files_verified: number;
  manifest: { unit_id: string; revision: string; pg_manifest_ref: string; missing_member_refs: string[] };
  members: WorkspaceMember[];
}

/** Open, retry and reopen an actor-private package workspace using persisted pointers.
 * Inputs: backend package/receipt and mode. Output: member browser. Effects: explicit
 * API calls and exact original streams. Parent keys this component by exact selection.
 */
export function UnitWorkspacePanel(props: {
  unit: PlacementUnit; receipt: PlacementReceipt; mode: MatterMode;
}) {
  return <WorkspaceSelection key={JSON.stringify([props.unit.unit_id, props.unit.revision, props.receipt.receipt_id, props.mode])} {...props} />;
}

/** Retain the last verified selection across failed reads of this exact package revision.
 * Inputs: keyed catalog selection. Output: qualified saved view. Effects: explicit API reads
 * or preparation; stale in-flight responses are ignored after unmount or a newer attempt.
 */
function WorkspaceSelection({ unit, receipt, mode }: {
  unit: PlacementUnit; receipt: PlacementReceipt; mode: MatterMode;
}) {
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<WorkspaceMember | null>(null);
  const attempt = useRef(0);
  useEffect(() => () => { attempt.current += 1; }, []);
  const exactRevision = typeof unit.revision === "string" && /^[1-9][0-9]{0,18}$/.test(unit.revision) && BigInt(unit.revision) <= 9223372036854775807n;
  const base = `/api/proffer/workspaces/units/${encodeURIComponent(unit.unit_id)}/revisions/${unit.revision}`;
  const query = new URLSearchParams({ receipt_id: receipt.receipt_id, mode });

  async function open(publish: boolean) {
    const current = ++attempt.current;
    setBusy(true);
    setError("");
    try {
      if (!exactRevision) throw new Error("Catalog revision precision is unavailable; no request was sent.");
      const next = await apiFetch<Workspace>(`${base}?${query}`, { method: publish ? "POST" : "GET" });
      if (next.status !== "verified" || next.manifest?.unit_id !== unit.unit_id || next.manifest.revision !== unit.revision || next.manifest.pg_manifest_ref !== receipt.receipt_id || !Array.isArray(next.members) || !Array.isArray(next.manifest.missing_member_refs) || next.members.some((member) => typeof member.member_id !== "string" || typeof member.native_locator !== "string" || !Array.isArray(member.originals))) {
        throw new Error("Workspace response did not confirm this exact selection.");
      }
      if (current !== attempt.current) return;
      setWorkspace(next);
      setSelected((previous) => previous ? next.members.find((member) => member.member_id === previous.member_id) ?? null : null);
    } catch (cause) {
      if (current === attempt.current) setError(cause instanceof Error ? cause.message : "Workspace unavailable. Retry this revision.");
    } finally {
      if (current === attempt.current) setBusy(false);
    }
  }

  function originalUrl(member: WorkspaceMember, download = false) {
    const pins = new URLSearchParams(query);
    pins.set("member_id", member.member_id);
    if (download) pins.set("download", "true");
    return `${base}/original?${pins}`;
  }

  return <section aria-label="Package workspace" className="mt-3 rounded border p-3">
    <h3 className="font-medium">Package workspace</h3>
    <p className="my-2 text-muted-foreground">Open the saved workspace or prepare its source references. Originals retain their recorded versions. Working material stays separate.</p>
    <div className="flex flex-wrap gap-2">
      <Button size="sm" variant="outline" disabled={busy || !exactRevision} onClick={() => void open(false)}>Open / reopen workspace</Button>
      <Button size="sm" variant="outline" disabled={busy || !exactRevision || mode === "DEV"} onClick={() => void open(true)}>Prepare / retry workspace</Button>
    </div>
    {!exactRevision && <p role="alert">Catalog revision precision is unavailable; no workspace request was sent.</p>}
    {mode === "DEV" && <p className="my-2">Preparation requires isolated development storage. Saved workspaces can still be read.</p>}
    {busy && <p role="status">Checking package authority and saved source references…</p>}
    {error && <p role="alert" className="my-2 text-destructive">{error}</p>}
    {workspace && <>
      <p role="status" className="my-2">{busy || error ? "Last verified view; current readback is unconfirmed. " : "Verified "}Revision {workspace.manifest.revision} · {workspace.files_verified} saved reference files</p>
      <ul className="space-y-2">{workspace.members.map((member) => <li key={member.member_id} className="rounded border p-2">
        <span className="break-all">{member.native_locator}</span>
        {member.originals.length === 1 ? <>
          <span className="ml-2 text-muted-foreground">Version {member.originals[0].provider_version_id}</span>
          <Button className="ml-2" size="sm" variant="outline" onClick={() => setSelected(member)}>Preview original</Button>
          <a className="ml-2 underline" href={originalUrl(member, true)}>Download original</a>
        </> : <span className="ml-2">Original resolution required</span>}
      </li>)}</ul>
      {workspace.manifest.missing_member_refs.length > 0 && <p className="my-2">Unresolved optional members: {workspace.manifest.missing_member_refs.join(", ")}</p>}
      {selected && <div className="mt-3">
        <div className="flex items-center justify-between"><p className="break-all">{selected.native_locator}</p><Button size="sm" variant="outline" onClick={() => setSelected(null)}>Close preview</Button></div>
        <iframe title={`Original preview: ${selected.native_locator}`} src={originalUrl(selected)} sandbox="" className="mt-2 h-96 w-full rounded border" />
      </div>}
    </>}
  </section>;
}
