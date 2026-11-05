import { useState, type MouseEvent } from "react";
import { QueryClientProvider, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { CollapsibleText } from "@/components/sbv/collapsible-text";
import { MessageBubbleContent } from "@/components/sbv/message-bubble";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { queryClient } from "@/lib/query-client";
import { ContextSourceMetadata, contextSourceTitle, useContextSource } from "./context-source-metadata";
import { contextOriginalUrl, contextRecordOriginalUrl, readContextGeneration, readContextRecordOriginal, readContextRecords, type ContextRecord, type ContextSelection, type NativeFields } from "@/lib/context-reader-client";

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

const categories = [
  { value: "all", label: "All" },
  { value: "works", label: "Created works" },
  { value: "tools", label: "Tool activity" },
] as const;

function SelectedContextReader({ selection }: { selection: ContextSelection }) {
  const identity = [selection.unit_id, selection.occurrence_id, selection.version_id, selection.generation_id ?? null];
  const source = useContextSource(selection);
  const generation = useQuery({
    queryKey: ["context-reader", ...identity, "generation"],
    queryFn: ({ signal }) => readContextGeneration(selection, signal),
    enabled: !!selection.generation_id, retry: false, gcTime: 0,
  });
  const records = useInfiniteQuery({
    queryKey: ["context-reader", ...identity, "records"],
    initialPageParam: -1,
    queryFn: ({ pageParam, signal }) => readContextRecords(selection, pageParam, 200, signal),
    getNextPageParam: page => page.next_after_ordinal ?? undefined,
    enabled: !!selection.generation_id, retry: false, gcTime: 0,
  });
  const [search, setSearch] = useState("");
  const [branch, setBranch] = useState("");
  const [showBranches, setShowBranches] = useState(false);
  const [kind, setKind] = useState<(typeof categories)[number]["value"]>("all");
  const [view, setView] = useState<"conversation" | "table">("conversation");
  const [ordinal, setOrdinal] = useState<number>();
  const [showMetadata, setShowMetadata] = useState(false);
  const loaded = records.data?.pages.flatMap(page => page.items) ?? [];
  const branches = [...new Set(loaded.flatMap(record => record.branch_id ? [record.branch_id] : []))];
  const term = search.trim().toLocaleLowerCase();
  const visible = loaded.filter(record =>
    (!branch || record.branch_id === branch)
    && (kind === "all" || kind === "works" && isWork(record) || kind === "tools" && isTool(record))
    && [body(record), speaker(record), record.kind, record.native_id].some(value => value.toLocaleLowerCase().includes(term)),
  );
  const inspected = visible.find(record => record.ordinal === ordinal) ?? visible[0];
  const error = source.error || generation.error || records.error;
  const warnings = [...new Set([
    ...(source.data?.warnings ?? []),
    ...(generation.data?.warnings ?? []),
    ...(records.data?.pages.flatMap(page => page.warnings ?? []) ?? []),
  ])];

  return <section className="context-reader grid min-w-0 gap-4 bg-background p-4 text-foreground md:p-6" aria-label="Source reader">
    <header className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
      <div className="min-w-0">
        <p className="text-xs font-medium text-muted-foreground">Source reader</p>
        <h1 className="break-words text-2xl font-semibold">{String(contextSourceTitle(source.data))}</h1>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" aria-expanded={showMetadata} onClick={() => setShowMetadata(!showMetadata)}>Metadata</Button>
        <Button asChild size="sm" variant="outline"><a href={contextOriginalUrl(selection)} target="_blank" rel="noopener noreferrer">Open original</a></Button>
      </div>
    </header>
    {showMetadata && <aside className="rounded border bg-card" aria-label="Metadata"><ContextSourceMetadata selection={selection} /></aside>}
    {error && <div role="alert" className="rounded border border-destructive/40 p-3 text-sm text-destructive">
      {error.message}
      <Button size="sm" variant="outline" className="ml-3" onClick={() => {
        void source.refetch();
        if (selection.generation_id) {
          void generation.refetch();
          void records.refetch();
        }
      }}>Retry</Button>
    </div>}
    {warnings.length > 0 && <ul role="status" className="list-disc rounded border border-amber-600/50 py-2 pl-7 text-xs">
      {warnings.map(warning => <li key={warning}>{warning}</li>)}
    </ul>}
    {!selection.generation_id ? <p className="py-8 text-sm text-muted-foreground">Open the original file or choose a processed version to read its records.</p> : <>
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative min-w-44 flex-1">
          <Search size={15} className="pointer-events-none absolute left-3 top-2.5 text-muted-foreground" />
          <Input type="search" aria-label="Find in loaded records" className="pl-9" value={search} onChange={event => setSearch(event.target.value)} placeholder="Find in loaded records" />
        </div>
        <div className="flex flex-wrap gap-1" role="group" aria-label="Record category">
          {categories.map(category => <Button key={category.value} size="sm" variant={kind === category.value ? "default" : "outline"}
            aria-pressed={kind === category.value} onClick={() => setKind(category.value)}>{category.label}</Button>)}
          {branches.length > 1 && <Button size="sm" variant="outline" aria-expanded={showBranches} onClick={() => setShowBranches(!showBranches)}>
            {branch ? `Branch ${branches.indexOf(branch) + 1}` : "Branches"}
          </Button>}
        </div>
        <div className="flex gap-1" role="group" aria-label="Reading view">
          <Button size="sm" variant={view === "conversation" ? "default" : "outline"} aria-pressed={view === "conversation"} onClick={() => setView("conversation")}>Conversation</Button>
          <Button size="sm" variant={view === "table" ? "default" : "outline"} aria-pressed={view === "table"} onClick={() => setView("table")}>Table</Button>
        </div>
      </div>
      {showBranches && branches.length > 1 && <div className="flex flex-wrap gap-1" role="group" aria-label="Conversation branches">
        <Button size="sm" variant={!branch ? "default" : "outline"} aria-pressed={!branch} onClick={() => setBranch("")}>All branches</Button>
        {branches.map((id, index) => <Button key={id} size="sm" variant={branch === id ? "default" : "outline"} title={id} aria-pressed={branch === id}
          onClick={() => setBranch(id)}>Branch {index + 1}</Button>)}
      </div>}
      {records.isPending ? <p role="status" className="py-8 text-center">Reading messages…</p> : !visible.length
        ? <p className="py-8 text-center text-muted-foreground">{loaded.length ? "No loaded records match these filters." : "There are no records in this version."}</p>
        : <div className="max-h-[min(36rem,42dvh)] overflow-auto rounded border bg-card" aria-label="Loaded records">
          {view === "table" ? <table className="w-full text-left text-sm">
            <thead className="sticky top-0 z-10 bg-muted"><tr>
              <th className="px-3 py-2">Sender</th><th className="px-3 py-2">Time</th><th className="px-3 py-2">Message</th>
            </tr></thead>
            <tbody>{visible.map(record => <tr key={record.ordinal}
              className={`cursor-pointer border-b align-top hover:bg-accent ${inspected?.ordinal === record.ordinal ? "bg-accent" : ""}`}
              onClick={event => selectRecord(event, () => setOrdinal(record.ordinal))}>
              <td className="px-3 py-2"><button type="button" className="text-left font-medium" aria-pressed={inspected?.ordinal === record.ordinal}
                aria-label={`Inspect record ${record.ordinal}, ${recordSender(record)}`} onClick={() => setOrdinal(record.ordinal)}>{recordSender(record)}</button></td>
              <td className="whitespace-nowrap px-3 py-2">{recordTime(record)}</td>
              <td className="max-w-xl px-3 py-2"><CollapsibleText text={body(record)} limit={300} className="whitespace-pre-wrap break-words" /></td>
            </tr>)}</tbody>
          </table> : <div className="space-y-2 p-3">
            {visible.map(record => <NativeRecordBubble key={record.ordinal} record={record} selection={selection}
              selected={inspected?.ordinal === record.ordinal} onInspect={() => setOrdinal(record.ordinal)} />)}
          </div>}
        </div>}
      {records.hasNextPage && <div className="flex items-center justify-between gap-2">
        <span className="text-xs text-muted-foreground">{visible.length} shown · {loaded.length} loaded</span>
        <Button size="sm" variant="outline" disabled={records.isFetchingNextPage} onClick={() => void records.fetchNextPage()}>
          {records.isFetchingNextPage ? "Reading more…" : "Load more"}
        </Button>
      </div>}
      {inspected && <RecordInspector key={inspected.ordinal} record={inspected} selection={selection} />}
    </>}
  </section>;
}

function RecordInspector({ record, selection }: { record: ContextRecord; selection: ContextSelection }) {
  const [view, setView] = useState<"compare" | "json" | "provenance">("compare");
  const retained = view === "compare" ? sourcePreview(record) : null;
  const rawArtifact = object(object(record.native.sbv_record).RawLocator).StorageClass === "surrealfs_chunked";
  const raw = useQuery({
    queryKey: ["context-reader", selection, record.ordinal, "original-record"],
    queryFn: ({ signal }) => readContextRecordOriginal(selection, record.ordinal, signal),
    enabled: view === "compare" && rawArtifact && !retained, retry: false,
  });
  const { native, locator, warning, ...normalized } = record;
  return <section className="min-w-0 rounded border bg-card" aria-label="Record inspector">
    <header className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2">
      <div className="min-w-0">
        <h2 className="font-semibold">{recordSender(record)}</h2>
        <p className="text-xs text-muted-foreground">{recordTime(record)}</p>
      </div>
      <div className="flex flex-wrap gap-1" role="group" aria-label="Record preview">
        <Button size="sm" variant={view === "compare" ? "default" : "outline"} aria-pressed={view === "compare"} onClick={() => setView("compare")}>Side by side</Button>
        <Button size="sm" variant={view === "json" ? "default" : "outline"} aria-pressed={view === "json"} onClick={() => setView("json")}>JSON</Button>
        <Button size="sm" variant={view === "provenance" ? "default" : "outline"} aria-pressed={view === "provenance"} onClick={() => setView("provenance")}>Provenance</Button>
      </div>
    </header>
    {warning && <p role="status" className="border-b px-4 py-2 text-xs">{warning}</p>}
    {view === "compare" ? <div className="grid divide-y md:grid-cols-2 md:divide-x md:divide-y-0">
      <div className="min-w-0 p-4">
        <h3 className="mb-2 text-sm font-semibold">Normalized record</h3>
        <div className="max-h-[35dvh] overflow-auto whitespace-pre-wrap break-words text-sm leading-relaxed">{body(record) || "No text body"}</div>
      </div>
      <div className="min-w-0 p-4">
        <h3 className="mb-2 text-sm font-semibold">Original record</h3>
        {retained ? <>
          <p className="mb-2 text-xs text-muted-foreground">{retained.label}</p>
          <RecordText text={retained.text} />
        </> : rawArtifact ? <div className="space-y-2">
          {raw.isPending && <p role="status" className="text-sm">Reading original record…</p>}
          {raw.isError && <div role="alert" className="space-y-2 text-sm"><p>{raw.error.message}</p>
            <Button size="sm" variant="outline" onClick={() => void raw.refetch()}>Retry</Button></div>}
          {raw.data && <><RecordText text={raw.data.content} />
            {raw.data.truncated && <p className="text-xs">Preview shows the first 256 KiB.</p>}</>}
          <a className="text-sm text-primary underline" href={contextRecordOriginalUrl(selection, record.ordinal)}>Download record</a>
        </div> : <>
          <p className="mb-2 text-xs text-muted-foreground">Retained source fields</p>
          <JsonPreview value={native} />
        </>}
      </div>
    </div> : view === "json" ? <div className="grid gap-4 p-4 md:grid-cols-2">
      <div className="min-w-0"><h3 className="mb-2 text-sm font-semibold">Normalized JSON</h3><JsonPreview value={{ ...normalized, sender: speaker(record) || null }} /></div>
      <div className="min-w-0"><h3 className="mb-2 text-sm font-semibold">Source JSON</h3><JsonPreview value={native} /></div>
    </div> : <div className="space-y-2 p-4">
      <a className="text-sm text-primary underline" href={contextOriginalUrl(selection)} target="_blank" rel="noopener noreferrer">Open original</a>
      <JsonPreview value={locator} />
    </div>}
  </section>;
}

function RecordText({ text }: { text: string }) {
  return <pre className="max-h-[35dvh] overflow-auto whitespace-pre-wrap break-words rounded bg-muted p-3 text-xs">{text}</pre>;
}

function JsonPreview({ value }: { value: unknown }) {
  return <RecordText text={JSON.stringify(value, null, 2)} />;
}

/** Preview retained SBV source bytes or the DuckDB row representation without fetching another object. */
function sourcePreview(record: ContextRecord): { label: string; text: string } | null {
  const raw = text(object(record.native.sbv_record).Raw);
  if (raw) {
    try {
      const bytes = Uint8Array.from(atob(raw), char => char.charCodeAt(0));
      return { label: "Original record bytes (UTF-8)", text: new TextDecoder("utf-8", { fatal: true }).decode(bytes) };
    } catch {
      return { label: "Original record bytes (base64)", text: raw };
    }
  }
  const retained = object(record.native.elt_row).stored_bytes;
  return typeof retained === "string" ? { label: "Retained DuckDB source row", text: retained } : null;
}

/** Let attachments and text expansion handle their own clicks inside selectable rows. */
function selectRecord(event: MouseEvent<HTMLElement>, select: () => void) {
  if (event.defaultPrevented || !(event.target instanceof Element)) return;
  const control = event.target.closest("a, button, summary, input, audio, video");
  if (control && control !== event.currentTarget) return;
  if (window.getSelection()?.toString()) return;
  select();
}

/** Use the SBV bubble with the retained sender, direction and source time. */
function NativeRecordBubble({ record, selection, selected, onInspect }: { record: ContextRecord; selection: ContextSelection; selected: boolean; onInspect: () => void }) {
  const sbv = object(record.native.sbv_record);
  const metadata = object(sbv.Metadata);
  const explicitDirection = text(record.native.direction);
  const smsType = metadata.type;
  const direction = ["sent", "outgoing", "out"].includes(explicitDirection) || smsType === 2 || smsType === "2" ? "out"
    : ["received", "incoming", "in"].includes(explicitDirection) || smsType === 1 || smsType === "1" ? "in" : "unknown";
  const attachments = Array.isArray(record.native.attachments) ? record.native.attachments
    : Array.isArray(record.native.native_parts) ? record.native.native_parts
    : Array.isArray(sbv.Attachments) ? sbv.Attachments : [];
  const content = body(record);
  return <article data-native-id={record.native_id} data-branch-id={record.branch_id || undefined}
    className={`cursor-pointer rounded px-2 py-1 hover:bg-accent/60 ${selected ? "bg-accent/60" : ""}`}
    onClick={event => selectRecord(event, onInspect)}>
    <MessageBubbleContent direction={direction} body={content} senderLabel={recordSender(record)} messageId={record.native_id}
      footer={<footer className={`mt-2 flex items-center justify-between gap-3 text-[11px] ${direction === "out" ? "text-primary-foreground/80" : "text-muted-foreground"}`}>
        <time dateTime={record.occurred_at ?? undefined}>{recordTime(record)}</time>
        <button type="button" className="rounded px-1 hover:underline focus-visible:underline" aria-label={`Inspect record ${record.ordinal}, ${recordSender(record)}`}
          aria-pressed={selected} onClick={onInspect}>#{record.ordinal}</button>
      </footer>}>
      {record.warning && <p role="status" className="mt-2 rounded border border-amber-500/50 p-2 text-xs">{record.warning}</p>}
      {!content && <p className="text-xs">No text body</p>}
      {attachments.length > 0 && <div className="mt-3 grid gap-2">{attachments.map((attachment, index) => <NativeAttachment key={index} value={attachment} selection={selection} />)}</div>}
    </MessageBubbleContent>
  </article>;
}

function recordSender(record: ContextRecord) {
  return speaker(record) || (/message|sms|mms/i.test(record.kind) ? "Sender not recorded" : record.kind.replaceAll("_", " "));
}

/** Show only explicitly returned media references on the authorized canonical reader origin. */
function NativeAttachment({ value, selection }: { value: unknown; selection: ContextSelection }) {
  const attachment = object(value); const label = text(attachment.filename) || text(attachment.name) || text(attachment.OriginalName) || text(attachment.media_type) || text(attachment.MIME) || "Retained native part";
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
