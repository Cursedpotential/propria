import { useState } from "react";
import { QueryClientProvider, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { Download, FileText, GitBranch, List, MessageSquare, Search } from "lucide-react";
import { CollapsibleText, BUBBLE_TEXT_LIMIT } from "@/components/sbv/collapsible-text";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { queryClient } from "@/lib/query-client";
import { ContextSourceMetadata, contextSourceTitle, useContextSource } from "./context-source-metadata";
import { contextOriginalUrl, readContextGeneration, readContextRecords, type ContextRecord, type ContextSelection, type NativeFields } from "@/lib/context-reader-client";

/** Render every platform's retained context records using the SBV reading presentation.
 * Inputs: exact canonical unit/occurrence/version and optional parser generation.
 * Outputs: attributed conversation, created works/tools, table and full native inspector.
 * Effects: bounded authorized reads only; no parse-on-read, imported preview handles,
 * identity lookup, evidence promotion, external media fetch or invented source identity.
 */
export function ContextMessageReader({ selection }: { selection: ContextSelection }) {
  const key = JSON.stringify([selection.unit_id, selection.occurrence_id, selection.version_id, selection.generation_id ?? null]);
  return <QueryClientProvider client={queryClient}><SelectedContextReader key={key} selection={selection} /></QueryClientProvider>;
}

/** Keep source metadata, generation metadata and paged native records independently inspectable. */
function SelectedContextReader({ selection }: { selection: ContextSelection }) {
  const identity = [selection.unit_id, selection.occurrence_id, selection.version_id, selection.generation_id ?? null];
  const source = useContextSource(selection);
  const generation = useQuery({ queryKey: ["context-reader", ...identity, "generation"], queryFn: ({ signal }) => readContextGeneration(selection, signal), enabled: !!selection.generation_id, retry: false, gcTime: 0 });
  const records = useInfiniteQuery({ queryKey: ["context-reader", ...identity, "records"], initialPageParam: -1, queryFn: ({ pageParam, signal }) => readContextRecords(selection, pageParam, 200, signal), getNextPageParam: page => page.next_after_ordinal ?? undefined, enabled: !!selection.generation_id, retry: false, gcTime: 0 });
  const [search, setSearch] = useState(""); const [branch, setBranch] = useState(""); const [kind, setKind] = useState("all"); const [view, setView] = useState("conversation"); const [inspectedId, setInspectedId] = useState("");
  const loaded = records.data?.pages.flatMap(page => page.items) || [];
  const branches = [...new Set(loaded.flatMap(record => record.branch_id ? [record.branch_id] : []))];
  const visible = loaded.filter(record => (!branch || record.branch_id === branch) && (kind === "all" || kind === "works" && isWork(record) || kind === "tools" && isTool(record)) && `${record.content || ""} ${speaker(record)} ${record.kind} ${record.native_id}`.toLocaleLowerCase().includes(search.toLocaleLowerCase()));
  const inspected = loaded.find(record => record.native_id === inspectedId);
  const error = source.error || generation.error || records.error;
  const warnings = [...new Set([...(source.data?.warnings ?? []), ...(generation.data?.warnings ?? []), ...(records.data?.pages.flatMap(page => page.warnings ?? []) ?? [])])];
  return <section className="space-y-4 rounded-lg border bg-background p-4" aria-label="Canonical source reader">
    <header className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-lg font-semibold">{String(contextSourceTitle(source.data))}</h2><p className="text-xs text-muted-foreground">{source.data?.source.source_kind.replaceAll("_", " ") || "Reading source metadata"}{source.data && ` · ${source.data.source.attribution.replaceAll("_", " ")}`}</p></div><a className="inline-flex items-center gap-2 text-sm underline" href={contextOriginalUrl(selection)} target="_blank" rel="noopener noreferrer"><Download size={15} />Open original</a></header>
    {error && <div role="alert" className="rounded border border-destructive/40 p-3 text-sm text-destructive">{error.message}<Button size="sm" variant="outline" className="ml-3" onClick={() => { void source.refetch(); if (selection.generation_id) { void generation.refetch(); void records.refetch(); } }}>Retry exact selection</Button></div>}
    {warnings.length > 0 && <div role="status" className="rounded border border-amber-500/50 bg-amber-50 p-3 text-xs text-amber-900 dark:bg-amber-950/30 dark:text-amber-200"><strong>The reader noticed a difference. The records are still shown.</strong><ul className="mt-1 list-disc pl-5">{warnings.map(warning => <li key={warning}>{warning}</li>)}</ul></div>}
    {!selection.generation_id ? <p className="py-10 text-center text-sm text-muted-foreground">The original is available independently of extraction. Select a retained generation to read its records.</p> : <>
      <div className="flex flex-wrap items-center gap-3"><div className="relative min-w-48 flex-1"><Search size={16} className="absolute left-3 top-2.5 text-muted-foreground" /><Input aria-label="Search loaded source records" className="pl-9" value={search} onChange={event => setSearch(event.target.value)} placeholder="Find text in loaded records…" /></div><label className="text-xs">Branch <select className="ml-2 rounded border bg-background p-2" value={branch} onChange={event => setBranch(event.target.value)}><option value="">All retained branches</option>{branches.map(value => <option key={value} value={value}>{value}</option>)}</select></label><select aria-label="Record category" className="rounded border bg-background p-2 text-xs" value={kind} onChange={event => setKind(event.target.value)}><option value="all">All records</option><option value="works">Created works and documents</option><option value="tools">Tool activity</option></select><Button size="sm" variant="outline" onClick={() => setView(view === "conversation" ? "table" : "conversation")}>{view === "conversation" ? <List size={15} /> : <MessageSquare size={15} />}{view === "conversation" ? "Table" : "Conversation"}</Button></div>
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground"><span>{visible.length} displayed / {loaded.length} loaded{records.hasNextPage ? " · more records available" : ""}</span><span>{[...new Set(loaded.map(speaker))].filter(Boolean).join(" · ")}</span></div>
      {records.isPending ? <p role="status" className="py-10 text-center">Reading retained records…</p> : !visible.length ? <p className="py-10 text-center text-muted-foreground">{loaded.length ? "No loaded records match these filters." : "This generation returned no records."}</p> : view === "table" ? <div className="overflow-auto rounded border"><table className="w-full text-left text-xs"><thead><tr className="border-b bg-muted/40"><th className="p-3">Order</th><th className="p-3">Participant / role</th><th className="p-3">Source time</th><th className="p-3">Content</th><th className="p-3">Details</th></tr></thead><tbody>{visible.map(record => <tr key={record.native_id} className="border-b align-top"><td className="p-3">{record.ordinal}</td><td className="p-3">{speaker(record) || (/message|sms|mms/i.test(record.kind) ? "Sender not recorded" : "—")}</td><td className="whitespace-nowrap p-3">{recordTime(record)}</td><td className="max-w-xl p-3"><CollapsibleText text={body(record)} limit={300} className="whitespace-pre-wrap break-words" /></td><td className="p-3"><button className="underline" onClick={() => setInspectedId(record.native_id)}>Inspect native record</button></td></tr>)}</tbody></table></div> : <div className="space-y-5 rounded border bg-muted/10 p-4">{visible.map(record => <NativeRecordBubble key={record.native_id} record={record} selection={selection} selected={inspectedId === record.native_id} onInspect={() => setInspectedId(record.native_id)} />)}</div>}
      {records.hasNextPage && <div className="text-center"><Button variant="outline" disabled={records.isFetchingNextPage} onClick={() => void records.fetchNextPage()}>{records.isFetchingNextPage ? "Reading more…" : "Load next 200 records"}</Button></div>}
    </>}
    {inspected && <aside className="rounded border bg-card p-4" aria-label="Native source record inspector"><div className="flex items-center justify-between"><h3 className="font-semibold">Native record {inspected.native_id}</h3><Button size="sm" variant="ghost" onClick={() => setInspectedId("")}>Close inspector</Button></div><dl className="mt-3 grid grid-cols-[max-content_1fr] gap-x-4 gap-y-2 text-xs"><dt>Kind / role</dt><dd>{inspected.kind} / {inspected.role || "Not supplied"}</dd><dt>Branch</dt><dd className="break-all">{inspected.branch_id || "No branch marker"}</dd><dt>Parent nodes</dt><dd className="break-all">{inspected.parent_native_ids.join(", ") || "None recorded"}</dd><dt>Source time</dt><dd>{recordTime(inspected)}</dd><dt>Known at</dt><dd>{inspected.known_at || "Unknown"}</dd></dl><CollapsibleText text={body(inspected)} limit={2000} className="my-4 whitespace-pre-wrap break-words text-sm leading-6" /><details><summary className="cursor-pointer text-xs font-medium">Complete native fields and source locator</summary><pre className="mt-3 max-h-[55vh] overflow-auto whitespace-pre-wrap break-all rounded bg-muted p-3 text-xs">{JSON.stringify(inspected, null, 2)}</pre></details></aside>}
    <details className="rounded border p-3"><summary className="cursor-pointer text-sm font-medium">Source metadata</summary><ContextSourceMetadata selection={selection} /></details>
  </section>;
}

/** Adapt SBV bubble alignment and full-text folding using explicit native direction only.
 * Input: complete native record. Output: readable body and explicit source inspector action.
 * Effects: none except user-opened authorized media; no legacy participant/preview API calls.
 */
function NativeRecordBubble({ record, selection, selected, onInspect }: { record: ContextRecord; selection: ContextSelection; selected: boolean; onInspect: () => void }) {
  const direction = text(record.native.direction); const sent = ["sent", "outgoing", "out"].includes(direction);
  const attachments = Array.isArray(record.native.attachments) ? record.native.attachments : Array.isArray(record.native.native_parts) ? record.native.native_parts : [];
  return <article className={`flex ${sent ? "justify-end" : "justify-start"}`} data-native-id={record.native_id} data-branch-id={record.branch_id || undefined}><div className={`w-full max-w-[88%] rounded-lg border p-3 ${sent ? "border-primary/30 bg-primary/5" : "bg-card"} ${selected ? "ring-2 ring-primary/40" : ""}`}>{record.warning && <p role="status" className="mb-2 rounded border border-amber-500/50 bg-amber-50 px-2 py-1 text-[11px] text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">{record.warning}</p>}<header className="mb-2 flex flex-wrap items-center gap-2 text-xs">{(speaker(record) || /message|sms|mms/i.test(record.kind)) && <strong>{speaker(record) || "Sender not recorded"}</strong>}{record.role && <span className="rounded bg-muted px-1.5 py-0.5">{record.role}</span>}<span className="ml-auto text-muted-foreground">{record.kind}</span></header>{body(record) ? <CollapsibleText text={body(record)} limit={BUBBLE_TEXT_LIMIT} className="whitespace-pre-wrap break-words text-sm leading-6" /> : <p className="text-xs text-muted-foreground">This native record has no text body.</p>}{attachments.length > 0 && <div className="mt-3 grid gap-2">{attachments.map((attachment, index) => <NativeAttachment key={index} value={attachment} selection={selection} />)}</div>}<footer className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground"><span>{recordTime(record)} · source order {record.ordinal}</span><button className="inline-flex items-center gap-1 underline" onClick={onInspect}><FileText size={12} />Native details</button></footer>{record.branch_id && <p className="mt-2 flex items-center gap-1 break-all text-[10px] text-muted-foreground"><GitBranch size={11} />{record.branch_id}</p>}</div></article>;
}

/** Show only explicitly returned media references on the authorized canonical reader origin. */
function NativeAttachment({ value, selection }: { value: unknown; selection: ContextSelection }) {
  const attachment = object(value); const label = text(attachment.filename) || text(attachment.name) || text(attachment.media_type) || "Retained native part";
  const href = mediaHref(text(attachment.href) || text(attachment.url), selection);
  const type = text(attachment.media_type) || text(attachment.content_type);
  return <details className="rounded border p-2 text-xs"><summary className="cursor-pointer">{label}</summary>{href ? <div className="mt-2 space-y-2">{type.startsWith("image/") ? <img loading="lazy" src={href} alt={label} className="max-h-80 max-w-full object-contain" /> : type.startsWith("audio/") ? <audio controls preload="none" src={href} /> : type.startsWith("video/") ? <video controls preload="none" src={href} className="max-h-80 max-w-full" /> : null}<a className="block underline" href={href} target="_blank" rel="noopener noreferrer">Open retained attachment</a></div> : <p className="mt-2 break-all text-muted-foreground">{text(attachment.source_ref) || text(attachment.locator_ref) || text(attachment.path) || "No authorized materialized attachment URL was returned."}</p>}<details className="mt-2"><summary>Native part fields</summary><pre className="mt-2 overflow-auto whitespace-pre-wrap break-all">{JSON.stringify(value, null, 2)}</pre></details></details>;
}

/** Accept only same-origin canonical reader URLs retaining the selected source identity. */
function mediaHref(raw: string, selection: ContextSelection): string | null {
  if (!raw) return null;
  try { const url = new URL(raw, window.location.origin); if (url.origin !== window.location.origin || !url.pathname.startsWith("/api/context-reader/") || url.username || url.password) return null; for (const key of ["unit_id", "occurrence_id", "version_id"] as const) if (url.searchParams.get(key) !== selection[key]) return null; if (url.searchParams.has("generation_id") && url.searchParams.get("generation_id") !== selection.generation_id) return null; return `${url.pathname}${url.search}`; } catch { return null; }
}

function object(value: unknown): NativeFields { return value && typeof value === "object" && !Array.isArray(value) ? value as NativeFields : {}; }
function text(value: unknown): string { return typeof value === "string" ? value : ""; }
/** Present only explicitly retained participant/author fields; never resolve or mint an identity. */
function speaker(record: ContextRecord): string {
  const native = record.native;
  const sender = object(native.sender);
  const author = object(native.author);
  const sbv = object(native.sbv_record);
  const fields = object(native.fields);
  return text(native.sender_name) || text(sender.name) || text(author.name) || text(native.sender)
    || text(native.author) || text(sbv.Sender) || text(fields.sender) || record.role || "";
}
/** Preserve source time precision and unresolved native date expressions. */
function recordTime(record: ContextRecord): string { return record.occurred_at || (record.raw_time ? `Native time: ${record.raw_time}` : "Time unknown"); }
/** Read literal text from supported native body shapes while preserving the complete native payload. */
function body(record: ContextRecord): string { if (typeof record.content === "string") return record.content; if (typeof record.native.text === "string") return record.native.text; if (typeof record.native.content === "string") return record.native.content; if (Array.isArray(record.native.content)) return record.native.content.map(value => text(object(value).text)).filter(Boolean).join("\n"); return ""; }

/** Identify explicit work/tool markers without inferring derived facts from message prose. */
function isWork(record: ContextRecord): boolean { return /artifact|created_work|code|document|canvas/.test(record.kind) || Array.isArray(record.native.artifacts) || Array.isArray(record.native.created_works) || Boolean(record.native.created_work); }
function isTool(record: ContextRecord): boolean { return /tool|function/.test(`${record.kind} ${record.role || ""}`) || Array.isArray(record.native.tool_calls) || Boolean(record.native.tool_call || record.native.function_call || record.native.tool_use); }
