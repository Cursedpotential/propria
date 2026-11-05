import { useEffect, useRef, useState } from "react";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import type { CheckState } from "@/donors/dremio/tree-node";
import { membershipApi, type MembershipProposal, type MembershipAcceptCommand } from "@/lib/studio-membership-client";

export interface SelectedSource {
  entryId: string; key: string; root: string; path: string; uri: string;
  decision: "include" | "exclude"; size: number | null; group: string;
  /** True for an explicit file choice; false for folder-only membership. Missing legacy provenance is preserved. */
  selectedIndividually?: boolean;
}
interface FolderSelection { key: string; members: string[] }
export interface AssemblyDraft {
  target: string; sources: SelectedSource[]; proposals: MembershipProposal[];
  folders: FolderSelection[];
  changes?: Record<string, { decisions: Record<string, "include" | "exclude">; paths: Record<string, string>; removed: string[] }>;
}
const STORAGE_KEY = "propria.sources.assembly.v1";
export const ASSEMBLY_STORAGE_EVENT = "propria.sources.storage-changed";
const empty = (): AssemblyDraft => ({ target: "", sources: [], proposals: [], folders: [] });
/** Match canonical and legacy root/path spellings without using a basename as identity. */
export const sourceKey = (root: string, path: string) => [root, path].join("/").split("/").filter(Boolean).join("/");
const join = (a: string, b: string) => [a, b].filter(Boolean).join("/");
/** Uncheck one folder scope without discarding independent file choices or another selected folder's members.
 * Input: retained draft and exact folder key. Output: new draft; no reads, writes, enumeration or acceptance.
 * Legacy choices without provenance are retained rather than guessed to belong only to this folder.
 */
export function removeFolderSelection(draft: AssemblyDraft, key: string): AssemblyDraft {
  const removed = new Set(draft.folders.find(folder => folder.key === key)?.members ?? []);
  const folders = draft.folders.filter(folder => folder.key !== key);
  const otherMembers = new Set(folders.flatMap(folder => folder.members));
  return { ...draft, folders, sources: draft.sources.filter(source => !removed.has(source.key)
    || source.selectedIndividually !== false || otherMembers.has(source.key)) };
}
/** Toggle a saved file choice or remove an already selected folder scope, even when its checkbox is mixed.
 * Returns null only when a new observation must be enumerated. No I/O or acceptance occurs here.
 */
export function toggleRetainedSelection(draft: AssemblyDraft, key: string, isFile: boolean): AssemblyDraft | null {
  if (!isFile) return draft.folders.some(folder => folder.key === key) ? removeFolderSelection(draft, key) : null;
  const selected = draft.sources.find(source => source.key === key);
  if (!selected) return null;
  return { ...draft, sources: draft.sources.map(source => source.key === key
    ? { ...source, decision: source.decision === "include" ? "exclude" : "include", selectedIndividually: true } : source) };
}
/** Restore this tab's pending references; browser state never denotes accepted membership. */
function restore(fallback: AssemblyDraft = empty()): AssemblyDraft {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "null") as AssemblyDraft | null;
    if (saved && typeof saved.target === "string" && Array.isArray(saved.sources) && Array.isArray(saved.proposals) && Array.isArray(saved.folders)) return saved;
  } catch { /* A corrupt or unavailable tab store must not prevent browsing. */ }
  return fallback;
}

/** Remove only acknowledged choices from a draft; replaying a receipt preserves later edits. */
export function reconcileAcceptedDraft(draft: AssemblyDraft, target: string, body: MembershipAcceptCommand): AssemblyDraft {
  const entries = new Set(body.member_decisions?.flatMap(d => "entry_id" in d ? [d.entry_id] : []) ?? []);
  for (const edit of body.edits ?? []) if (edit.operation === "create_package") for (const id of edit.member_entry_ids) entries.add(id);
  const sources = draft.sources.filter(s => !entries.has(s.entryId));
  const remaining = new Set(sources.map(s => s.key));
  const previous = draft.changes?.[target];
  const changes = previous ? { decisions: { ...previous.decisions }, paths: { ...previous.paths }, removed: [...previous.removed] } : undefined;
  if (changes) {
    for (const decision of body.member_decisions ?? []) if ("association_id" in decision && decision.association_id && changes.decisions[decision.association_id] === decision.decision) delete changes.decisions[decision.association_id];
    for (const edit of body.edits ?? []) {
      if (edit.operation === "set_relative_path" && (changes.paths[edit.association_id]?.trim() || null) === edit.path) delete changes.paths[edit.association_id];
      if (edit.operation === "remove_package") changes.removed = changes.removed.filter(id => id !== edit.package_id);
    }
  }
  return { ...draft, sources,
    proposals: draft.proposals.filter(p => !body.packages?.some(accepted => accepted.proposal_id === p.proposal_id && accepted.proposal_revision === p.proposal_revision)),
    folders: draft.folders.map(f => ({ ...f, members: f.members.filter(key => remaining.has(key)) })).filter(f => f.members.length),
    changes: changes ? { ...draft.changes, [target]: changes } : draft.changes,
  };
}

/** Own pending source references independently of preview/navigation and target membership.
 * Inputs: none. Output: draft and explicit enumeration/selection operations.
 * Effects: saves references in this tab and enumerates authorized scopes on owner selection only.
 * Choose once for the expanded Sources module; no accept, process or move occurs here.
 */
export function useStudioAssembly() {
  const [draft, setDraft] = useState<AssemblyDraft>(() => restore());
  const draftRef = useRef(draft);
  const [proposalBusy, setProposalBusy] = useState(false);
  const [pendingKeys, setPendingKeys] = useState<string[]>([]);
  const pendingSelections = useRef(new Set<string>());
  const busy = proposalBusy || pendingKeys.length > 0;
  const [reviewLocked, setReviewLocked] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [storageError, setStorageError] = useState("");
  const [scope, setScope] = useState<"direct" | "recursive">("direct");
  const lock = useRef(false);
  useEffect(() => {
    const sync = () => { const next = restore(draftRef.current); draftRef.current = next; setDraft(next); };
    window.addEventListener(ASSEMBLY_STORAGE_EVENT, sync);
    return () => window.removeEventListener(ASSEMBLY_STORAGE_EVENT, sync);
  }, []);

  /** Persist synchronously, even after unmount; callers retain pending commands if this throws. */
  const persistUpdate = (fn: (current: AssemblyDraft) => AssemblyDraft) => {
    const next = fn(restore(draftRef.current));
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    draftRef.current = next; setDraft(next); setStorageError("");
    window.dispatchEvent(new Event(ASSEMBLY_STORAGE_EVENT));
  };
  const update = (fn: (current: AssemblyDraft) => AssemblyDraft) => {
    try { persistUpdate(fn); }
    catch { setStorageError("This tab could not preserve the pending selection. The change was not applied; free browser storage and retry."); }
  };
  const checkState = (node: DremioNode): CheckState => {
    const key = sourceKey(String(node.meta?.root ?? ""), String(node.meta?.path ?? ""));
    if (node.meta?.kind === "file") return draft.sources.some(s => s.key === key && s.decision === "include") ? "true" : "false";
    const snap = draft.folders.find(f => f.key === key);
    const included = new Set(draft.sources.filter(s => s.decision === "include").map(s => s.key));
    if (snap?.members.length && snap.members.every(k => included.has(k))) return "true";
    return [...included].some(k => k.startsWith(key + "/")) ? "mixed" : "false";
  };
  const isBusy = (node: DremioNode) => pendingKeys.includes(sourceKey(String(node.meta?.root ?? ""), String(node.meta?.path ?? "")));
  const hasFolderSelection = (node: DremioNode) => draft.folders.some(folder => folder.key === sourceKey(String(node.meta?.root ?? ""), String(node.meta?.path ?? "")));

  /** Enumerate every page before selecting a folder; an incomplete listing never means select all. */
  const toggle = async (node: DremioNode, includeHidden = false) => {
    if (reviewLocked) return;
    const root = String(node.meta?.root ?? ""), path = String(node.meta?.path ?? "");
    const key = sourceKey(root, path), isFile = node.meta?.kind === "file";
    if (pendingSelections.current.has(key)) return;
    if (toggleRetainedSelection(draftRef.current, key, isFile)) {
      update(d => toggleRetainedSelection(d, key, isFile) ?? d);
      return;
    }
    pendingSelections.current.add(key); setPendingKeys([...pendingSelections.current]); setError(""); setNotice("");
    try {
      const base = isFile ? path.slice(0, Math.max(0, path.lastIndexOf("/"))) : path;
      const depth = isFile ? "direct" : scope;
      const first = await membershipApi.enumerate({ request_key: crypto.randomUUID(), root_id: root, subpath: base, scope: depth, include_hidden: includeHidden });
      const listing = await membershipApi.allEnumeration(first);
      if (!isFile && listing.coverage !== "complete") throw new Error("The folder listing is incomplete. Nothing was selected; review its inaccessible entries and retry.");
      const found = listing.entries.filter(e => e.selectable && (!isFile || join(base, e.path) === path));
      if (!found.length) { setNotice(isFile ? "That file is no longer selectable in this directory." : "No selectable files were found in that scope."); return; }
      const sources: SelectedSource[] = found.map(e => ({
        entryId: e.unit_id, key: sourceKey(root, join(base, e.path)), root, path: join(base, e.path), uri: e.uri,
        decision: "include", group: "", size: typeof e.payload?.size === "number" ? e.payload.size : null, selectedIndividually: isFile,
      }));
      update(d => {
        const next = new Map(d.sources.map(s => [s.key, s]));
        for (const item of sources) {
          const previous = next.get(item.key);
          next.set(item.key, previous ? (isFile ? { ...previous, decision: "include", selectedIndividually: true } : previous) : item);
        }
        return { ...d, sources: [...next.values()], folders: isFile ? d.folders : [...d.folders.filter(f => f.key !== key), { key, members: sources.map(s => s.key) }] };
      });
      setNotice(`${sources.length} file references selected. No container was created and no files moved.`);
    } catch (e) { setError(e instanceof Error ? e.message : "Selection failed"); }
    finally { pendingSelections.current.delete(key); setPendingKeys([...pendingSelections.current]); }
  };

  /** Fetch the exact proposal fingerprint before placing a detected package in the pending basket. */
  const toggleProposal = async (id: string) => {
    if (lock.current || reviewLocked) return;
    if (draft.proposals.some(p => p.proposal_id === id)) { update(d => ({ ...d, proposals: d.proposals.filter(p => p.proposal_id !== id) })); return; }
    lock.current = true; setProposalBusy(true); setError("");
    try { const p = await membershipApi.proposal(id); update(d => ({ ...d, proposals: [...d.proposals, p] })); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not read package proposal"); }
    finally { lock.current = false; setProposalBusy(false); }
  };
  return { draft, update, persistUpdate, busy, isBusy, hasFolderSelection, pendingKeys, reviewLocked, setReviewLocked, error, notice, storageError, scope, setScope, checkState, toggle, toggleProposal };
}
export type StudioAssembly = ReturnType<typeof useStudioAssembly>;

