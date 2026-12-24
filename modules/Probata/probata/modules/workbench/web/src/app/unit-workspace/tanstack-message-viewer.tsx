// Authenticated platform message tables. Selection is keyed by the complete server record ID.
import { useMemo, useState, useSyncExternalStore } from "react";
import { useQuery } from "@tanstack/react-query";
import { createColumnHelper, flexRender, getCoreRowModel, useReactTable } from "@tanstack/react-table";
import { createStore } from "@tanstack/store";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import type { ContextSelection } from "@/lib/context-reader-client";
import { createSmsExport } from "@/lib/platform-workbench-api";

type MessageTable = { id: string; label: string; kind: string; total: number };
type Attachment = { media_id: string; mime: string; original_name: string; href?: string; streamable: boolean };
type Message = { id: string; date?: string; body?: string; sender?: string; sender_number?: string; direction?: string; counterpart?: string; addresses?: (string | { name?: string; normalized_value?: string })[]; contact_name?: string; platform?: string; device_name?: string; device_line?: string; attachments?: Attachment[]; source?: { record?: string; name?: string; location?: string; version?: string; member?: string; position?: number; href?: string; raw_href?: string } };
type TablePage = { items: Message[]; next_offset?: number | null; total?: number };
type Conversation = { address: string; contact_name?: string; message_count: number };
const PAGE_SIZE = 75;
const selectionStore = createStore<Map<string, string>>(new Map());
export const printSelectionStore = selectionStore;
const subscribeSelection = (notify: () => void) => {
  const subscription = selectionStore.subscribe(notify);
  return () => subscription.unsubscribe();
};

async function read<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(path, { credentials: "same-origin", signal });
  if (!response.ok) throw new Error(`Message request failed (${response.status})`);
  return response.json() as Promise<T>;
}
function selectedGroup() {
  const groups = new Map<string, string[]>();
  for (const [id, table] of selectionStore.state) {
    groups.set(table, [...(groups.get(table) || []), id]);
  }
  return [...groups].map(([table, ids]) => ({ table, ids }));
}
function mark(table: string, ids: string[], checked: boolean) {
  selectionStore.setState((previous) => {
    const next = new Map(previous);
    for (const id of ids) {
      if (checked) next.set(id, table);
      else next.delete(id);
    }
    return next;
  });
}
function names(row: Message) {
  return (row.addresses || []).map(address => typeof address === "string" ? address : address.normalized_value || address.name || "").filter(Boolean);
}
function Media({ part }: { part: Attachment }) {
  if (!part.href || !part.streamable) return <span>{part.original_name} (unavailable)</span>;
  return <a href={part.href} target="_blank" rel="noopener noreferrer" className="underline">
    {part.mime.startsWith("image/") && <img src={part.href} alt={part.original_name} loading="lazy" className="max-h-20 max-w-28 object-contain" />}
    {part.original_name || part.mime}
  </a>;
}
const helper = createColumnHelper<Message>();

export function TanStackMessageViewer({ selection: _selection }: { selection?: ContextSelection | null }) {
  const selected = useSyncExternalStore(subscribeSelection, selectionStore.get);
  const [tableId, setTableId] = useState("");
  const [threadId, setThreadId] = useState("");
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [exportError, setExportError] = useState("");
  const [busy, setBusy] = useState(false);
  const [lastExport, setLastExport] = useState<{id: string; count: number; kind: string} | null>(null);
  const [noteDraft, setNoteDraft] = useState<{ id: string; revision: number; important: boolean; sentiment: string; disputed: boolean; notes: string } | null>(null);
  const tables = useQuery({ queryKey: ["message-tables"], queryFn: ({ signal }) => read<{ items: MessageTable[] }>("/v1/sms/tables", signal), retry: false });
  const choices = tables.data?.items ?? [];
  const sourceTable = choices.find(t => t.id === tableId) ?? choices.find(t => t.kind === "normalized") ?? choices[0];
  const raw = sourceTable?.kind === "raw";
  const conversations = useQuery({
    queryKey: ["message-conversations", sourceTable?.id],
    queryFn: ({ signal }) => read<{ items: Conversation[] }>(`/v1/sms/tables/${encodeURIComponent(sourceTable!.id)}/conversations`, signal),
    enabled: !!sourceTable && raw, retry: false
  });
  const thread = conversations.data?.items.find(t => t.address === threadId) ?? conversations.data?.items[0];
  const messagePage = useQuery({
    queryKey: ["message-page", sourceTable?.id, raw ? thread?.address : null, search, offset],
    queryFn: async ({ signal }) => {
      const parameters = new URLSearchParams({ q: search, offset: String(offset), limit: String(PAGE_SIZE) });
      const path = `/v1/sms/tables/${encodeURIComponent(sourceTable!.id)}`;
      if (raw && thread) {
        parameters.set("address", thread.address);
        const data = await read<{ items: { message: Message }[]; total: number }>(`${path}/messages?${parameters}`, signal);
        return { items: data.items.map(item => item.message), total: data.total, next_offset: data.total > offset + PAGE_SIZE ? offset + PAGE_SIZE : null };
      }
      return read<TablePage>(`${path}/window?${parameters}`, signal);
    },
    enabled: !!sourceTable && (!raw || !!thread), retry: false
  });
  const rows = messagePage.data?.items ?? [];
  const columns = useMemo(() => [
    helper.display({ id: "select", header: () => "Select", cell: ({ row }) => <Checkbox aria-label={`Select message ${row.original.id}`} checked={selected.has(row.original.id)} onCheckedChange={checked => mark(sourceTable!.id, [row.original.id], checked === true)} /> }),
    helper.accessor("date", { header: "Date / time", cell: ({ getValue }) => { const value = getValue(); return value ? new Date(value).toLocaleString() : "Unknown"; } }),
    helper.display({ id: "contact", header: "Contact / phone", cell: ({ row }) => <><div>{row.original.contact_name || thread?.contact_name || row.original.sender || "Unknown"}</div><span className="text-pw-text-muted">{[...new Set([row.original.sender_number, row.original.counterpart, ...names(row.original)].filter(Boolean))].join(", ")}</span></> }),
    helper.accessor("direction", { header: "Direction", cell: ({ getValue }) => getValue() || "Unknown" }),
    helper.accessor("body", { header: "Message", cell: ({ getValue }) => <span className="whitespace-pre-wrap break-words">{getValue() || ""}</span> }),
    helper.display({ id: "media", header: "Attachments", cell: ({ row }) => <div className="flex flex-col gap-1">{row.original.attachments?.map(part => <Media key={part.media_id} part={part} />)}</div> }),
    helper.display({ id: "platform", header: "Platform / device", cell: ({ row }) => <>{row.original.platform || sourceTable?.label}<br />{row.original.device_name || row.original.device_line || "Unknown"}</> }),
    helper.display({ id: "source", header: "Original", cell: ({ row }) => { const item = row.original; return <div className="break-all text-xs">{item.source?.raw_href ? <a href={item.source.raw_href} target="_blank" rel="noreferrer" className="underline">{item.source.record || item.id}</a> : item.source?.record || item.id}<br />{item.source?.href ? <a href={item.source.href} target="_blank" rel="noreferrer" className="underline">{item.source.name || "Source file"}</a> : item.source?.name || "No source-file link returned"}<br />{item.source?.version || "Version unavailable"}</div>; } }),
  ], [selected, sourceTable, thread]);
  const table = useReactTable({ data: rows, columns, getCoreRowModel: getCoreRowModel(), getRowId: row => row.id });
  const allMarked = rows.length > 0 && rows.every(row => selected.has(row.id));
  async function openNote() {
    const ids = [...selectionStore.state.keys()];
    if (ids.length !== 1) return;
    setExportError("");
    try {
      const note = await read<{revision: number; important: boolean; sentiment: string; disputed: boolean; notes: string}>(`/v1/sms/annotation?${new URLSearchParams({message_id: ids[0]})}`);
      setNoteDraft({ id: ids[0], ...note });
    } catch (error) { setExportError(String(error)); }
  }
  async function saveNote() {
    if (!noteDraft) return;
    const { id, revision, ...values } = noteDraft;
    try {
      const response = await fetch("/v1/sms/annotation", { method: "PATCH", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify({message_id: id, expected_revision: revision, ...values}) });
      if (!response.ok) throw new Error(`Annotation failed (${response.status})`);
      setNoteDraft(null);
      void messagePage.refetch();
    } catch(error) { setExportError(String(error)); }
  }
  async function cleanupExport() {
    if (!lastExport) return;
    try {
      const response = await fetch(`/v1/sms/exports/${encodeURIComponent(lastExport.id)}`, { method: "DELETE", credentials: "same-origin" });
      if (!response.ok && response.status !== 404) throw new Error(`Cleanup failed (${response.status})`);
      setLastExport(null);
    } catch(error) { setExportError(String(error)); }
  }
  async function runExport(kind: "print" | "file" | "evidence") {
    const groups = selectedGroup();
    if (!groups.length) return;
    setBusy(true);
    setExportError("");
    const popup = kind === "print" ? window.open("about:blank", "_blank") : null;
    try {
      const result = await createSmsExport(groups[0].table, groups.length === 1 ? groups[0].ids : [], "Selected messages", "", undefined, groups.length > 1 ? groups : undefined, kind === "evidence");
      setLastExport({id:result.export_id, count:result.message_count, kind});
      const path = `/v1/sms/exports/${encodeURIComponent(result.export_id)}`;
      if (kind === "print") {
        if (popup) popup.location.assign(`/sms/print/${encodeURIComponent(result.export_id)}`);
        else window.location.assign(`/sms/print/${encodeURIComponent(result.export_id)}`);
      } else {
        window.location.assign(`${path}/pack`);
      }
    } catch (error) {
      popup?.close();
      setExportError(error instanceof Error ? error.message : String(error));
    } finally { setBusy(false); }
  }
  return <section aria-label="Messages workspace" className="flex min-h-0 flex-col bg-pw-canvas text-pw-text-primary text-xs">
    <div className="flex items-center gap-2 border-b border-pw-border-subtle px-3 py-2">
      <h1 className="font-semibold text-sm">Messages</h1>
      <span className="text-pw-text-muted">{sourceTable?.total ?? 0} total</span>
    </div>
    <div className="flex flex-wrap gap-1 border-b border-pw-border-subtle px-3 py-1" aria-label="Message tables">
      {choices.map(choice => <Button key={choice.id} size="sm" variant={choice.id === sourceTable?.id ? "default" : "outline"} onClick={() => { setTableId(choice.id); setThreadId(""); setOffset(0); }}>{choice.label}</Button>)}
    </div>
    {tables.isLoading && <p className="p-3">Discovering message tables…</p>}
    {tables.isError && <p role="alert" className="p-3">{tables.error.message}</p>}
    {!tables.isPending && !tables.isError && !choices.length && <p className="p-3">No message tables available.</p>}
    <div className="flex flex-wrap items-center gap-2 border-b border-pw-border-subtle px-3 py-1">
      {raw && <select aria-label="Conversation" className="max-w-64 bg-pw-surface border border-pw-border-subtle rounded p-1" value={thread?.address || ""} onChange={event => { setThreadId(event.target.value); setOffset(0); }}>
        {conversations.data?.items.map(item => <option key={item.address} value={item.address}>{item.contact_name || item.address} ({item.message_count})</option>)}
      </select>}
      <form className="flex gap-1 items-center" onSubmit={event => { event.preventDefault(); setSearch(q.trim()); setOffset(0); }}>
        <Input type="search" value={q} onChange={event => setQ(event.target.value)} placeholder="Search messages" className="h-7 text-xs" />
        <Button size="sm" type="submit" variant="outline">Search</Button>
      </form>
      <Checkbox aria-label="Select all on this page" checked={allMarked} disabled={!rows.length} onCheckedChange={checked => sourceTable && mark(sourceTable.id, rows.map(row => row.id), checked === true)} />
      <span>{selected.size} selected</span>
      <Button size="sm" variant="outline" disabled={!selected.size} onClick={() => selectionStore.setState(() => new Map<string, string>())}>Clear</Button>
      <Button size="sm" variant="outline" disabled={selected.size !== 1 || ![...selected.values()].every(id => choices.find(choice => choice.id === id)?.kind === "normalized")} onClick={() => void openNote()}>Annotate</Button>
      <Button size="sm" disabled={!selected.size || busy} onClick={() => void runExport("print")}>Print preview</Button>
      <Button size="sm" variant="outline" disabled={!selected.size || busy} onClick={() => void runExport("file")}>Export file</Button>
      <Button size="sm" variant="outline" disabled={!selected.size || busy} onClick={() => void runExport("evidence")}>Evidence package</Button>
    </div>
    {noteDraft && <form className="flex items-center gap-2 p-2" onSubmit={event => { event.preventDefault(); void saveNote(); }}><Input aria-label="Notes" value={noteDraft.notes} onChange={event => setNoteDraft({...noteDraft, notes:event.target.value})} /><Button type="submit" size="sm">Save note</Button><Button type="button" size="sm" variant="outline" onClick={() => setNoteDraft(null)}>Cancel</Button></form>}
    {lastExport && <div className="flex flex-wrap items-center gap-2 p-2 border-b border-pw-border-subtle" role="status"><span>{lastExport.count} messages saved in temporary {lastExport.kind === "evidence" ? "version-pinned evidence" : "selection"} SQLite export.</span><a className="underline" href={`/v1/sms/exports/${encodeURIComponent(lastExport.id)}/pack`}>Download again</a><Button type="button" size="sm" variant="outline" onClick={() => void cleanupExport()}>Clean up temporary export</Button></div>}
    {exportError && <p role="alert" className="p-2">{exportError}</p>}
    {conversations.isError && raw && <p role="alert">{conversations.error.message}</p>}
    {messagePage.isLoading && <p className="p-3">Reading messages…</p>}
    {messagePage.isError && <p role="alert" className="p-3">{messagePage.error.message}</p>}
    {!messagePage.isFetching && sourceTable && !rows.length && !messagePage.isError && <p className="p-3">{raw && !thread ? "No conversation available." : "No matching messages."}</p>}
    <div className="overflow-auto max-h-[70vh]">
      <table className="w-full border-collapse text-left">
        <thead className="sticky top-0 bg-pw-surface">{table.getHeaderGroups().map(group => <tr key={group.id}>{group.headers.map(header => <th key={header.id} className="p-1 border-b border-pw-border-subtle whitespace-nowrap">{flexRender(header.column.columnDef.header, header.getContext())}</th>)}</tr>)}</thead>
        <tbody>{table.getRowModel().rows.map(row => <tr key={row.id} className="border-b border-pw-border-subtle align-top">{row.getVisibleCells().map(cell => <td key={cell.id} className="p-1 max-w-xl">{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>)}</tr>)}</tbody>
      </table>
    </div>
    <footer className="flex items-center gap-2 p-2">
      <Button variant="outline" size="sm" disabled={offset === 0 || messagePage.isFetching} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Previous</Button>
      <span>{rows.length ? offset + 1 : 0}–{offset + rows.length} {messagePage.data?.total != null ? `of ${messagePage.data.total}` : ""}</span>
      <Button variant="outline" size="sm" disabled={messagePage.data?.next_offset == null || messagePage.isFetching} onClick={() => setOffset(messagePage.data!.next_offset!)}>Next</Button>
    </footer>
  </section>;
}
