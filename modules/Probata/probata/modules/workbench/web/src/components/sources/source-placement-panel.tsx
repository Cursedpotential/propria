import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError, uploadProfferSource } from "@/lib/api-client";
import { placementCall as sharedPlacementCall, receiptProof, SOURCE_CATEGORIES, type PlacementAdmission, type PlacementMember, type PlacementOperation, type PlacementReceipt, type PlacementUnit, type SourceCategory } from "@/lib/placement-client";
import type { MatterMode, ProfferUploadResponse } from "@/lib/shared/types";

export interface PlacementSelection { receipt: PlacementReceipt; members: PlacementAdmission["members"] }
export interface UploadedLanding { receipt: ProfferUploadResponse; name: string; selectionId: string }
const CONTEXT_KEY = "sources-placement-context-v1";

/** Read navigation context only; never reconstruct catalog authority from browser storage.
 * Inputs: saved unit/operation IDs. Output: IDs or empty context. Effects: browser read.
 * Choose on mount, then re-read all units, operations and receipts from the backend.
 */
function rememberedContext(): { unit: string; operation: string } {
  try { return JSON.parse(localStorage.getItem(CONTEXT_KEY) ?? "null") ?? { unit: "", operation: "" }; }
  catch { return { unit: "", operation: "" }; }
}

/** Prepare and verify ordinary source units through the shared placement service.
 * Inputs: optional upload landing receipt and admission callback. Output: catalog editor,
 * exact plan/recovery/receipt and selected processing pins. Effects: explicit shared HTTP calls;
 * choose for Sources preparation without case scope; originals are never renamed locally.
 */
export function SourcePlacementPanel({ landing, mode, onSelection }: { landing: UploadedLanding | null; mode: MatterMode; onSelection: (value: PlacementSelection | null) => void }) {
  /** Forward selected operating policy without adding case scope; output: one shared backend call. */
  function placementCall<T>(path: string, method = "GET", body?: unknown): Promise<T> {
    return sharedPlacementCall<T>(path, method, body, mode);
  }
  const [initial] = useState(rememberedContext);
  const [unitId, setUnitId] = useState(() => new URLSearchParams(location.search).get("unit") ?? initial.unit);
  const [operationId, setOperationId] = useState(() => new URLSearchParams(location.search).get("operation") ?? initial.operation);
  const [unit, setUnit] = useState<PlacementUnit | null>(null);
  const [operation, setOperation] = useState<PlacementOperation | null>(null);
  const [receipt, setReceipt] = useState<PlacementReceipt | null>(null);
  const [boundary, setBoundary] = useState<PlacementUnit["boundary"]>("independent_source");
  const [category, setCategory] = useState<SourceCategory>("documents");
  const [format, setFormat] = useState("");
  const [membersText, setMembersText] = useState("[]");
  const [contentVersion, setContentVersion] = useState("");
  const [decision, setDecision] = useState("");
  const [selectedMembers, setSelectedMembers] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  /** Reflect a freshly read catalog unit in editable controls; inputs: unit; output: UI; effects: state only. */
  function reflect(value: PlacementUnit) {
    setUnit(value); setUnitId(value.unit_id); setBoundary(value.boundary); setCategory(value.category);
    setFormat(value.package_format ?? ""); setMembersText(JSON.stringify(value.members, null, 2)); setContentVersion(value.content_version);
  }

  /** Keep selection proof absent until a fresh backend admission succeeds; inputs: action; effects: shared HTTP. */
  async function act(work: () => Promise<void>) {
    setBusy(true); setError(null); onSelection(null);
    try { await work(); }
    catch (failure) {
      setError(failure instanceof Error ? failure.message : "Placement dependency is unavailable; preserve this unit and operation, then retry.");
      if (failure instanceof ApiError && failure.status === 409) setNotice("A catalog or identity conflict remains unresolved. Reload the current unit and compare exact members, identity and destinations before editing or retrying.");
    } finally { setBusy(false); }
  }

  /** Refresh exact selected backend records after reload or recovery; no copy or relocation occurs. */
  async function refresh() {
    if (unitId) reflect(await placementCall<PlacementUnit>(`/units/${encodeURIComponent(unitId)}`));
    if (operationId) {
      const value = await placementCall<PlacementOperation>(`/operations/${encodeURIComponent(operationId)}`);
      if (unitId && value.plan.unit.unit_id !== unitId) throw new Error("This operation belongs to a different catalog unit. Compare its identity and load that unit before recovery or processing.");
      setOperation(value);
      if (value.receipt_id) {
        const proof = await placementCall<PlacementReceipt>(`/receipts/${encodeURIComponent(value.receipt_id)}`);
        setReceipt(proof); setSelectedMembers(proof.members.filter((member) => member.verified).map((member) => member.member_id));
      }
    }
  }

  useEffect(() => {
    try { localStorage.setItem(CONTEXT_KEY, JSON.stringify({ unit: unitId, operation: operationId })); }
    catch { /* Backend records remain authoritative when browser context storage is unavailable. */ }
  }, [unitId, operationId]);
  useEffect(() => {
    if (initial.unit || initial.operation || new URLSearchParams(location.search).has("unit")) void Promise.resolve().then(() => act(refresh));
    // Mount re-read uses persisted identifiers only; refreshed records never come from local storage.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (!landing) return;
    let active = true;
    queueMicrotask(() => {
    if (!active) return;
    setUnit(null); setOperation(null); setReceipt(null); setSelectedMembers([]); onSelection(null);
    setUnitId(""); setOperationId(""); setContentVersion(landing.receipt.sha256);
    setMembersText(JSON.stringify([{
      member_id: `member-${landing.selectionId}`, native_path: landing.name, required: true,
      sha256: landing.receipt.sha256, bytes: landing.receipt.byte_length,
      source: { provider: "upload", bucket: "", key: landing.receipt.sha256, version_id: landing.receipt.sha256 },
      acquisition_provenance: { kind: "new-upload", acquisition_id: landing.receipt.acquisition_id, acquisition_ref: landing.receipt.acquisition_ref, validation_ref: landing.receipt.validation_ref },
    }], null, 2));
    setNotice("Upload retained in the landing store. Review its boundary, category and exact native members, then register and place it. Processing has not started.");
    });
    return () => { active = false; };
  }, [landing, onSelection]);

  /** Parse explicit native member pins; inputs: editor JSON; output: bounded set; effects: none. */
  function editedMembers(): PlacementMember[] {
    const value: unknown = JSON.parse(membersText);
    if (!Array.isArray(value) || !value.length) throw new Error("Associate at least one exact native member; a folder listing is insufficient.");
    return value as PlacementMember[];
  }

  /** Upload and associate one missing native companion without resetting the selected unit or operation.
   * Input: explicit local file. Output: editable exact member pin and signed acquisition proof.
   * Effects: landing upload only; preserve original and save CAS explicitly before a new plan.
   */
  async function associateCompanion(file: File) {
    const uploaded = await uploadProfferSource(file, mode);
    if (!uploaded.acquisition_id || !uploaded.validation_ref) throw new Error("Companion upload lacks server-issued proof; association remains incomplete.");
    const members = editedMembers();
    members.push({ member_id: `member-${crypto.randomUUID()}`, native_path: file.name, required: true,
      sha256: uploaded.sha256, bytes: uploaded.byte_length,
      source: { provider: "upload", bucket: "", key: uploaded.sha256, version_id: uploaded.sha256 },
      acquisition_provenance: { kind: "new-upload", acquisition_id: uploaded.acquisition_id, acquisition_ref: uploaded.acquisition_ref, validation_ref: uploaded.validation_ref },
    });
    setMembersText(JSON.stringify(members, null, 2)); setBoundary("atomic_package");
    setNotice("Companion retained and associated in the editor. Confirm its native relative path and required status, record decision provenance, and save. Existing operation pins stay unchanged; resume it only for the same pins, or create a new plan after membership changes.");
  }

  /** Register a server-proven acquisition or CAS-edit an existing catalog unit; no movement occurs. */
  async function save() {
    if (!decision.trim()) throw new Error("Record the decision provenance/reason before saving catalog facts.");
    const members = editedMembers();
    if (unit) {
      reflect(await placementCall<PlacementUnit>(`/units/${encodeURIComponent(unit.unit_id)}`, "PATCH", {
        unit_id: unit.unit_id, expected_revision: unit.revision, expected_member_revision: unit.member_revision,
        boundary, category, package_format: format, decision_ref: decision,
        ...(JSON.stringify(members) === JSON.stringify(unit.members) && contentVersion === unit.content_version ? {} : { members, content_version: contentVersion }),
      }));
    } else {
      if (!landing?.receipt.acquisition_id || !landing.receipt.validation_ref) throw new Error("This landing receipt lacks server-issued acquisition proof. Recheck upload service status; do not invent a legacy identity.");
      const id = unitId || crypto.randomUUID();
      reflect(await placementCall<PlacementUnit>("/units", "POST", {
        unit_id: id, unit_slug: id, identity_ref: `acquisition:${landing.receipt.acquisition_id}`,
        identity_provenance: { kind: "new-upload", acquisition_id: landing.receipt.acquisition_id, acquisition_ref: landing.receipt.acquisition_ref, validation_ref: landing.receipt.validation_ref },
        content_version: contentVersion, member_revision: 1, revision: 1, boundary, category,
        package_format: format, decision_ref: decision, members,
      }));
    }
    setReceipt(null); setNotice("Catalog facts saved. Category correction does not relocate a final source. Review a new placement/retain plan for the current revisions.");
  }

  /** Journal a deterministic plan for this exact catalog revision; choose before any execute. */
  async function plan() {
    if (!unit) throw new Error("Load or register a catalog unit first.");
    const id = operationId || crypto.randomUUID(); setOperationId(id);
    const value = await placementCall<PlacementOperation>("/plans", "POST", {
      operation_id: id, unit_id: unit.unit_id, content_version: unit.content_version,
      member_revision: unit.member_revision, expected_revision: unit.revision,
    });
    setOperation(value); setNotice("Plan recorded. Review every exact member destination before executing. Existing final homes use retain verification.");
  }

  /** Execute or reconcile the recorded operation; inputs: action; output: fresh status and receipt; effects: placement. */
  async function execute(action: "execute" | "recover") {
    if (!operationId) throw new Error("Create or load an operation first.");
    setOperation(await placementCall<PlacementOperation>(`/operations/${encodeURIComponent(operationId)}/${action}`, "POST"));
    await refresh();
  }

  /** Revalidate selected completed members and expose only backend-admitted processing pins. */
  async function selectProcessing() {
    if (!receipt || !selectedMembers.length) throw new Error("Read a completed receipt and select exact members first.");
    const admitted = await placementCall<PlacementAdmission>("/admission", "POST", receiptProof(receipt, selectedMembers));
    onSelection({ receipt: admitted.receipt, members: admitted.members });
    setNotice("The backend verified the selected member pins. Use the separate Process action to explicitly start application processing in place.");
  }

  return <details id="source-placement" className="max-h-[65vh] overflow-auto border-b bg-card px-3 py-2 text-xs" open={!!landing || !!unitId || !!error}>
    <summary className="cursor-pointer font-medium">Source boundary, category and permanent placement</summary>
    <p className="my-2 text-muted-foreground">Preparation needs no case selection. Load the existing catalog identity, or register this retained upload. Exact required companions stay together; arbitrary folder listings cannot prove a package.</p>
    <div className="flex flex-wrap items-end gap-2">
      <label>Catalog unit ID<input className="block rounded border bg-background p-1" value={unitId} onChange={(e) => { setUnitId(e.target.value); setUnit(null); setReceipt(null); onSelection(null); }} /></label>
      <label>Operation ID<input className="block rounded border bg-background p-1" value={operationId} onChange={(e) => { setOperationId(e.target.value); setOperation(null); setReceipt(null); onSelection(null); }} /></label>
      <Button size="sm" variant="outline" disabled={busy} onClick={() => void act(refresh)}>Load / recheck service and proof</Button>
    </div>
    {landing && <p className="my-2 break-all">Landing: {landing.name} · {landing.receipt.byte_length} bytes · {landing.receipt.acquisition_ref} · SHA-256 {landing.receipt.sha256}</p>}
    {unit && <p className="my-2 break-all">Identity: {unit.identity_ref} · Catalog revision {unit.revision} · Member revision {unit.member_revision} · Verified identity: {unit.identity_verified ? "yes" : "unresolved"}</p>}
    <div className="my-2 flex flex-wrap gap-3">
      <label>Source boundary<select className="ml-2 rounded border bg-background p-1" value={boundary} onChange={(e) => setBoundary(e.target.value as PlacementUnit["boundary"])}><option value="independent_source">Independent source</option><option value="atomic_package">Atomic package / export</option></select></label>
      <label>Category<select className="ml-2 rounded border bg-background p-1" value={category} onChange={(e) => setCategory(e.target.value as SourceCategory)}>{SOURCE_CATEGORIES.map((name) => <option key={name} value={name}>{name}</option>)}</select></label>
      <label>Package format<input className="ml-2 rounded border bg-background p-1" value={format} onChange={(e) => setFormat(e.target.value)} /></label>
      <label>Content version<input className="ml-2 rounded border bg-background p-1" value={contentVersion} onChange={(e) => setContentVersion(e.target.value)} /></label>
    </div>
    <label className="block">Exact native member pins — locate a missing member in the file search, upload it separately if needed, then associate its exact location/hash/version here. Required native paths cannot be silently removed or waived.
      <textarea aria-label="Exact native member pins" rows={5} className="my-1 block w-full rounded border bg-background p-2 font-mono text-[11px]" value={membersText} onChange={(e) => setMembersText(e.target.value)} />
    </label>
    <label className="my-2 block">Upload and associate a missing native companion (preserves this unit / operation)<input type="file" className="ml-2" disabled={busy} onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ""; if (file) void act(() => associateCompanion(file)); }} /></label>
    <label className="block">Decision provenance / reason<input className="my-1 block w-full rounded border bg-background p-1" value={decision} onChange={(e) => setDecision(e.target.value)} /></label>
    <div className="my-2 flex flex-wrap gap-2">
      <Button size="sm" variant="outline" disabled={busy} onClick={() => void act(save)}>{unit ? "Save catalog edits" : "Register retained upload"}</Button>
      <Button size="sm" variant="outline" disabled={busy || !unit} onClick={() => void act(plan)}>Review placement / verify existing home</Button>
      <Button size="sm" variant="outline" disabled={busy || !operation} onClick={() => void act(() => execute("execute"))}>Execute reviewed plan</Button>
      <Button size="sm" variant="outline" disabled={busy || !operationId} onClick={() => void act(() => execute("recover"))}>Resume same operation / reconcile</Button>
      <Button size="sm" variant="ghost" disabled={busy} onClick={() => { setOperationId(""); setOperation(null); setReceipt(null); onSelection(null); }}>Prepare a new plan after catalog edits</Button>
    </div>
    {operation && <div className="my-2 rounded border p-2">
      <p>Operation {operation.plan.operation_id} · {operation.state} · Attempts {operation.attempts} · Fingerprint {operation.plan.fingerprint}</p>
      {operation.blocker && <p role="alert" className="my-1 text-destructive">{operation.blocker.code}: {operation.blocker.message} · Resolution: {operation.blocker.action}. Compare the exact member pins below, edit catalog facts above, or recheck/resume this operation.</p>}
      <table className="my-2 w-full text-left"><thead><tr><th>Native member</th><th>Required</th><th>Exact input</th><th>Destination / compare collision</th><th>Readback</th></tr></thead><tbody>{operation.plan.members.map((row) => <tr key={row.member.member_id} className="border-t"><td>{row.member.native_path}<br />{row.member.member_id}</td><td>{row.member.required ? "required" : "optional"}</td><td className="break-all">{JSON.stringify(row.member.source)}<br />{row.member.sha256} · {row.member.bytes} bytes</td><td className="break-all">{JSON.stringify(row.destination)}<br />{row.retain ? "Retain / verify" : "Add-only placement"}</td><td>{operation.members?.find((m) => m.member_id === row.member.member_id)?.verified ? "verified" : "incomplete"}</td></tr>)}</tbody></table>
      <details><summary>Exact operation / collision and dependency details</summary><pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(operation, null, 2)}</pre></details>
    </div>}
    {receipt && <div className="my-2 rounded border p-2"><p className="break-all">Completed placement receipt {receipt.receipt_id} · Content {receipt.content_version} · Membership {receipt.member_revision}</p>
      {receipt.members.map((member) => <label key={member.member_id} className="my-1 block"><input type="checkbox" checked={selectedMembers.includes(member.member_id)} onChange={(e) => { onSelection(null); setSelectedMembers((current) => e.target.checked ? [...current, member.member_id] : current.filter((id) => id !== member.member_id)); }} /> {unit?.members.find((m) => m.member_id === member.member_id)?.native_path ?? member.member_id} · {JSON.stringify(member.location)}</label>)}
      <Button size="sm" variant="outline" disabled={busy || !selectedMembers.length} onClick={() => void act(selectProcessing)}>Verify selected members for Process</Button>
    </div>}
    {busy && <p role="status">Checking shared catalog / placement service…</p>}
    {notice && <p role="status" className="my-2">{notice}</p>}
    {error && <p role="alert" className="my-2 text-destructive">{error} Keep this unit and operation selected; use recheck, catalog/member editing, or same-operation resume above.</p>}
  </details>;
}
