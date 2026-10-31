import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Folder, FolderOpen, File as FileIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { getProfferSourceVersion, listProfferSources } from "@/lib/api-client";
import type { ProfferSourceObject } from "@/lib/shared/types";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { readUnit, readUnitCatalog, registerUnit, UnitCatalogError, type LogicalUnit, type RegisterUnitCommand, type RegisterUnitReceipt } from "@/lib/unit-catalog-client";
import { buildRegisterCommand, collectFolderObjects, nextRequestKey, suggestUnitName, type PinnedVaultFile } from "@/lib/unit-declaration";

type Pin = { state: "ok"; file: PinnedVaultFile } | { state: "error"; message: string };
const PAGE_SIZE = 200;
const MODE = "LIVE" as const;

/** Format a byte count for the pin table. */
function size(bytes: number): string { return bytes < 1024 ? `${bytes} B` : bytes < 1048576 ? `${(bytes / 1024).toFixed(1)} KiB` : `${(bytes / 1048576).toFixed(1)} MiB`; }

/** Find the unit a just-started registration created, by the occurrence ids we generated.
 * Inputs: receipt and occurrence ids. Output: the unit, or null while the workflow is still running.
 * Effects: bounded catalog reads (three pages); invalidates the unit list when found.
 */
async function findRegisteredUnit(receipt: RegisterUnitReceipt, occurrences: Set<string>, invalidate: () => void): Promise<LogicalUnit | null> {
  if (receipt.unit_id) {
    try { const unit = await readUnit(receipt.unit_id); invalidate(); return unit; }
    catch (error) { if (error instanceof UnitCatalogError && error.status === 404) return null; throw error; }
  }
  let after: string | undefined;
  for (let page = 0; page < 3; page++) {
    const result = await readUnitCatalog({}, after);
    const unit = result.items.find(item => Object.values(item.versions).some(version => occurrences.has(version.source.occurrence_id)));
    if (unit) { invalidate(); return unit; }
    if (!result.next_after) return null;
    after = result.next_after;
  }
  return null;
}

/** Let the owner browse the existing B2 vault, select files or a whole folder, pin versions and register one unit.
 * Inputs: none; vault roots come from the BFF. Output: the selection-first registration panel.
 * Effects: vault listing reads, one provider-version HEAD per selected file, and one registration POST; nothing is copied or uploaded.
 * Choose this to create a unit from existing vault originals; use the unit list to process a unit that is already registered.
 */
export function VaultUnitPicker() {
  const params = useBrowserSearchParams(); const navigate = useAppNavigate(); const queryClient = useQueryClient();
  const [rootId, setRootId] = useState<string>();
  const [prefix, setPrefix] = useState("");
  const [tokens, setTokens] = useState<string[]>([]);
  const [selected, setSelected] = useState<{ rootId: string; prefix: string; whole: boolean; objects: Record<string, ProfferSourceObject> } | null>(null);
  const [pins, setPins] = useState<Record<string, Pin>>({});
  const [busy, setBusy] = useState<"" | "folder" | "pin">("");
  const [notice, setNotice] = useState("");
  const [name, setName] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [started, setStarted] = useState<{ receipt: RegisterUnitReceipt; occurrences: string[] } | null>(null);
  const attempt = useRef<{ fingerprint: string; key: string } | null>(null);

  const token = tokens[tokens.length - 1];
  const listing = useQuery({
    queryKey: ["vault-listing", rootId, prefix, token], retry: false,
    queryFn: ({ signal }) => listProfferSources({ mode: MODE, rootId, prefix, continuationToken: token, pageSize: PAGE_SIZE, signal }),
  });
  const page = listing.data;
  const activeRoot = page?.active_root_id ?? rootId ?? "";
  const objects = selected ? Object.values(selected.objects) : [];
  const pinned = objects.map(object => pins[object.key]);
  const allPinned = objects.length > 0 && pinned.every(pin => pin?.state === "ok");
  const files = allPinned ? pinned.map(pin => (pin as { file: PinnedVaultFile }).file) : [];
  const effectiveName = name ?? (allPinned && selected ? suggestUnitName(files, selected.prefix, selected.whole) : "");

  const lookup = useQuery({
    queryKey: ["registered-unit-lookup", started?.receipt.workflow_id], enabled: !!started, retry: false,
    queryFn: () => findRegisteredUnit(started!.receipt, new Set(started!.occurrences), () => void queryClient.invalidateQueries({ queryKey: ["unit-catalog"] })),
    refetchInterval: query => (query.state.data || query.state.error || query.state.dataUpdateCount >= 30 ? false : 2000),
  });
  const registered = lookup.data ?? null;

  const register = useMutation({
    mutationFn: (command: RegisterUnitCommand) => registerUnit(command),
    onSuccess: (receipt, command) => {
      setStarted({ receipt, occurrences: command.declaration.members.map(member => member.source!.occurrence_id) });
      setSelected(null); setPins({}); setName(null); setNotes(""); attempt.current = null; setNotice("");
    },
  });

  /** Move into a folder or root; the selection stays so one unit can be completed across listing pages. */
  function open(nextRoot: string | undefined, nextPrefix: string) { setRootId(nextRoot); setPrefix(nextPrefix); setTokens([]); setNotice(""); }

  /** Add or remove one file; selections must stay inside one folder so Intake can derive an explicit unit root. */
  function toggle(object: ProfferSourceObject) {
    setNotice("");
    if (selected && (selected.rootId !== activeRoot || selected.prefix !== prefix) && Object.keys(selected.objects).length) {
      setNotice("A unit's files must come from one folder. Clear the selection or register it first."); return;
    }
    const objectsNow = { ...(selected?.objects ?? {}) };
    if (objectsNow[object.key]) delete objectsNow[object.key]; else objectsNow[object.key] = object;
    setSelected(Object.keys(objectsNow).length ? { rootId: activeRoot, prefix, whole: false, objects: objectsNow } : null);
    setName(null);
  }

  /** Select every file under the current folder (recursively) as one unit. */
  async function selectWholeFolder() {
    setBusy("folder"); setNotice("");
    try {
      const found = await collectFolderObjects(async (folder, continuationToken) => {
        const result = await listProfferSources({ mode: MODE, rootId: activeRoot, prefix: folder, continuationToken, pageSize: PAGE_SIZE });
        return result;
      }, prefix);
      if (!found.length) { setNotice("This folder contains no files."); return; }
      setSelected({ rootId: activeRoot, prefix, whole: true, objects: Object.fromEntries(found.map(object => [object.key, object])) });
      setPins({}); setName(null);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not list the folder."); }
    finally { setBusy(""); }
  }

  /** Pin every unpinned selected file to its exact provider version (four HEADs at a time). */
  async function pinSelected() {
    if (!selected) return;
    setBusy("pin"); setNotice("");
    const queue = objects.filter(object => pins[object.key]?.state !== "ok");
    const worker = async () => {
      for (let object = queue.shift(); object; object = queue.shift()) {
        try {
          const version = await getProfferSourceVersion(object, selected.rootId);
          setPins(current => ({ ...current, [object.key]: { state: "ok", file: { object, provider_version_id: version.provider_version_id, byte_length: version.byte_length, etag: version.etag } } }));
        } catch (error) {
          setPins(current => ({ ...current, [object.key]: { state: "error", message: error instanceof Error ? error.message : "Version read failed" } }));
        }
      }
    };
    await Promise.all([worker(), worker(), worker(), worker()]);
    setBusy("");
  }

  /** Build the declaration and submit it; a retry of an unchanged selection reuses the same request key. */
  function submit() {
    if (!selected || !allPinned) return;
    try {
      const fingerprint = JSON.stringify([effectiveName, notes, selected.rootId, selected.prefix, selected.whole, files.map(file => [file.object.key, file.provider_version_id])]);
      attempt.current = nextRequestKey(attempt.current, fingerprint, () => crypto.randomUUID());
      register.mutate(buildRegisterCommand({ requestKey: attempt.current.key, name: effectiveName, notes, rootId: selected.rootId, prefix: selected.prefix, files, wholeFolder: selected.whole }));
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not build the declaration."); }
  }

  const crumbs = prefix.split("/").filter(Boolean);
  const listError = listing.error instanceof Error ? listing.error.message : "";
  const disabled = busy !== "" || register.isPending;
  return <section aria-label="Select from vault" className="space-y-3 border-b p-4 text-sm">
    <div><h2 className="text-base font-semibold">Select from vault</h2>
      <p className="text-muted-foreground">Browse the existing B2 vault, select AI chat export files (or a whole folder), pin their exact versions, then name and register the unit. Nothing is copied.</p></div>
    <div className="flex flex-wrap items-center gap-2">
      <label>Vault location <select aria-label="Vault location" value={activeRoot} disabled={!page} onChange={event => open(event.target.value, "")} className="bg-background">
        {(page?.available_roots ?? []).map(root => <option key={root.root_id} value={root.root_id}>{root.label}</option>)}</select></label>
      <nav aria-label="Folder path" className="flex flex-wrap items-center gap-1">
        <button type="button" className="underline" onClick={() => open(activeRoot || undefined, "")}>root</button>
        {crumbs.map((part, index) => <span key={index}>/ <button type="button" className="underline" onClick={() => open(activeRoot, crumbs.slice(0, index + 1).join("/") + "/")}>{part}</button></span>)}
      </nav>
    </div>
    {listing.isPending && <p role="status">Reading the vault…</p>}
    {listError && <p role="alert">{listError}</p>}
    {page && <div className="max-h-64 overflow-auto border">
      <table className="w-full text-left"><thead><tr><th className="w-8" /><th>Name</th><th>Size</th><th>Modified</th></tr></thead><tbody>
        {page.prefixes.map(folder => <tr key={folder.prefix}><td><Folder size={14} /></td><td colSpan={3}><button type="button" className="underline" onClick={() => open(activeRoot, folder.prefix)}>{folder.name}</button></td></tr>)}
        {page.objects.map(object => <tr key={object.key}>
          <td><input type="checkbox" aria-label={`Select ${object.name}`} checked={!!selected?.objects[object.key]} disabled={disabled} onChange={() => toggle(object)} /></td>
          <td className="break-all"><FileIcon size={14} className="mr-1 inline" />{object.name}</td><td>{size(object.byte_length)}</td><td>{object.last_modified ?? "unknown"}</td></tr>)}
        {!page.prefixes.length && !page.objects.length && <tr><td colSpan={4}>This location is empty.</td></tr>}
      </tbody></table></div>}
    {page && <div className="flex flex-wrap gap-2">
      <Button type="button" variant="outline" disabled={disabled || tokens.length === 0} onClick={() => setTokens(current => current.slice(0, -1))}>Previous page</Button>
      <Button type="button" variant="outline" disabled={disabled || !page.is_truncated || !page.continuation_token} onClick={() => setTokens(current => [...current, page.continuation_token!])}>Next page</Button>
      <Button type="button" variant="outline" disabled={disabled || listing.isPending} onClick={() => void selectWholeFolder()}><FolderOpen size={14} />Select whole folder as one unit</Button>
    </div>}
    {notice && <p role="alert">{notice}</p>}
    {selected && <div className="space-y-2" aria-label="Selection">
      <p>{objects.length} file{objects.length === 1 ? "" : "s"} selected from <code>{selected.prefix || "(root)"}</code>{selected.whole ? " (whole folder)" : ""}.</p>
      <div className="flex gap-2">
        <Button type="button" disabled={disabled || allPinned} onClick={() => void pinSelected()}>{busy === "pin" ? "Pinning versions…" : "Pin exact versions"}</Button>
        <Button type="button" variant="outline" disabled={disabled} onClick={() => { setSelected(null); setPins({}); setName(null); }}>Clear selection</Button>
      </div>
      <div className="max-h-48 overflow-auto border"><table className="w-full text-left"><thead><tr><th>File</th><th>Size</th><th>Provider version</th><th>ETag</th></tr></thead><tbody>
        {objects.map(object => { const pin = pins[object.key]; return <tr key={object.key}><td className="break-all">{object.key.slice(selected.prefix.length)}</td>
          {pin?.state === "ok" ? <><td>{size(pin.file.byte_length)}</td><td className="break-all">{pin.file.provider_version_id}</td><td className="break-all">{pin.file.etag}</td></>
            : pin?.state === "error" ? <td colSpan={3} role="alert">{pin.message}</td> : <td colSpan={3}>Not pinned yet</td>}</tr>; })}
      </tbody></table></div>
    </div>}
    {allPinned && <form className="space-y-2" aria-label="Name and register" onSubmit={event => { event.preventDefault(); submit(); }}>
      <label className="block">Unit name <input className="ml-2 w-80 bg-background" required value={effectiveName} onChange={event => setName(event.target.value)} /></label>
      <label className="block">Source type <input className="ml-2 bg-background" value="AI chat export" readOnly /></label>
      <label className="block">Notes <input className="ml-2 w-80 bg-background" value={notes} onChange={event => setNotes(event.target.value)} placeholder="Optional" /></label>
      <Button type="submit" disabled={disabled || !effectiveName.trim()}>{register.isPending ? "Registering…" : "Register unit"}</Button>
    </form>}
    {register.error && <p role="alert">{register.error instanceof Error ? register.error.message : "Registration failed"}</p>}
    {started && <div role="status" className="space-y-1 border p-2">
      <p>Registration started (workflow <code>{started.receipt.workflow_id}</code>, {started.receipt.status}).</p>
      {registered ? <p>Registered unit <code>{registered.unit_id}</code> (revision {registered.revision}).{" "}
        <Button type="button" variant="outline" onClick={() => void navigate.replace(intakeWorkspaceHref(params, { unit: registered.unit_id }))}>Select this unit</Button></p>
        : lookup.error ? <p role="alert">{lookup.error instanceof Error ? lookup.error.message : "Could not read the new unit"}</p>
        : lookup.isFetching || lookup.data === undefined ? <p>Waiting for the unit to appear in the catalog…</p> : null}
      {!registered && !lookup.error && lookup.fetchStatus === "idle" && lookup.data === null && <p role="alert">The unit has not appeared after 60 seconds. Check the registration workflow before retrying.</p>}
    </div>}
  </section>;
}
