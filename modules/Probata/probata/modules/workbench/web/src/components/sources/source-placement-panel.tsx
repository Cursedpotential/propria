import { useEffect, useRef, useState } from "react";
import { UnitWorkspacePanel } from "./unit-workspace-panel";
import { Button } from "@/components/ui/button";
import { ApiError, uploadProfferSource } from "@/lib/api-client";
import { placementCall as sharedPlacementCall, receiptProof, SOURCE_CATEGORIES, type PlacementAdmission, type PlacementMember, type PlacementOperation, type PlacementReceipt, type PlacementUnit, type SourceCategory } from "@/lib/placement-client";
import type { MatterMode, ProfferUploadResponse } from "@/lib/shared/types";
import { associateMissingMember, compareExactMemberPins, createExtraCompanion, exactLocationKey, hasReceivedExactInputPin, mergePlacementSearchContext, parsePlacementBlocker, type CompanionUploadPin } from "@/lib/placement-preparation";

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

/** Advance the local request generation so older asynchronous reads cannot update current context.
 * Input: mutable generation counter. Output: new counter. Effects: invalidates prior panel requests.
 */
function invalidatePlacementRequests(generation: { current: number }): number {
  generation.current += 1;
  return generation.current;
}

/** Prepare and verify ordinary source units through the shared placement service.
 * Inputs: optional upload landing receipt and admission callback. Output: catalog editor,
 * exact plan/recovery/receipt and selected processing pins. Effects: explicit shared HTTP calls;
 * choose for Sources preparation without case scope; originals are never renamed locally.
 */
export function SourcePlacementPanel({ landing, mode, onSelection, contextSearch, onContextChange }: { landing: UploadedLanding | null; mode: MatterMode; onSelection: (value: PlacementSelection | null) => void; contextSearch?: string; onContextChange?: (search: string) => void }) {
  /** Preserve all Sources query parameters while publishing placement references through the parent router. */
  function publishContext(nextUnitId = unitId, nextOperationId = operationId) {
    onContextChange?.(mergePlacementSearchContext(contextSearch ?? location.search, nextUnitId, nextOperationId));
  }
  /** Forward selected operating policy without adding case scope; output: one shared backend call. */
  function placementCall<T>(path: string, method = "GET", body?: unknown): Promise<T> {
    return sharedPlacementCall<T>(path, method, body, mode);
  }
  /** Stop browser write actions in DEV before upload, catalog mutation or placement submission. */
  function assertWritesEnabled() {
    if (mode === "DEV") throw new Error("Placement and upload writes are disabled in DEV mode. Switch to LIVE for an authorized write.");
  }
  /** Invalidate admission and placement freshness after any local catalog edit. */
  function markResolutionChanged() {
    invalidatePlacementRequests(requestGeneration);
    setBusy(false);
    setStatusFresh(false);
    onSelection(null);
  }
  const [initial] = useState(() => landing ? { unit: "", operation: "" } : rememberedContext());
  const requestGeneration = useRef(0);
  const contextInitialized = useRef(false);
  const [unitId, setUnitId] = useState(() => landing ? "" : new URLSearchParams(location.search).get("unit") ?? initial.unit);
  const [operationId, setOperationId] = useState(() => landing ? "" : new URLSearchParams(location.search).get("operation") ?? initial.operation);
  const [unit, setUnit] = useState<PlacementUnit | null>(null);
  const [operation, setOperation] = useState<PlacementOperation | null>(null);
  const [receipt, setReceipt] = useState<PlacementReceipt | null>(null);
  const [boundary, setBoundary] = useState<PlacementUnit["boundary"]>("independent");
  const [category, setCategory] = useState<SourceCategory>("documents");
  const [format, setFormat] = useState("");
  const [membersText, setMembersText] = useState("[]");
  const [contentVersion, setContentVersion] = useState("");
  const [decision, setDecision] = useState("");
  const [selectedMembers, setSelectedMembers] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [blocker, setBlocker] = useState<ReturnType<typeof parsePlacementBlocker>>(null);
  const [statusFresh, setStatusFresh] = useState(false);
  const [associationTarget, setAssociationTarget] = useState("");
  const [explicitExtraIds, setExplicitExtraIds] = useState<string[]>([]);
  const [membersEditorOpen, setMembersEditorOpen] = useState(false);
  const [comparisonOpen, setComparisonOpen] = useState(false);

  /** Reflect a freshly read catalog unit in editable controls; inputs: unit; output: UI; effects: state only. */
  function reflect(value: PlacementUnit) {
    setUnit(value); setUnitId(value.unit_id); setBoundary(value.boundary); setCategory(value.category);
    setFormat(value.package_format ?? ""); setMembersText(JSON.stringify(value.members, null, 2)); setContentVersion(value.content_version);
  }

  /** Keep selection proof absent until a fresh backend admission succeeds; inputs: action; effects: shared HTTP. */
  async function act(work: () => Promise<void>, confirmsCurrentStatus = false) {
    const generation = ++requestGeneration.current;
    setBusy(true); setError(null); setBlocker(null); setStatusFresh(false); onSelection(null);
    try {
      await work();
      if (generation === requestGeneration.current && confirmsCurrentStatus) setStatusFresh(true);
    } catch (failure) {
      if (generation !== requestGeneration.current) return;
      setError(failure instanceof Error ? failure.message : "Placement dependency is unavailable; preserve this unit and operation, then retry.");
      const detail = failure instanceof ApiError ? parsePlacementBlocker(failure.body) : null;
      setBlocker(detail);
      if (detail) setNotice("The shared service returned a placement blocker. Resolve the identified source, member or destination, then refresh backend proof.");
      else if (failure instanceof ApiError && failure.status === 409) setNotice("A catalog or identity conflict remains unresolved. Reload the current unit and compare exact members, identity and destinations before editing or retrying.");
    } finally { if (generation === requestGeneration.current) setBusy(false); }
  }

  /** Refresh exact selected backend records after reload or recovery; no copy or relocation occurs. */
  async function refresh(requestedUnitId = unitId, requestedOperationId = operationId): Promise<{ unitId: string; operationId: string } | null> {
    const generation = requestGeneration.current;
    let freshUnit: PlacementUnit | null = null;
    let freshOperation: PlacementOperation | null = null;
    let freshReceipt: PlacementReceipt | null = null;
    if (requestedUnitId) freshUnit = await placementCall<PlacementUnit>(`/units/${encodeURIComponent(requestedUnitId)}`);
    if (requestedOperationId) {
      const value = await placementCall<PlacementOperation>(`/operations/${encodeURIComponent(requestedOperationId)}`);
      if (requestedUnitId && value.plan.unit.unit_id !== requestedUnitId) throw new Error("This operation belongs to a different catalog unit. Compare its identity and load that unit before recovery or processing.");
      freshOperation = value;
      if (value.receipt_id) {
        const proof = await placementCall<PlacementReceipt>(`/receipts/${encodeURIComponent(value.receipt_id)}`);
        if (proof.operation_id !== requestedOperationId || proof.unit_id !== value.plan.unit.unit_id || proof.fingerprint !== value.plan.fingerprint) throw new Error("The returned receipt does not match the selected operation, unit and exact plan. Keep processing blocked and compare the backend records.");
        freshReceipt = proof;
      }
      freshUnit ??= value.plan.unit;
    }
    if (generation !== requestGeneration.current) return null;
    if (freshUnit) reflect(freshUnit);
    setOperation(freshOperation); setBlocker(freshOperation?.blocker ?? null); setReceipt(freshReceipt);
    setSelectedMembers(freshReceipt?.members.filter((member) => member.verified).map((member) => member.member_id) ?? []);
    return { unitId: freshUnit?.unit_id ?? requestedUnitId, operationId: requestedOperationId };
  }

  /** Load the selected records, then publish their IDs through the owner router without losing other search keys. */
  async function loadAndPublishContext() {
    const context = await refresh();
    if (context) publishContext(context.unitId, context.operationId);
  }

  useEffect(() => {
    try { localStorage.setItem(CONTEXT_KEY, JSON.stringify({ unit: unitId, operation: operationId })); }
    catch { /* Backend records remain authoritative when browser context storage is unavailable. */ }
  }, [unitId, operationId]);
  useEffect(() => {
    if (contextSearch === undefined) return;
    if (!contextInitialized.current) { contextInitialized.current = true; return; }
    const query = new URLSearchParams(contextSearch);
    const nextUnitId = query.get("unit") ?? "";
    const nextOperationId = query.get("operation") ?? "";
    if (nextUnitId === unitId && nextOperationId === operationId) return;
    invalidatePlacementRequests(requestGeneration);
    setBusy(false);
    queueMicrotask(() => {
      setUnitId(nextUnitId); setOperationId(nextOperationId); setUnit(null); setOperation(null);
      setReceipt(null); setSelectedMembers([]); setStatusFresh(false); setBlocker(null); onSelection(null);
      if (nextUnitId || nextOperationId) void act(async () => { await refresh(nextUnitId, nextOperationId); }, true);
    });
    // The external router search string is the trigger; refresh uses the matching IDs captured above.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contextSearch]);
  useEffect(() => {
    if (landing) return;
    const query = new URLSearchParams(contextSearch ?? location.search);
    const requestedUnitId = query.get("unit") ?? initial.unit;
    const requestedOperationId = query.get("operation") ?? initial.operation;
    if (requestedUnitId || requestedOperationId) void Promise.resolve().then(() => act(async () => { await refresh(requestedUnitId, requestedOperationId); }, true));
    // Mount re-read uses persisted identifiers only; refreshed records never come from local storage.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (!landing) return;
    invalidatePlacementRequests(requestGeneration);
    let active = true;
    queueMicrotask(() => {
    if (!active) return;
    setBusy(false);
    setUnit(null); setOperation(null); setReceipt(null); setSelectedMembers([]); setBlocker(null); setStatusFresh(false); onSelection(null);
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

  /** Detect edits that require an explicit CAS save before the next placement plan. */
  function hasPendingCatalogEdits(): boolean {
    if (!unit) return false;
    try {
      return boundary !== unit.boundary || category !== unit.category || format !== (unit.package_format ?? "") ||
        contentVersion !== unit.content_version || JSON.stringify(editedMembers()) !== JSON.stringify(unit.members);
    } catch { return true; }
  }

  /** Upload and associate one missing native companion without resetting the selected unit or operation.
   * Input: explicit local file. Output: editable exact member pin and signed acquisition proof.
   * Effects: landing upload only; preserve original and save CAS explicitly before a new plan.
   */
  async function associateCompanion(file: File) {
    assertWritesEnabled();
    const generation = requestGeneration.current;
    if (!associationTarget) throw new Error("Choose an existing missing required slot or explicitly choose Add an extra companion before uploading.");
    if (unit && !statusFresh) throw new Error("Refresh this unit and operation before uploading a companion for it.");
    const received = new Set([
      ...(unit?.final_members ?? []).filter((member) => member.verified).map((member) => member.member_id),
      ...(operation?.members ?? []).filter((member) => member.verified).map((member) => member.member_id),
      ...(receipt?.members ?? []).filter((member) => member.verified).map((member) => member.member_id),
    ]);
    if (associationTarget !== "__extra__") {
      const target = unit?.members.find((member) => member.member_id === associationTarget);
      if (!target?.required) throw new Error("Select an existing required native slot before uploading a replacement pin.");
      if (hasReceivedExactInputPin(target)) throw new Error("This required member already has a received exact input pin. Compare it instead of replacing it.");
      if (received.has(target.member_id)) throw new Error("This required member already has a received placement pin. Compare it instead of replacing it.");
    }
    const uploaded = await uploadProfferSource(file, mode);
    if (generation !== requestGeneration.current) return;
    const acquisitionId = uploaded.acquisition_id;
    const acquisitionRef = uploaded.acquisition_ref;
    const validationRef = uploaded.validation_ref;
    if (!acquisitionId || !acquisitionRef || !validationRef) throw new Error("Companion upload lacks server-issued proof; association remains incomplete.");
    const companionPin: CompanionUploadPin = { sha256: uploaded.sha256, byte_length: uploaded.byte_length, acquisition_id: acquisitionId, acquisition_ref: acquisitionRef, validation_ref: validationRef };
    const members = editedMembers();
    const extraMemberId = `member-${crypto.randomUUID()}`;
    const next = associationTarget === "__extra__"
      ? createExtraCompanion(members, extraMemberId, file.name, companionPin)
      : associateMissingMember(members, associationTarget, companionPin, [...received]);
    setMembersText(JSON.stringify(next, null, 2));
    if (associationTarget === "__extra__") { setBoundary("atomic-package"); setExplicitExtraIds((current) => [...current, extraMemberId]); }
    setAssociationTarget("");
    setNotice(associationTarget === "__extra__"
      ? "Extra companion retained as a new member. Confirm its native relative path and required status, record decision provenance, and save explicitly."
      : "Upload associated with the selected existing required slot. Its member ID, native path and required status are preserved; review the pin and explicitly save the catalog edit.");
    setMembersEditorOpen(true);
  }

  /** Register a server-proven acquisition or CAS-edit an existing catalog unit; no movement occurs. */
  async function save() {
    assertWritesEnabled();
    const generation = requestGeneration.current;
    if (!decision.trim()) throw new Error("Record the decision provenance/reason before saving catalog facts.");
    const members = editedMembers();
    if (unit) {
      const unapprovedAdditions = members.filter((member) => !unit.members.some((current) => current.member_id === member.member_id) && !explicitExtraIds.includes(member.member_id));
      if (unapprovedAdditions.length) throw new Error("New members require the explicit Add an extra companion action; upload or append was not implied from an edited member list.");
      const missingRequired = unit.members.filter((member) => member.required && !members.some((candidate) => candidate.member_id === member.member_id));
      if (missingRequired.length) throw new Error(`Required native member slots cannot be removed or waived: ${missingRequired.map((member) => member.native_path).join(", ")}.`);
      const weakenedRequired = unit.members.filter((member) => member.required && members.some((candidate) => candidate.member_id === member.member_id && !candidate.required));
      if (weakenedRequired.length) throw new Error(`Required native member status cannot be waived: ${weakenedRequired.map((member) => member.native_path).join(", ")}.`);
      const saved = await placementCall<PlacementUnit>(`/units/${encodeURIComponent(unit.unit_id)}`, "PATCH", {
        unit_id: unit.unit_id, expected_revision: unit.revision, expected_member_revision: unit.member_revision,
        boundary, category, package_format: format, decision_ref: decision,
        ...(JSON.stringify(members) === JSON.stringify(unit.members) && contentVersion === unit.content_version ? {} : { members, content_version: contentVersion }),
      });
      if (generation !== requestGeneration.current) return;
      reflect(saved);
      publishContext(saved.unit_id, operationId);
      setExplicitExtraIds([]);
    } else {
      if (!landing?.receipt.acquisition_id || !landing.receipt.validation_ref) throw new Error("This landing receipt lacks server-issued acquisition proof. Recheck upload service status; do not invent a legacy identity.");
      const id = unitId || crypto.randomUUID();
      const saved = await placementCall<PlacementUnit>("/units", "POST", {
        unit_id: id, unit_slug: id, identity_ref: `acquisition:${landing.receipt.acquisition_id}`,
        identity_provenance: { kind: "new-upload", acquisition_id: landing.receipt.acquisition_id, acquisition_ref: landing.receipt.acquisition_ref, validation_ref: landing.receipt.validation_ref },
        content_version: contentVersion, member_revision: "1", revision: "1", boundary, category,
        package_format: format, decision_ref: decision, members,
      });
      if (generation !== requestGeneration.current) return;
      reflect(saved);
      publishContext(saved.unit_id, "");
    }
    setReceipt(null); setNotice("Catalog facts saved. Category correction does not relocate a final source. Review a new placement/retain plan for the current revisions.");
  }

  /** Journal a deterministic plan for this exact catalog revision; choose before any execute. */
  async function plan() {
    assertWritesEnabled();
    if (!unit) throw new Error("Load or register a catalog unit first.");
    if (hasPendingCatalogEdits()) throw new Error("Save catalog and member edits with the current CAS revisions before creating a placement plan.");
    const generation = requestGeneration.current;
    const id = operationId || crypto.randomUUID(); setOperationId(id);
    const value = await placementCall<PlacementOperation>("/plans", "POST", {
      operation_id: id, unit_id: unit.unit_id, content_version: unit.content_version,
      member_revision: unit.member_revision, expected_revision: unit.revision,
    });
    if (generation !== requestGeneration.current) return;
    setOperation(value); setBlocker(value.blocker ?? null); publishContext(unit.unit_id, id); setNotice("Plan recorded. Review every exact member destination before executing. Existing final homes use retain verification.");
  }

  /** Execute or reconcile the recorded operation; inputs: action; output: fresh status and receipt; effects: placement. */
  async function execute(action: "execute" | "recover") {
    assertWritesEnabled();
    if (!statusFresh) throw new Error("Recheck the current operation before execute or same-operation recovery.");
    if (!operationId) throw new Error("Create or load an operation first.");
    const generation = requestGeneration.current;
    await placementCall<PlacementOperation>(`/operations/${encodeURIComponent(operationId)}/${action}`, "POST");
    if (generation !== requestGeneration.current) return;
    if (!(await refresh())) return;
  }

  /** Revalidate selected completed members and expose only backend-admitted processing pins. */
  async function selectProcessing() {
    if (!statusFresh || !receipt || !selectedMembers.length) throw new Error("Refresh current backend status and read a completed receipt before selecting members for Process.");
    const admitted = await placementCall<PlacementAdmission>("/admission", "POST", receiptProof(receipt, selectedMembers));
    onSelection({ receipt: admitted.receipt, members: admitted.members });
    setNotice("The backend verified the selected member pins. Use the separate Process action to explicitly start application processing in place.");
  }

  return <details id="source-placement" className="max-h-[65vh] overflow-auto border-b bg-card px-3 py-2 text-xs" open={!!landing || !!unitId || !!error}>
    <summary className="cursor-pointer font-medium">Source boundary, category and permanent placement</summary>
    <p className="my-2 text-muted-foreground">Preparation needs no case selection. Load the existing catalog identity, or register this retained upload. Exact required companions stay together; arbitrary folder listings cannot prove a package.</p>
    <div className="flex flex-wrap items-end gap-2">
      <label>Catalog unit ID<input className="block rounded border bg-background p-1" value={unitId} onChange={(e) => { setUnitId(e.target.value); setUnit(null); setReceipt(null); markResolutionChanged(); }} /></label>
      <label>Operation ID<input className="block rounded border bg-background p-1" value={operationId} onChange={(e) => { setOperationId(e.target.value); setOperation(null); setReceipt(null); markResolutionChanged(); }} /></label>
      <Button size="sm" variant="outline" disabled={busy} onClick={() => void act(loadAndPublishContext, true)}>Load / recheck service and proof</Button>
    </div>
    {landing && <p className="my-2 break-all">Landing: {landing.name} · {landing.receipt.byte_length} bytes · {landing.receipt.acquisition_ref} · SHA-256 {landing.receipt.sha256}</p>}
    {unit && <p id="placement-identity" className="my-2 break-all">Identity: {unit.identity_ref} · Catalog revision {unit.revision} · Member revision {unit.member_revision} · Verified identity: {unit.identity_verified ? "yes" : "unresolved"} · competing-owner data: {unit.identity_verified ? "backend identity verified" : "not supplied by this placement record; compare catalog identity before changing it"}</p>}
    <div className="my-2 flex flex-wrap gap-3">
      <label>Source boundary<select className="ml-2 rounded border bg-background p-1" value={boundary} onChange={(e) => { setBoundary(e.target.value as PlacementUnit["boundary"]); markResolutionChanged(); }}><option value="independent">Independent source</option><option value="atomic-package">Atomic package / export</option></select></label>
      <label>Category<select className="ml-2 rounded border bg-background p-1" value={category} onChange={(e) => { setCategory(e.target.value as SourceCategory); markResolutionChanged(); }}>{SOURCE_CATEGORIES.map((name) => <option key={name} value={name}>{name}</option>)}</select></label>
      <label>Package format<input className="ml-2 rounded border bg-background p-1" value={format} onChange={(e) => { setFormat(e.target.value); markResolutionChanged(); }} /></label>
      <label>Content version<input className="ml-2 rounded border bg-background p-1" value={contentVersion} onChange={(e) => { setContentVersion(e.target.value); markResolutionChanged(); }} /></label>
    </div>
    <section id="placement-members" className="my-2 rounded border p-2">
      <h3 className="font-medium">Native members and exact input pins</h3>
      <p className="my-1 text-muted-foreground">Edit native relative paths and optional status here. Required slots cannot be removed or waived. Provider location and acquisition provenance stay separate; equal bytes do not merge acquisitions.</p>
      <table className="w-full text-left align-top"><thead><tr><th>Native relative path</th><th>Required</th><th>Exact input</th><th>Acquisition provenance</th></tr></thead><tbody>
        {(() => {
          let members: PlacementMember[] = [];
          try { members = editedMembers(); } catch { return <tr><td colSpan={4} role="alert">The advanced JSON is invalid. Open the editor below to correct it.</td></tr>; }
          return members.map((member) => <tr key={member.member_id} id={`placement-member-${member.member_id}`} className={blocker?.member_id === member.member_id ? "border-t bg-destructive/10" : "border-t"}>
            <td><input aria-label={`Native relative path for ${member.member_id}`} className="w-full rounded border bg-background p-1" value={member.native_path} onChange={(event) => { setMembersText(JSON.stringify(members.map((item) => item.member_id === member.member_id ? { ...item, native_path: event.target.value } : item), null, 2)); markResolutionChanged(); }} /><small>{member.member_id}</small></td>
            <td><label><input type="checkbox" checked={member.required} disabled={member.required} aria-label={`Required member ${member.member_id}`} onChange={(event) => { setMembersText(JSON.stringify(members.map((item) => item.member_id === member.member_id ? { ...item, required: event.target.checked } : item), null, 2)); markResolutionChanged(); }} /> {member.required ? "required" : "optional"}</label></td>
            <td className="break-all">{member.source.provider} / {member.source.bucket} / {member.source.key} / version {member.source.version_id}<br />SHA-256 {member.sha256} · {member.bytes} bytes</td>
            <td className="break-all">{member.acquisition_provenance ? JSON.stringify(member.acquisition_provenance) : "No independent acquisition provenance recorded"}</td>
          </tr>);
        })()}
      </tbody></table>
      <label className="my-2 block">Fill an existing missing required slot or explicitly add a new extra companion
        <select className="ml-2 rounded border bg-background p-1" value={associationTarget} onChange={(e) => setAssociationTarget(e.target.value)}>
          <option value="">Choose association action…</option>
          {unit?.members.filter((member) => member.required && !hasReceivedExactInputPin(member) && !(unit.final_members ?? []).some((placed) => placed.member_id === member.member_id && placed.verified) && !(operation?.members ?? []).some((placed) => placed.member_id === member.member_id && placed.verified) && !(receipt?.members ?? []).some((placed) => placed.member_id === member.member_id && placed.verified)).map((member) => <option key={member.member_id} value={member.member_id}>Fill existing slot: {member.native_path} ({member.member_id})</option>)}
          <option value="__extra__">Add an extra companion as a new member</option>
        </select>
        <input type="file" className="ml-2" disabled={busy || mode === "DEV" || !associationTarget || (!!unit && !statusFresh)} onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ""; if (file) void act(() => associateCompanion(file)); }} />
      </label>
      <details open={membersEditorOpen} onToggle={(e) => setMembersEditorOpen(e.currentTarget.open)}><summary className="cursor-pointer">Advanced JSON member editor</summary>
        <textarea aria-label="Exact native member pins JSON" rows={5} className="my-1 block w-full rounded border bg-background p-2 font-mono text-[11px]" value={membersText} onChange={(e) => { setMembersText(e.target.value); markResolutionChanged(); }} />
      </details>
    </section>
    <label className="block">Decision provenance / reason<input className="my-1 block w-full rounded border bg-background p-1" value={decision} onChange={(e) => setDecision(e.target.value)} /></label>
    <div className="my-2 flex flex-wrap gap-2">
      <Button size="sm" variant="outline" disabled={busy || mode === "DEV"} onClick={() => void act(save)}>{unit ? "Save catalog edits" : "Register retained upload"}</Button>
      <Button size="sm" variant="outline" disabled={busy || mode === "DEV" || !unit || hasPendingCatalogEdits()} onClick={() => void act(plan, true)}>Review placement / verify existing home</Button>
      <Button size="sm" variant="outline" disabled={busy || mode === "DEV" || !statusFresh || !operation} onClick={() => void act(() => execute("execute"), true)}>Execute reviewed plan</Button>
      <Button size="sm" variant="outline" disabled={busy || mode === "DEV" || !statusFresh || !operationId} onClick={() => void act(() => execute("recover"), true)}>Resume same operation / reconcile</Button>
      <Button size="sm" variant="ghost" disabled={busy} onClick={() => { setOperationId(""); setOperation(null); setReceipt(null); setStatusFresh(false); publishContext(unitId, ""); onSelection(null); }}>Prepare a new plan after catalog edits</Button>
    </div>
    {(blocker || operation?.blocker) && <div className="my-2 rounded border border-destructive p-2" role="alert">
      <strong>{(blocker ?? operation?.blocker)?.code}: {(blocker ?? operation?.blocker)?.message}</strong>
      <p>Backend resolution: {(blocker ?? operation?.blocker)?.action}. Competing-owner details are shown only when returned by the service.</p>
      <div className="my-2 flex flex-wrap gap-2">
        <Button size="sm" variant="outline" disabled={busy || !unitId} onClick={() => setComparisonOpen((value) => !value)}>Compare identity and exact locations</Button>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => { setMembersEditorOpen(true); document.getElementById("placement-members")?.scrollIntoView({ block: "center" }); }}>Open member editor / association</Button>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => void act(loadAndPublishContext, true)}>Recheck backend status</Button>
        <Button size="sm" variant="outline" disabled={busy || mode === "DEV" || !statusFresh || !operationId} onClick={() => void act(() => execute("recover"), true)}>Resume same operation / reconcile</Button>
      </div>
      {comparisonOpen && <div className="break-all rounded bg-muted p-2"><p>Catalog identity: {unit?.identity_ref ?? "not loaded"}</p><p>Planned identity: {operation?.plan.unit.identity_ref ?? "no plan identity available"}</p><p>Unit current home: {unit?.final_home ? exactLocationKey(unit.final_home) : "not recorded by this unit"}</p><p>Planned home: {operation?.plan.home ? exactLocationKey(operation.plan.home) : "not available"}</p><p>Member source pins, planned destinations and final locations are compared below with provider, bucket, key and version kept separate.</p></div>}
    </div>}
    {operation && <div className="my-2 rounded border p-2">
      <p>Operation {operation.plan.operation_id} · {operation.state} · Attempts {operation.attempts} · Fingerprint {operation.plan.fingerprint}</p>
      {operation.blocker && <p role="alert" className="my-1 text-destructive">{operation.blocker.code}: {operation.blocker.message} · Resolution: {operation.blocker.action}. Compare exact identity/member/destination pins and use the resolution actions above.</p>}
      <table className="my-2 w-full text-left"><thead><tr><th>Native member</th><th>Required</th><th>Exact input</th><th>Destination / compare collision</th><th>Readback / final location</th><th>Member difference</th></tr></thead><tbody>{operation.plan.members.map((row) => {
        const final = unit?.final_members?.find((member) => member.member_id === row.member.member_id);
        const affected = (blocker ?? operation.blocker)?.member_id === row.member.member_id;
        const collision = !affected && !(blocker ?? operation.blocker)?.member_id && /collision|destination|location/i.test((blocker ?? operation.blocker)?.code ?? "");
        const currentMember = unit?.members.find((member) => member.member_id === row.member.member_id);
        return <tr key={row.member.member_id} id={`operation-member-${row.member.member_id}`} className={affected || collision ? "border-t bg-destructive/10" : "border-t"}><td>{row.member.native_path}<br />{row.member.member_id}</td><td>{row.member.required ? "required" : "optional"}</td><td className="break-all">{exactLocationKey(row.member.source)}<br />{row.member.sha256} · {row.member.bytes} bytes<br />Acquisition {row.member.acquisition_provenance?.acquisition_id ?? "not supplied"}</td><td className="break-all">{exactLocationKey(row.destination)}<br />{row.retain ? "Retain / verify" : "Add-only placement"}</td><td className="break-all">{operation.members?.find((m) => m.member_id === row.member.member_id)?.verified ? "verified" : "incomplete"}<br />{final ? exactLocationKey(final.location) : "No final member location returned"}</td><td>{currentMember ? compareExactMemberPins(currentMember, row.member).join(", ") || "exact input matches" : "current catalog member unavailable"}</td></tr>;
      })}</tbody></table>
      <details><summary>Exact operation / collision and dependency details</summary><pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(operation, null, 2)}</pre></details>
    </div>}
    {receipt && <div className="my-2 rounded border p-2"><p className="break-all">Completed placement receipt {receipt.receipt_id} · Content {receipt.content_version} · Membership {receipt.member_revision}</p>
      {receipt.members.map((member) => <label key={member.member_id} className="my-1 block"><input type="checkbox" checked={selectedMembers.includes(member.member_id)} onChange={(e) => { onSelection(null); setSelectedMembers((current) => e.target.checked ? [...current, member.member_id] : current.filter((id) => id !== member.member_id)); }} /> {unit?.members.find((m) => m.member_id === member.member_id)?.native_path ?? member.member_id} · {JSON.stringify(member.location)}</label>)}
      <Button size="sm" variant="outline" disabled={busy || !statusFresh || !selectedMembers.length} onClick={() => void act(selectProcessing, true)}>Verify selected members for Process</Button>
    </div>}
    {unit && receipt && statusFresh && receipt.unit_id === unit.unit_id && <UnitWorkspacePanel key={`${unit.unit_id}:${unit.revision}:${receipt.receipt_id}:${mode}`} unit={unit} receipt={receipt} mode={mode} />}
    {busy && <p role="status">Checking shared catalog / placement service…</p>}
    {mode === "DEV" && <p role="status" className="my-2">DEV mode is read-only for upload and placement. Process admission remains a separate backend check.</p>}
    {notice && <p role="status" className="my-2">{notice}</p>}
    {error && <p role="alert" className="my-2 text-destructive">{error} Keep this unit and operation selected; use recheck, catalog/member editing, or same-operation resume above.</p>}
    {receipt && !statusFresh && <p role="status" className="my-2">The displayed receipt is the last read only. Refresh failed or the record changed; Process stays disabled until backend status is refreshed.</p>}
  </details>;
}
