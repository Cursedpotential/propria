import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { STUDIO_KEY, studioApi, studioKeys } from "@/lib/studio-client";
import { membershipApi, MembershipApiError, type MembershipAcceptCommand, type MembershipCreateCommand, type MembershipReassignCommand, type MembershipEdit } from "@/lib/studio-membership-client";
import { ASSEMBLY_STORAGE_EVENT, reconcileAcceptedDraft, type StudioAssembly } from "./use-studio-assembly";
import { containerLabel } from "./studio-adapter";
// Files are never renamed (Matt 2026-11-16 11:24); the path field may change only the folder. Task studio, Claude Code
// · Opus 5.5 · 2026-11-16.
import { fileRenameProblem, sourceFileName } from "@/lib/studio-proposals";

type Pending = { kind: "create"; body: MembershipCreateCommand } | { kind: "accept"; target: string; body: MembershipAcceptCommand } | { kind: "reassign"; packageId: string; body: MembershipReassignCommand };
const REQUEST_KEY = "propria.sources.pending-command.v1";
const STAGE_KEY = "propria.sources.staged-command.v1";
function restoreCommand(key = REQUEST_KEY): Pending | null {
  try { return JSON.parse(sessionStorage.getItem(key) || "null") as Pending | null; } catch { return null; }
}
const blankChanges = () => ({ decisions: {} as Record<string, "include" | "exclude">, paths: {} as Record<string, string>, removed: [] as string[] });

/** Right-pane assembly decisions: explicit membership, grouping and proposed layout, never physical movement.
 * Inputs: persistent pending selection and optionally inspected discovery container.
 * Outputs: owner-reviewed revision commands and receipt/status. Effects: the membership API only;
 * the former move-first platform route is deliberately not used. Chunk C2 (Claude Code · Opus 5.5 · 2026-11-10): the retired
 * word is gone from what a person reads.
 */
export function AssemblyPane({ assembly, inspectedContainer }: { assembly: StudioAssembly; inspectedContainer: string | null }) {
  const { draft, update } = assembly;
  const client = useQueryClient();
  const containers = useQuery({ queryKey: studioKeys.containers(), queryFn: ({ signal }) => studioApi.containers(signal) });
  const current = useQuery({ queryKey: ["studio", "membership", draft.target], queryFn: ({ signal }) => membershipApi.allMembership(draft.target, signal), enabled: !!draft.target, retry: false });
  const candidates = useQuery({ queryKey: studioKeys.packages(), queryFn: ({ signal }) => studioApi.packages(undefined, signal) });
  const [label, setLabel] = useState("");
  const [pending, setPending] = useState<Pending | null>(() => restoreCommand());
  const [staged, setStaged] = useState<Pending | null>(() => restoreCommand(STAGE_KEY));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [conflict, setConflict] = useState(false);
  const [rejected, setRejected] = useState(false);
  const [message, setMessage] = useState("");
  const [reassignTo, setReassignTo] = useState("");
  const [memberFilter, setMemberFilter] = useState("");
  const [memberLimit, setMemberLimit] = useState(100);
  const [pendingLimit, setPendingLimit] = useState(100);
  const changes = draft.changes?.[draft.target] ?? blankChanges();
  const pendingCount = draft.sources.length + draft.proposals.length + Object.keys(changes.decisions).length + Object.keys(changes.paths).length + changes.removed.length;
  // Stage stays off while a typed path would rename a file (Matt 2026-11-16 11:24; the server refuses it too).
  const renamesAFile = !!current.data?.entries.some((e) => !!fileRenameProblem(changes.paths[e.association_id], sourceFileName(e.container_relative_path, e.source.source_locator)));
  const targetChoices = containers.data ?? [];
  const locked = busy || !!pending || !!staged;
  const setReviewLocked = assembly.setReviewLocked;
  useEffect(() => { setReviewLocked(busy || !!pending || !!staged); return () => setReviewLocked(false); }, [busy, pending, staged, setReviewLocked]);
  useEffect(() => {
    const sync = () => { setPending(restoreCommand()); setStaged(restoreCommand(STAGE_KEY)); };
    window.addEventListener(ASSEMBLY_STORAGE_EVENT, sync);
    return () => window.removeEventListener(ASSEMBLY_STORAGE_EVENT, sync);
  }, []);
  const change = (fn: (c: ReturnType<typeof blankChanges>) => ReturnType<typeof blankChanges>) =>
    update(d => ({ ...d, changes: { ...d.changes, [d.target]: fn(d.changes?.[d.target] ?? blankChanges()) } }));

  /** Retain the identical request across unknown acknowledgements; conflicts require explicit review before rebasing. */
  const execute = async (command: Pending) => {
    setBusy(true); setError(""); setConflict(false); setRejected(false); setPending(command);
    let sent = false;
    try {
      sessionStorage.setItem(REQUEST_KEY, JSON.stringify(command));
      sent = true;
      const receipt = command.kind === "create" ? await membershipApi.create(command.body)
        : command.kind === "accept" ? await membershipApi.accept(command.target, command.body)
        : await membershipApi.reassign(command.packageId, command.body);
      if (command.kind === "create") {
        assembly.persistUpdate(d => ({ ...d, target: receipt.container_id })); setLabel("");
      } else if (command.kind === "accept") {
        assembly.persistUpdate(d => reconcileAcceptedDraft(d, command.target, command.body));
      }
      sessionStorage.removeItem(STAGE_KEY); setStaged(null);
      sessionStorage.removeItem(REQUEST_KEY); setPending(null);
      window.dispatchEvent(new Event(ASSEMBLY_STORAGE_EVENT));
      setMessage(`Saved as revision ${receipt.membership_revision} of the container: ${receipt.counts.packages} ${receipt.counts.packages === 1 ? "package" : "packages"}, ${receipt.counts.included_objects} files included, ${receipt.counts.excluded} left out. Source files unchanged.`);
      await client.invalidateQueries({ queryKey: STUDIO_KEY });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Membership request failed");
      setConflict(e instanceof MembershipApiError && e.status === 409);
      setRejected(!sent || (e instanceof MembershipApiError && [400, 401, 403, 404, 405, 413, 415, 422].includes(e.status)));
    } finally { setBusy(false); }
  };

  /** Compile exactly the reviewed observations, proposal fingerprints and saved association edits. */
  const stage = () => {
    if (!current.data || locked || assembly.busy) return;
    const groups = new Map<string, string[]>();
    for (const s of draft.sources) if (s.decision === "include" && s.group.trim()) groups.set(s.group.trim(), [...(groups.get(s.group.trim()) ?? []), s.entryId]);
    const edits: MembershipEdit[] = [
      ...[...groups].map(([group, ids]): MembershipEdit => ({ operation: "create_package", label: group, member_entry_ids: ids })),
      ...Object.entries(changes.paths).map(([id, path]): MembershipEdit => ({ operation: "set_relative_path", association_id: id, path: path.trim() || null })),
      ...changes.removed.map((id): MembershipEdit => ({ operation: "remove_package", package_id: id })),
    ];
    const command: Pending = { kind: "accept", target: draft.target, body: {
      request_key: crypto.randomUUID(), expected_membership_revision: current.data.membership_revision,
      packages: draft.proposals.map(p => ({ proposal_id: p.proposal_id, proposal_revision: p.proposal_revision })),
      member_decisions: [
        ...draft.sources.filter(s => s.decision === "exclude" || !s.group.trim()).map(s => ({ entry_id: s.entryId, decision: s.decision })),
        ...Object.entries(changes.decisions).map(([association_id, decision]) => ({ association_id, decision })),
      ], edits,
    } };
    try { sessionStorage.setItem(STAGE_KEY, JSON.stringify(command)); setStaged(command); setError(""); }
    catch { setError("Could not retain this staged selection in the tab. Nothing was added."); }
  };
  const reviewLatest = async () => {
    setBusy(true);
    try {
      const [, proposals] = await Promise.all([
        current.refetch({ throwOnError: true }),
        Promise.all(draft.proposals.map(p => membershipApi.proposal(p.proposal_id))),
      ]);
      assembly.persistUpdate(d => ({ ...d, proposals: d.proposals.map(p => proposals.find(latest => latest.proposal_id === p.proposal_id) ?? p) }));
      sessionStorage.removeItem(STAGE_KEY); sessionStorage.removeItem(REQUEST_KEY); setStaged(null); setPending(null); setConflict(false); setRejected(false); setError("");
      window.dispatchEvent(new Event(ASSEMBLY_STORAGE_EVENT));
      setMessage("Latest membership and selected package proposals loaded. Review their current members and your retained choices before staging again.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not refresh membership"); }
    finally { setBusy(false); }
  };
  /** Release a confirmed rejection without discarding the owner's editable choices. */
  const reviseRejected = () => {
    try {
      sessionStorage.removeItem(STAGE_KEY); sessionStorage.removeItem(REQUEST_KEY);
      setStaged(null); setPending(null); setRejected(false); setConflict(false); setError("");
      window.dispatchEvent(new Event(ASSEMBLY_STORAGE_EVENT));
      setMessage("The rejected request was released. Your choices remain editable; correct them and stage again.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not release the rejected request"); }
  };
  const reassign = async (packageId: string, revision: number) => {
    if (!current.data || !reassignTo || locked) return;
    setBusy(true); setError("");
    try {
      const other = await membershipApi.membership(reassignTo);
      await execute({ kind: "reassign", packageId, body: {
        request_key: crypto.randomUUID(), source_container_id: draft.target, target_container_id: reassignTo,
        expected_source_revision: current.data.membership_revision, expected_target_revision: other.membership_revision, expected_package_revision: revision,
      } });
    } catch (e) { setError(e instanceof Error ? e.message : "Could not read target revision"); }
    finally { setBusy(false); }
  };
  const filtered = (current.data?.entries ?? []).filter(e => `${e.source.source_locator} ${e.container_relative_path ?? ""}`.toLowerCase().includes(memberFilter.toLowerCase()));
  const choices = (candidates.data ?? []).filter(p => !inspectedContainer || p.container_id === inspectedContainer);
  return <div className="studio-assembly" aria-label="Organize selection">
    <h3>Organize selection</h3>
    <p className="studio-muted">Choose what belongs together. Folder selection does not create a container.</p>
    <fieldset disabled={locked} className="studio-assembly__target">
      <label>Target container<select value={draft.target} onChange={e => update(d => ({ ...d, target: e.target.value }))}>
        <option value="">Choose a container</option>
        {draft.target && !targetChoices.some(c => c.unit_id === draft.target) && <option value={draft.target}>{draft.target}</option>}
        {targetChoices.map(c => <option key={c.unit_id} value={c.unit_id}>{containerLabel(c)}</option>)}
      </select></label>
      <label>New container name<input value={label} maxLength={512} onChange={e => setLabel(e.target.value)} /></label>
      <button className="pw-button" type="button" disabled={!label.trim()} onClick={() => void execute({ kind: "create", body: { request_key: crypto.randomUUID(), label: label.trim() } })}>Create empty container</button>
    </fieldset>
    {containers.error && <p role="alert" className="studio-error">{containers.error.message}</p>}
    {draft.target && current.isPending && <p role="status">Reading the container's packages and files…</p>}
    {current.error && <p role="alert" className="studio-error">{current.error.message}</p>}
    {assembly.error && <p role="alert" className="studio-error">{assembly.error}</p>}
    {assembly.storageError && <p role="alert" className="studio-error">{assembly.storageError}</p>}
    {assembly.busy && <p role="status">Reading the complete selection scope…</p>}
    {assembly.notice && <p role="status" className="studio-muted">{assembly.notice}</p>}

    <section aria-label="Pending selection">
      <h4>Pending files ({draft.sources.length})</h4>
      <p className="studio-muted">Included files with the same group name become one package. Blank group keeps a supporting file. New groups have no guessed parser.</p>
      <fieldset disabled={locked}>
        {draft.sources.slice(0, pendingLimit).map(s => <div key={s.key} className="studio-assembly__member">
          <strong title={s.path}>{s.path.split("/").at(-1)}</strong><small className="studio-mono">{s.root}/{s.path}</small>
          <label>Membership<select aria-label={`Membership for ${s.path}`} value={s.decision} onChange={e => update(d => ({ ...d, sources: d.sources.map(x => x.key === s.key ? { ...x, decision: e.target.value as "include" | "exclude" } : x) }))}>
            <option value="include">Include</option><option value="exclude">Leave out</option>
          </select></label>
          <label>Package group<input aria-label={`Package group for ${s.path}`} disabled={s.decision === "exclude"} placeholder="Supporting file" value={s.group} onChange={e => update(d => ({ ...d, sources: d.sources.map(x => x.key === s.key ? { ...x, group: e.target.value } : x) }))} /></label>
          <button className="studio-link" type="button" onClick={() => update(d => ({ ...d, sources: d.sources.filter(x => x.key !== s.key) }))}>Remove from pending selection</button>
        </div>)}
        {draft.sources.length > pendingLimit && <button type="button" className="pw-button" onClick={() => setPendingLimit(n => n + 100)}>Show 100 more pending files ({draft.sources.length - pendingLimit} remaining)</button>}
        {!!draft.sources.length && <button type="button" className="studio-link" disabled={assembly.busy} onClick={() => update(d => ({ ...d, sources: [], folders: [] }))}>Clear pending file selection</button>}
      </fieldset>
    </section>

    <details className="studio-assembly__proposals"><summary>Packages the detectors found ({choices.length})</summary>
      {candidates.error && <p role="alert">{candidates.error.message}</p>}
      {choices.map(p => <label key={p.unit_id}><input type="checkbox" disabled={locked} checked={draft.proposals.some(s => s.proposal_id === p.unit_id)} onChange={() => void assembly.toggleProposal(p.unit_id)} />{p.group_key} <small>{p.kind}</small></label>)}
    </details>
    {!!draft.proposals.length && <section aria-label="Packages waiting to be added"><h4>Packages waiting to be added ({draft.proposals.length})</h4>
      {draft.proposals.map(p => <div key={p.proposal_id} className="studio-assembly__member">
        <strong>{p.package.group_key}</strong><small>{p.package.member_count} proposed members</small>
        {p.owner_container_id && p.owner_container_id !== draft.target && <p className="studio-note">Already in container {p.owner_container_id}. Move it from that container instead of adding it again.</p>}
        <button className="studio-link" type="button" disabled={locked} onClick={() => void assembly.toggleProposal(p.proposal_id)}>Remove waiting package</button>
      </div>)}
    </section>}

    {current.data && <>
      <section aria-label="Packages in this container"><h4>Packages in this container · revision {current.data.membership_revision}</h4>
        {current.data.packages.map(p => <div key={p.package_id} className="studio-assembly__member">
          <strong>{p.label || p.package_id}</strong><small>Package revision {p.package_revision}</small>
          <label><input type="checkbox" disabled={locked} checked={changes.removed.includes(p.package_id)} onChange={e => change(c => ({ ...c, removed: e.target.checked ? [...c.removed, p.package_id] : c.removed.filter(id => id !== p.package_id) }))} />Remove this package from the container when saved</label>
          <button type="button" className="pw-button" disabled={locked || !reassignTo || reassignTo === draft.target || pendingCount > 0} onClick={() => void reassign(p.package_id, p.package_revision)}>Move package</button>
        </div>)}
        {!!current.data.packages.length && <label>Move to container<select disabled={locked} value={reassignTo} onChange={e => setReassignTo(e.target.value)}>
          <option value="">Choose another container</option>{targetChoices.filter(c => c.unit_id !== draft.target).map(c => <option value={c.unit_id} key={c.unit_id}>{containerLabel(c)}</option>)}
        </select><small>Moving a package changes only which container holds it; no files move. Save or undo waiting changes first.</small></label>}
      </section>
      <section aria-label="Files in this container">
        <h4>Files in this container ({current.data.entries.length})</h4>
        <input type="search" aria-label="Filter files in this container" placeholder="Filter files in this container" value={memberFilter} onChange={e => { setMemberFilter(e.target.value); setMemberLimit(100); }} />
        <fieldset disabled={locked}>{filtered.slice(0, memberLimit).map(e => <div key={e.association_id} className="studio-assembly__member">
          <small className="studio-mono">{e.source.source_locator}</small>
          <small>{e.package_id ? current.data.packages.find(p => p.package_id === e.package_id)?.label || e.package_id : "Supporting file"} · {e.source.version_state.replaceAll("_", " ")}</small>
          <label>Membership<select aria-label={`Membership for ${e.source.source_locator}`} value={changes.decisions[e.association_id] ?? e.decision} onChange={event => change(c => ({ ...c, decisions: { ...c.decisions, [e.association_id]: event.target.value as "include" | "exclude" } }))}>
            <option value="include">Include</option><option value="exclude">Leave out</option>
          </select></label>
          <label>Planned relative destination<input aria-label={`Planned path for ${e.source.source_locator}`} value={changes.paths[e.association_id] ?? e.container_relative_path ?? ""} placeholder="Original relative path" onChange={event => change(c => ({ ...c, paths: { ...c.paths, [e.association_id]: event.target.value } }))} /></label>
          {(() => { const problem = fileRenameProblem(changes.paths[e.association_id], sourceFileName(e.container_relative_path, e.source.source_locator)); return problem && <small className="studio-error" role="alert">{problem}</small>; })()}
        </div>)}</fieldset>
        {filtered.length > memberLimit && <button type="button" className="pw-button" onClick={() => setMemberLimit(n => n + 100)}>Show 100 more files ({filtered.length - memberLimit} remaining)</button>}
      </section>
      {!!current.data.findings.length && <details><summary>Membership findings ({current.data.findings.length})</summary>{current.data.findings.map((f,i) => <p key={i}>{f.message || f.code}</p>)}</details>}
    </>}

    <footer className="studio-assembly__save">
      {message && <p role="status">{message}</p>}
      {error && <p role="alert" className="studio-error">{error}</p>}
      {pending && <div className="studio-note"><p>{conflict ? "Membership or a proposal changed. Pending choices are preserved." : rejected ? "The server refused this request. Change the retained choices before trying again." : "A command is awaiting a confirmed result. Retry the identical request before issuing another."}</p>
        {!conflict && !rejected && <button type="button" className="pw-button" disabled={busy} onClick={() => void execute(pending)}>Retry exact request</button>}
        {rejected && <button type="button" className="pw-button" disabled={busy} onClick={reviseRejected}>Revise rejected selection</button>}
        {conflict && <button type="button" className="pw-button" disabled={busy} onClick={() => void reviewLatest()}>Refresh membership and proposals for review</button>}
        {conflict && <button type="button" className="pw-button" disabled={busy} onClick={reviseRejected}>Revise retained choices without refresh</button>}
      </div>}
      {staged && !pending && <div className="studio-note" role="status">
        <p>Selection staged for review. Adding it saves the container's packages; no files are copied or moved.</p>
        <button type="button" className="pw-button pw-primary" disabled={busy} onClick={() => void execute(staged)}>Add to container</button>
        <button type="button" className="pw-button" disabled={busy} onClick={() => { sessionStorage.removeItem(STAGE_KEY); setStaged(null); }}>Revise staged selection</button>
      </div>}
      <button type="button" className="pw-button pw-primary" disabled={locked || assembly.busy || !current.data || pendingCount === 0 || current.isFetching || renamesAFile} onClick={stage}>Stage selection</button>
      <button type="button" className="pw-button" disabled={locked || assembly.busy || pendingCount === 0} onClick={() => update(d => ({ ...d, sources: [], proposals: [], folders: [], changes: { ...d.changes, [d.target]: blankChanges() } }))}>Undo pending choices</button>
      <small>Waiting choices are kept in this tab. Adding to the container saves its packages and planned paths. Moving files is a separate, later step.</small>
    </footer>
  </div>;
}

