import { useState, type MouseEvent } from "react";
import { QueryClientProvider, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ContextOriginalPreview, sourceFilename } from "./context-original-preview";
import { Search } from "lucide-react";
import { CollapsibleText } from "@/components/sbv/collapsible-text";
import { MessageBubbleContent } from "@/components/sbv/message-bubble";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { matchesContextConversation, orderedContextConversation } from "@/lib/context-conversation";
import { queryClient } from "@/lib/query-client";
import { buildSbvViewerUrl, openSbvForReview } from "@/lib/sbv-viewer-link";
import { packageProcessParam } from "@/lib/intake-client";
import { ContextSourceMetadata, contextSourceTitle, useContextSource } from "./context-source-metadata";
import {
  contextOriginalUrl,
  contextReaderKey,
  contextRecordOriginalUrl,
  readContextGeneration,
  readContextRecordOriginal,
  readContextRecords,
  type ContextRecord,
  type ContextSelection,
  type NativeFields,
} from "@/lib/context-reader-client";

/** Render every platform's retained context records using the SBV reading presentation.
 * Inputs: exact canonical unit/occurrence/version and optional parser generation.
 * Outputs: attributed conversation, created works/tools, table and full native inspector.
 * Effects: bounded authorized reads only; no parse-on-read, imported preview handles,
 * identity lookup, evidence promotion, external media fetch or invented source identity.
 */
type ReaderProps = {
  selection: ContextSelection;
  conversationId?: string;
  startOrdinal?: number;
  selectedOrdinal?: number;
  onSelectRecord?: (ordinal: number) => void;
};

export function ContextMessageReader(props: ReaderProps) {
  const { selection } = props;
  const key = JSON.stringify([contextReaderKey(selection), props.conversationId ?? null, props.startOrdinal ?? null]);
  return (
    <QueryClientProvider client={queryClient}>
      <SelectedContextReader key={key} {...props} />
    </QueryClientProvider>
  );
}

const categories = [
  { value: "all", label: "All" },
  { value: "works", label: "Created works" },
  { value: "tools", label: "Tool activity" },
] as const;

function SelectedContextReader({
  selection,
  conversationId,
  startOrdinal,
  selectedOrdinal,
  onSelectRecord,
}: ReaderProps) {
  const identity = contextReaderKey(selection);
  const source = useContextSource(selection);
  const humanMessages = source.data?.source?.source_kind === "human_messaging";
  const [mode, setMode] = useState<"original" | "ingested" | "both">(selection.generation_id ? "both" : "original");
  const generation = useQuery({
    queryKey: [...identity, "generation"],
    queryFn: ({ signal }) => readContextGeneration(selection, signal),
    enabled: !!selection.generation_id && !selection.p2_workflow_id,
    retry: false,
    gcTime: 0,
  });
  const records = useInfiniteQuery({
    queryKey: [...identity, "records", conversationId ?? null, startOrdinal ?? null],
    initialPageParam: startOrdinal !== undefined ? Math.max(-1, startOrdinal - 1) : -1,
    queryFn: ({ pageParam, signal }) => readContextRecords(selection, pageParam, 200, signal),
    getNextPageParam: (page) => page.next_after_ordinal ?? undefined,
    enabled: !!selection.generation_id && mode !== "original",
    retry: false,
    gcTime: 0,
  });
  const [search, setSearch] = useState("");
  const [branch, setBranch] = useState("");
  const [showBranches, setShowBranches] = useState(false);
  const [kind, setKind] = useState<(typeof categories)[number]["value"]>("all");
  const [view, setView] = useState<"conversation" | "table">("conversation");
  const [localOrdinal, setLocalOrdinal] = useState<number>();
  const ordinal = selectedOrdinal ?? localOrdinal;
  function selectOrdinal(next: number) {
    setLocalOrdinal(next);
    onSelectRecord?.(next);
  }
  const [showMetadata, setShowMetadata] = useState(false);
  const loaded = orderedContextConversation(records.data?.pages.flatMap((page) => page.items) ?? [], conversationId);
  const branches = [...new Set(loaded.flatMap((record) => (record.branch_id ? [record.branch_id] : [])))];
  const term = search.trim().toLocaleLowerCase();
  const visible = loaded.filter(
    (record) =>
      (!branch || record.branch_id === branch) &&
      (kind === "all" || (kind === "works" && isWork(record)) || (kind === "tools" && isTool(record))) &&
      [body(record), speaker(record), record.kind, record.native_id].some((value) =>
        value.toLocaleLowerCase().includes(term)
      )
  );
  const loadedSelection = visible.find((record) => record.ordinal === ordinal);
  const pinnedSelection = loaded.find((record) => record.ordinal === ordinal);
  const selectedRecord = useQuery({
    queryKey: [...identity, "selected-record", ordinal, conversationId ?? null],
    queryFn: async ({ signal }) => {
      const page = await readContextRecords(selection, ordinal! - 1, 1, signal);
      const record = page.items[0];
      if (record?.ordinal !== ordinal || !matchesContextConversation(record, conversationId))
        throw new Error("This record is unavailable in the selected conversation and processing version.");
      return record;
    },
    enabled:
      mode !== "original" &&
      !!selection.generation_id &&
      ordinal !== undefined &&
      !records.isPending &&
      !pinnedSelection,
    retry: false,
    gcTime: 0,
  });
  const inspected =
    humanMessages && ordinal !== undefined
      ? (pinnedSelection ?? selectedRecord.data)
      : (loadedSelection ??
        selectedRecord.data ??
        (ordinal === undefined || !!term || !!branch || kind !== "all" ? visible[0] : undefined));
  const error = source.error || generation.error || records.error;
  // Stored human messages open in the real SBV viewer with the same four pins (and the conversation of the record Matt selected)
  const sbvViewerUrl = humanMessages
    ? buildSbvViewerUrl(selection, ordinal, import.meta.env.VITE_SBV_WEB_ORIGIN)
    : null;
  const sbvWorkflow = new URLSearchParams(window.location.search).get(packageProcessParam(selection.unit_id));
  const warnings = [
    ...new Set([
      ...(source.data?.warnings ?? []),
      ...(generation.data?.warnings ?? []),
      ...(records.data?.pages.flatMap((page) => page.warnings ?? []) ?? []),
    ]),
  ];

  return (
    <section
      className="context-reader grid min-w-0 gap-4 bg-pw-canvas p-4 text-pw-text-primary md:p-6"
      aria-label="Source reader"
    >
      <header className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <div className="min-w-0">
          <p className="text-xs font-medium text-pw-text-muted">{humanMessages ? "Messages" : "Source reader"}</p>
          <h2 className="break-words text-lg font-semibold">
            {String(contextSourceTitle(source.data, source.data ? sourceFilename(source.data.source) : undefined))}
          </h2>
          {source.data?.catalog.review_state === "pending_p2" && (
            <p className="text-xs text-pw-text-muted">Draft generation · P2 review</p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="outline"
            aria-expanded={showMetadata}
            onClick={() => setShowMetadata(!showMetadata)}
          >
            Metadata
          </Button>
          <Button asChild size="sm" variant="outline">
            <a href={contextOriginalUrl(selection)} target="_blank" rel="noopener noreferrer">
              {humanMessages ? "Open original" : "Open original file"}
            </a>
          </Button>
          {sbvViewerUrl && (
            <Button asChild size="sm" variant="outline">
              <a
                href={sbvViewerUrl}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(event) => {
                  if (
                    sbvWorkflow &&
                    !event.ctrlKey &&
                    !event.metaKey &&
                    !event.shiftKey &&
                    !event.altKey &&
                    openSbvForReview(sbvViewerUrl, selection, sbvWorkflow)
                  )
                    event.preventDefault();
                }}
                data-testid="open-in-sbv-viewer"
                aria-label="Read file in SBV"
              >
                Read file
              </a>
            </Button>
          )}
        </div>
      </header>
      {selection.generation_id && (
        <div className="flex flex-wrap gap-2" role="group" aria-label="Reader mode">
          {(
            [
              ["original", humanMessages ? "Original" : "Original file"],
              ["ingested", humanMessages ? "Readable" : "Ingested view"],
              ["both", humanMessages ? "Twin" : "Side by side"],
            ] as const
          ).map(([value, label]) => (
            <Button
              key={value}
              size="sm"
              variant={mode === value ? "default" : "outline"}
              aria-pressed={mode === value}
              onClick={() => setMode(value)}
            >
              {label}
            </Button>
          ))}
        </div>
      )}
      {showMetadata && (
        <aside className="rounded-pw-control border bg-pw-surface" aria-label="Metadata">
          <ContextSourceMetadata selection={selection} />
        </aside>
      )}
      {error && (
        <div role="alert" className="rounded-pw-control border border-pw-danger/40 p-3 text-sm text-pw-danger">
          {error.message}
          <Button
            size="sm"
            variant="outline"
            className="ml-3"
            onClick={() => {
              void source.refetch();
              if (selection.generation_id) {
                if (!selection.p2_workflow_id) void generation.refetch();
                void records.refetch();
              }
            }}
          >
            Retry
          </Button>
        </div>
      )}
      {warnings.length > 0 && (
        <ul role="status" className="list-disc rounded-pw-control border border-pw-attention/50 py-2 pl-7 text-xs">
          {warnings.map((warning) => (
            <li key={warning}>{warning}</li>
          ))}
        </ul>
      )}
      <div
        className={`grid min-w-0 gap-4${mode === "both" ? (humanMessages ? " lg:grid-cols-2" : " context-reader-pair") : ""}`}
      >
        {mode !== "original" && selection.generation_id && (
          <div className="grid min-w-0 content-start gap-3 rounded-pw-control border bg-pw-surface p-4">
            <h3 className="text-sm font-semibold">{humanMessages ? "Readable messages" : "Ingested conversation"}</h3>
            <div className="flex flex-wrap items-center gap-3">
              <div className="relative min-w-44 flex-1">
                <Search size={15} className="pointer-events-none absolute left-3 top-2.5 text-pw-text-muted" />
                <Input
                  type="search"
                  aria-label="Find in loaded records"
                  className="pl-9"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Find in loaded records"
                />
              </div>
              {!humanMessages && (
                <div className="flex flex-wrap gap-1" role="group" aria-label="Record category">
                  {categories.map((category) => (
                    <Button
                      key={category.value}
                      size="sm"
                      variant={kind === category.value ? "default" : "outline"}
                      aria-pressed={kind === category.value}
                      onClick={() => setKind(category.value)}
                    >
                      {category.label}
                    </Button>
                  ))}
                  {branches.length > 1 && (
                    <Button
                      size="sm"
                      variant="outline"
                      aria-expanded={showBranches}
                      onClick={() => setShowBranches(!showBranches)}
                    >
                      {branch ? `Branch ${branches.indexOf(branch) + 1}` : "Branches"}
                    </Button>
                  )}
                </div>
              )}
              <div className="flex gap-1" role="group" aria-label="Reading view">
                <Button
                  size="sm"
                  variant={view === "conversation" ? "default" : "outline"}
                  aria-pressed={view === "conversation"}
                  onClick={() => setView("conversation")}
                >
                  Conversation
                </Button>
                <Button
                  size="sm"
                  variant={view === "table" ? "default" : "outline"}
                  aria-pressed={view === "table"}
                  onClick={() => setView("table")}
                >
                  Table
                </Button>
              </div>
            </div>
            {showBranches && branches.length > 1 && (
              <div className="flex flex-wrap gap-1" role="group" aria-label="Conversation branches">
                <Button
                  size="sm"
                  variant={!branch ? "default" : "outline"}
                  aria-pressed={!branch}
                  onClick={() => setBranch("")}
                >
                  All branches
                </Button>
                {branches.map((id, index) => (
                  <Button
                    key={id}
                    size="sm"
                    variant={branch === id ? "default" : "outline"}
                    title={id}
                    aria-pressed={branch === id}
                    onClick={() => setBranch(id)}
                  >
                    Branch {index + 1}
                  </Button>
                ))}
              </div>
            )}
            {records.isPending ? (
              <p role="status" className="py-8 text-center">
                Reading messages…
              </p>
            ) : !visible.length ? (
              <p className="py-8 text-center text-pw-text-muted">
                {loaded.length ? "No loaded records match these filters." : "There are no records in this version."}
              </p>
            ) : (
              <div
                className="max-h-[min(36rem,42dvh)] overflow-auto rounded-pw-control border bg-pw-surface"
                aria-label="Loaded records"
              >
                {view === "table" ? (
                  <table className="w-full text-left text-sm">
                    <thead className="sticky top-0 z-10 bg-pw-surface-tile">
                      <tr>
                        <th className="px-3 py-2">Sender</th>
                        <th className="px-3 py-2">Time</th>
                        <th className="px-3 py-2">Message</th>
                      </tr>
                    </thead>
                    <tbody>
                      {visible.map((record) => (
                        <tr
                          key={record.ordinal}
                          className={`cursor-pointer border-b align-top hover:bg-pw-surface-hover ${inspected?.ordinal === record.ordinal ? "bg-pw-surface-hover" : ""}`}
                          aria-selected={inspected?.ordinal === record.ordinal}
                          onClick={(event) => selectRecord(event, () => selectOrdinal(record.ordinal))}
                        >
                          <td className="px-3 py-2">
                            <button
                              type="button"
                              className="text-left font-medium"
                              aria-pressed={inspected?.ordinal === record.ordinal}
                              aria-label={`Inspect record ${record.ordinal}, ${recordSender(record)}`}
                              onClick={() => selectOrdinal(record.ordinal)}
                            >
                              {recordSender(record)}
                            </button>
                          </td>
                          <td className="whitespace-nowrap px-3 py-2">{recordTime(record)}</td>
                          <td className="max-w-xl px-3 py-2">
                            <CollapsibleText
                              text={body(record)}
                              limit={300}
                              className="whitespace-pre-wrap break-words"
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <div className="space-y-2 p-3">
                    {visible.map((record) => (
                      <NativeRecordBubble
                        key={record.ordinal}
                        record={record}
                        selection={selection}
                        selected={inspected?.ordinal === record.ordinal}
                        onInspect={() => selectOrdinal(record.ordinal)}
                      />
                    ))}
                  </div>
                )}
              </div>
            )}
            {records.hasNextPage && (
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs text-pw-text-muted">
                  {visible.length} shown · {loaded.length} loaded
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={records.isFetchingNextPage}
                  onClick={() => void records.fetchNextPage()}
                >
                  {records.isFetchingNextPage ? "Reading more…" : "Load more"}
                </Button>
              </div>
            )}
            {selectedRecord.isError && (
              <p role="alert" className="text-sm">
                {selectedRecord.error.message}
              </p>
            )}
            {inspected &&
              (humanMessages ? (
                <MessageRecordInspector record={inspected} selection={selection} />
              ) : (
                <RecordInspector key={inspected.ordinal} record={inspected} selection={selection} />
              ))}
          </div>
        )}
        {mode !== "ingested" && source.data && (
          <ContextOriginalPreview
            selection={selection}
            source={source.data.source}
            parserId={(records.data?.pages[0] ?? generation.data)?.generation.parser_id}
          />
        )}
      </div>
    </section>
  );
}

/** Compare two representations of one retained message using its original record locator. */
function MessageRecordInspector({ record, selection }: { record: ContextRecord; selection: ContextSelection }) {
  const [view, setView] = useState<"original" | "json" | "twin">("json");
  const { native, locator, warning, ...normalized } = record;
  const exactLocation = !warning && locator.kind === "sbv_source_position";
  const retained = exactLocation ? sourcePreview(record) : null;
  const hasArtifact =
    exactLocation && object(object(native.sbv_record).RawLocator).StorageClass === "surrealfs_chunked";
  const raw = useQuery({
    queryKey: ["context-reader", selection, record.ordinal, "original-record"],
    queryFn: ({ signal }) => readContextRecordOriginal(selection, record.ordinal, signal),
    enabled: view !== "json" && hasArtifact && !retained,
    retry: false,
    gcTime: 0,
  });

  return (
    <aside className="min-w-0 rounded-pw-control border" aria-label="Selected message">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2">
        <div>
          <h4 className="text-sm font-semibold">{recordSender(record)}</h4>
          <time className="text-xs text-pw-text-muted" dateTime={record.occurred_at ?? undefined}>
            {recordTime(record)}
          </time>
        </div>
        <div className="flex flex-wrap gap-1" role="group" aria-label="Message record preview">
          {(
            [
              ["original", "Original"],
              ["json", "JSON"],
              ["twin", "Twin"],
            ] as const
          ).map(([value, label]) => (
            <Button
              key={value}
              size="sm"
              variant={view === value ? "default" : "outline"}
              aria-pressed={view === value}
              onClick={() => setView(value)}
            >
              {label}
            </Button>
          ))}
        </div>
      </header>
      {warning && (
        <p role="status" className="px-4 pt-3 text-xs">
          {warning}
        </p>
      )}
      <div className={view === "twin" ? "grid gap-3 p-4 sm:grid-cols-2" : "grid gap-3 p-4"}>
        {view !== "json" && (
          <section className="min-w-0 space-y-2" aria-label="Original message record">
            <h5 className="text-sm font-semibold">Original record</h5>
            {retained ? (
              <>
                <p className="text-xs text-pw-text-muted">{retained.label}</p>
                <RecordText text={retained.text} />
              </>
            ) : hasArtifact ? (
              <>
                {raw.isPending && (
                  <p role="status" className="text-sm">
                    Reading the original record…
                  </p>
                )}
                {raw.isError && (
                  <div role="alert">
                    <p className="text-sm">{raw.error.message}</p>
                    <Button size="sm" variant="outline" onClick={() => void raw.refetch()}>
                      Retry
                    </Button>
                  </div>
                )}
                {raw.data && (
                  <>
                    <RecordText text={raw.data.content} />
                    {raw.data.truncated && <p className="text-xs">Showing the first 256 KiB.</p>}
                  </>
                )}
              </>
            ) : (
              <p className="text-sm text-pw-text-muted">
                The original record is unavailable for this message. You can still open the original file.
              </p>
            )}
            {hasArtifact && (
              <a
                className="text-sm text-pw-accent underline"
                href={contextRecordOriginalUrl(selection, record.ordinal)}
              >
                Download source record
              </a>
            )}
          </section>
        )}
        {view !== "original" && (
          <section className="min-w-0 space-y-2" aria-label="Normalized message record">
            <h5 className="text-sm font-semibold">Normalized JSON</h5>
            <JsonPreview value={{ ...normalized, locator }} />
          </section>
        )}
      </div>
    </aside>
  );
}

function RecordInspector({ record, selection }: { record: ContextRecord; selection: ContextSelection }) {
  const photo = record.kind === "image_metadata";
  const [details, setDetails] = useState<"record" | "json" | "provenance">("record");
  const sbv = object(record.native.sbv_record);
  const retained = text(sbv.Raw);
  const rawArtifact = object(sbv.RawLocator).StorageClass === "surrealfs_chunked";
  const [showSource, setShowSource] = useState(false);
  const raw = useQuery({
    queryKey: ["context-reader", selection, record.ordinal, "original-record"],
    queryFn: ({ signal }) => readContextRecordOriginal(selection, record.ordinal, signal),
    enabled: showSource && rawArtifact && !retained,
    retry: false,
  });
  const { native, locator, warning, ...normalized } = record;
  const exactSource = !warning && locator.kind === "sbv_source_position" && (retained || rawArtifact);
  return (
    <section className="min-w-0 rounded-pw-control border" aria-label="Selected ingested record">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2">
        <div>
          <h4 className="font-semibold">{photo ? "Photo metadata" : recordSender(record)}</h4>
          <p className="text-xs text-pw-text-muted">{recordTime(record)}</p>
        </div>
        <div className="flex flex-wrap gap-1" role="group" aria-label="Record details">
          {(
            [
              ["record", photo ? "Metadata" : "Message"],
              ["json", "JSON"],
              ["provenance", "Provenance"],
            ] as const
          ).map(([value, label]) => (
            <Button
              key={value}
              size="sm"
              variant={details === value ? "default" : "outline"}
              aria-pressed={details === value}
              onClick={() => setDetails(value)}
            >
              {label}
            </Button>
          ))}
        </div>
      </header>
      <div className="space-y-2 p-4">
        {warning && (
          <p role="status" className="text-xs">
            {warning}
          </p>
        )}
        {details === "record" && photo ? (
          <PhotoMetadataDetails native={native} />
        ) : details === "record" ? (
          <>
            <p className="whitespace-pre-wrap break-words text-sm">{body(record) || "No text body"}</p>
            {exactSource ? (
              <Button size="sm" variant="outline" aria-expanded={showSource} onClick={() => setShowSource(!showSource)}>
                Source XML for this message
              </Button>
            ) : (
              <p className="text-xs text-pw-text-muted">
                Exact message location is unavailable. Open the original file to inspect the source.
              </p>
            )}
            {exactSource && showSource && (
              <>
                {retained && <RecordText text={sourcePreview(record)?.text ?? retained} />}
                {rawArtifact && !retained && (
                  <>
                    {raw.isPending && <p role="status">Reading the retained XML record…</p>}
                    {raw.isError && (
                      <div role="alert">
                        <p>{raw.error.message}</p>
                        <Button size="sm" variant="outline" onClick={() => void raw.refetch()}>
                          Retry
                        </Button>
                      </div>
                    )}
                    {raw.data && (
                      <>
                        <RecordText text={raw.data.content} />
                        {raw.data.truncated && <p className="text-xs">Showing the first 256 KiB.</p>}
                      </>
                    )}
                    <a
                      className="text-sm text-pw-accent underline"
                      href={contextRecordOriginalUrl(selection, record.ordinal)}
                    >
                      Download source record
                    </a>
                  </>
                )}
              </>
            )}
          </>
        ) : details === "json" ? (
          <>
            <h5 className="text-sm font-semibold">Normalized JSON</h5>
            <JsonPreview value={{ ...normalized, sender: speaker(record) || null }} />
            <h5 className="text-sm font-semibold">Retained parser fields</h5>
            <JsonPreview value={native} />
          </>
        ) : (
          <JsonPreview value={photo ? { locator, image: native.image, sidecars: native.sidecars } : locator} />
        )}
      </div>
    </section>
  );
}

function PhotoMetadataDetails({ native }: { native: NativeFields }) {
  const metadata = object(native.metadata);
  const image = object(native.image);
  const sidecars = Array.isArray(native.sidecars) ? native.sidecars.map(object) : [];
  const notes = Array.isArray(metadata.notes) ? metadata.notes : [];
  const groups = [
    { label: "Capture time", value: object(metadata.capture_time) },
    { label: "Location", value: object(metadata.location) },
  ];
  return (
    <div className="space-y-3 text-sm">
      <p className="break-all">{text(image.path)}</p>
      {groups.map(({ label, value }) => {
        const candidates = Array.isArray(value.candidates) ? value.candidates.map(object) : [];
        const preferred = object(value.preferred);
        return (
          <section key={label} className="space-y-1" aria-label={label}>
            <h5 className="font-semibold">{label}</h5>
            {value.status === "unresolved" && <p>{label === "Capture time" ? "Sources disagree or use different clocks." : "Source locations differ."}</p>}
            {candidates.length === 0 && <p>Unknown</p>}
            {candidates.map((candidate, index) => (
              <p key={index}>
                {text(candidate.value) ||
                  (Array.isArray(candidate.coordinates) ? candidate.coordinates.join(", ") : "")}
                {" · "}{text(candidate.field)}
                {candidate.field === preferred.field && preferred.field ? " · Preferred" : ""}
              </p>
            ))}
          </section>
        );
      })}
      {sidecars.map((sidecar, index) => (
        <p key={index} className="break-all">Sidecar · {text(sidecar.path)}</p>
      ))}
      {sidecars.length === 0 && <p>No matching Takeout sidecar in this Package.</p>}
      {notes.map((note, index) => <p key={index} role="status">{text(note)}</p>)}
    </div>
  );
}

function RecordText({ text }: { text: string }) {
  return (
    <pre className="max-h-[35dvh] overflow-auto whitespace-pre-wrap break-words rounded-pw-control bg-pw-surface-tile p-3 text-xs">
      {text}
    </pre>
  );
}

function JsonPreview({ value }: { value: unknown }) {
  return <RecordText text={JSON.stringify(value, null, 2)} />;
}

/** Decode the source bytes retained with this SBV record. */
function sourcePreview(record: ContextRecord): { label: string; text: string } | null {
  const raw = text(object(record.native.sbv_record).Raw);
  if (raw) {
    try {
      const bytes = Uint8Array.from(atob(raw), (char) => char.charCodeAt(0));
      return { label: "Original record bytes (UTF-8)", text: new TextDecoder("utf-8", { fatal: true }).decode(bytes) };
    } catch {
      return { label: "Original record bytes (base64)", text: raw };
    }
  }
  return null;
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
function NativeRecordBubble({
  record,
  selection,
  selected,
  onInspect,
}: {
  record: ContextRecord;
  selection: ContextSelection;
  selected: boolean;
  onInspect: () => void;
}) {
  const sbv = object(record.native.sbv_record);
  const metadata = object(sbv.Metadata);
  const explicitDirection = text(record.native.direction);
  const smsType = metadata.type;
  const direction =
    ["sent", "outgoing", "out"].includes(explicitDirection) || smsType === 2 || smsType === "2"
      ? "out"
      : ["received", "incoming", "in"].includes(explicitDirection) || smsType === 1 || smsType === "1"
        ? "in"
        : "unknown";
  const attachments = Array.isArray(record.native.attachments)
    ? record.native.attachments
    : Array.isArray(record.native.native_parts)
      ? record.native.native_parts
      : Array.isArray(sbv.Attachments)
        ? sbv.Attachments
        : [];
  const content = body(record);
  return (
    <article
      data-native-id={record.native_id}
      data-branch-id={record.branch_id || undefined}
      className={`cursor-pointer rounded-pw-control px-2 py-1 hover:bg-pw-surface-hover/60 ${selected ? "bg-pw-surface-hover/60" : ""}`}
      onClick={(event) => selectRecord(event, onInspect)}
    >
      <MessageBubbleContent
        direction={direction}
        body={content}
        senderLabel={recordSender(record)}
        messageId={record.native_id}
        footer={
          <footer
            className={`mt-2 flex items-center justify-between gap-3 text-[11px] ${direction === "out" ? "text-pw-on-accent-fill/80" : "text-pw-text-muted"}`}
          >
            <time dateTime={record.occurred_at ?? undefined}>{recordTime(record)}</time>
            <button
              type="button"
              className="rounded-pw-control px-1 hover:underline focus-visible:underline"
              aria-label={`Inspect record ${record.ordinal}, ${recordSender(record)}`}
              aria-pressed={selected}
              onClick={onInspect}
            >
              #{record.ordinal}
            </button>
          </footer>
        }
      >
        {record.warning && (
          <p role="status" className="mt-2 rounded-pw-control border border-pw-attention/50 p-2 text-xs">
            {record.warning}
          </p>
        )}
        {!content && <p className="text-xs">No text body</p>}
        {attachments.length > 0 && (
          <div className="mt-3 grid gap-2">
            {attachments.map((attachment, index) => (
              <NativeAttachment key={index} value={attachment} selection={selection} />
            ))}
          </div>
        )}
      </MessageBubbleContent>
    </article>
  );
}

function recordSender(record: ContextRecord) {
  return (
    speaker(record) || (/message|sms|mms/i.test(record.kind) ? "Sender not recorded" : record.kind.replaceAll("_", " "))
  );
}

/** Show only explicitly returned media references on the authorized canonical reader origin. */
function NativeAttachment({ value, selection }: { value: unknown; selection: ContextSelection }) {
  const attachment = object(value);
  const label =
    text(attachment.filename) ||
    text(attachment.name) ||
    text(attachment.OriginalName) ||
    text(attachment.media_type) ||
    text(attachment.MIME) ||
    "Retained native part";
  const href = mediaHref(text(attachment.href) || text(attachment.url), selection);
  const type = text(attachment.media_type) || text(attachment.content_type);
  return (
    <details className="rounded-pw-control border p-2 text-xs">
      <summary className="cursor-pointer">{label}</summary>
      {href ? (
        <div className="mt-2 space-y-2">
          {type.startsWith("image/") ? (
            <img loading="lazy" src={href} alt={label} className="max-h-80 max-w-full object-contain" />
          ) : type.startsWith("audio/") ? (
            <audio controls preload="none" src={href} />
          ) : type.startsWith("video/") ? (
            <video controls preload="none" src={href} className="max-h-80 max-w-full" />
          ) : null}
          <a className="block underline" href={href} target="_blank" rel="noopener noreferrer">
            Open retained attachment
          </a>
        </div>
      ) : (
        <p className="mt-2 break-all text-pw-text-muted">
          {text(attachment.source_ref) ||
            text(attachment.locator_ref) ||
            text(attachment.path) ||
            "No authorized materialized attachment URL was returned."}
        </p>
      )}
      <details className="mt-2">
        <summary>Native part fields</summary>
        <pre className="mt-2 overflow-auto whitespace-pre-wrap break-all">{JSON.stringify(value, null, 2)}</pre>
      </details>
    </details>
  );
}

/** Accept only same-origin canonical reader URLs retaining the selected source identity. */
function mediaHref(raw: string, selection: ContextSelection): string | null {
  if (!raw) return null;
  try {
    const url = new URL(raw, window.location.origin);
    if (
      url.origin !== window.location.origin ||
      !url.pathname.startsWith("/api/context-reader/") ||
      url.username ||
      url.password
    )
      return null;
    for (const key of ["unit_id", "occurrence_id", "version_id"] as const)
      if (url.searchParams.get(key) !== selection[key]) return null;
    if (url.searchParams.has("generation_id") && url.searchParams.get("generation_id") !== selection.generation_id)
      return null;
    return `${url.pathname}${url.search}`;
  } catch {
    return null;
  }
}

function object(value: unknown): NativeFields {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as NativeFields) : {};
}
function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}
/** Present only explicitly retained participant/author fields; never resolve or mint an identity. */
function speaker(record: ContextRecord): string {
  const native = record.native;
  const sender = object(native.sender);
  const author = object(native.author);
  const sbv = object(native.sbv_record);
  const fields = object(native.fields);
  return (
    text(native.sender_name) ||
    text(sender.name) ||
    text(author.name) ||
    text(native.sender) ||
    text(native.author) ||
    text(sbv.Sender) ||
    text(fields.sender) ||
    record.role ||
    ""
  );
}
/** Preserve source time precision and unresolved native date expressions. */
function recordTime(record: ContextRecord): string {
  return record.occurred_at || (record.raw_time ? `Native time: ${record.raw_time}` : "Time unknown");
}
/** Read literal text from supported native body shapes while preserving the complete native payload. */
function body(record: ContextRecord): string {
  if (typeof record.content === "string") return record.content;
  if (typeof record.native.text === "string") return record.native.text;
  if (typeof record.native.content === "string") return record.native.content;
  if (Array.isArray(record.native.content))
    return record.native.content
      .map((value) => text(object(value).text))
      .filter(Boolean)
      .join("\n");
  return "";
}

/** Identify explicit work/tool markers without inferring derived facts from message prose. */
function isWork(record: ContextRecord): boolean {
  return (
    /artifact|created_work|code|document|canvas/.test(record.kind) ||
    Array.isArray(record.native.artifacts) ||
    Array.isArray(record.native.created_works) ||
    Boolean(record.native.created_work)
  );
}
function isTool(record: ContextRecord): boolean {
  return (
    /tool|function/.test(`${record.kind} ${record.role || ""}`) ||
    Array.isArray(record.native.tool_calls) ||
    Boolean(record.native.tool_call || record.native.function_call || record.native.tool_use)
  );
}
