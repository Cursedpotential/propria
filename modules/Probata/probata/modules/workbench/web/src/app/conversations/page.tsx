// Byline: Claude Code · Sonnet 5.5 · 2026-12-23
// /conversations — full TanStack stack message viewer.
// TanStack Router for navigation, TanStack Query for server state,
// TanStack Table for message rows with selection,
// TanStack Virtual for windowing large message tables (140k+ messages),
// TanStack React Form for print-selection state, TanStack Store for
// cross-component selection. Each message has a visible print check mark.
"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { useRouter } from "@tanstack/react-router";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  useReactTable,
} from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import { createStore, useStore } from "@tanstack/store";
import { useForm } from "@tanstack/react-form";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Checkbox } from "@/components/ui/checkbox";
import { ConversationToolbar } from "@/components/conversations/conversation-actions";
import { ExtractionsView } from "@/components/conversations/extractions-view";
import { SelectableConversations, type SelectableItem } from "@/components/conversations/selectable-conversations";
import { ImportedGrid, type ImportedColumn } from "@/components/imported/imported-grid";
import { toMessageRow } from "@/components/imported/record-rows";
import { formatCount, formatDate, statusLabel } from "@/components/mobile/mobile-format";
import { Empty, ErrorBox, LoadMore, Loading } from "@/components/mobile/mobile-ui";
import { MessageBubble } from "@/components/sbv/message-bubble";
import { Button } from "@/components/ui/button";
import { importedApi, type ImportedSource } from "@/lib/imported-client";
import { addMessages, messageCollection } from "@/lib/message-collection";
import { createSmsExport } from "@/lib/platform-workbench-api";
import { useBrowserSearchParams } from "@/lib/router-compat";
import { cn } from "@/lib/utils";
import { eq } from "@tanstack/db";
import { useLiveQuery } from "@tanstack/react-db";
import type { MessageDisplayRow } from "@/hooks/use-preview-messages";

// ── TanStack Store: shared print-selection state across message rows ──────
export const printSelectionStore = createStore<Set<string>>(new Set());

// ── TanStack Table column helper ──────────────────────────────────────────
const columnHelper = createColumnHelper<MessageDisplayRow>();

const COLUMNS = [
  columnHelper.accessor((row) => row.message.message_id, {
    id: "printMark",
    header: () => "Print",
    cell: ({ getValue, row }) => {
      const messageId = getValue() as string;
      const storeSelected = printSelectionStore.getState().has(messageId);
      return (
        <label
          className="flex items-center gap-1 cursor-pointer shrink-0 mt-0.5"
          onClick={() => togglePrint(messageId)}
        >
          <Checkbox
            checked={storeSelected}
            onCheckedChange={() => togglePrint(messageId)}
            className="size-5 shrink-0"
            aria-label={`Mark message for printing`}
            data-testid={`message-print-checkbox-${messageId}`}
            data-print-selected={storeSelected}
          />
        </label>
      );
    },
  }),
  columnHelper.accessor((row) => row, {
    id: "bubble",
    header: () => "Message",
    cell: ({ getValue }) => {
      const displayRow = getValue() as MessageDisplayRow;
      return (
        <MessageBubble
          key={displayRow.message.message_id}
          row={displayRow}
          previewHandle=""
          mode="LIVE"
          showSenderLabel={displayRow.direction !== "out"}
          highlighted={false}
        />
      );
    },
  }),
  columnHelper.accessor((row) => {
    const r = row.original;
    if (r.direction === "out") return "You";
    return r.senderName ?? "Other";
  }, {
    id: "sender",
    header: () => "Sender",
    cell: ({ getValue }) => (
      <span className="text-xs text-pw-text-muted shrink-0 whitespace-nowrap mt-0.5">
        {getValue() as string}
      </span>
    ),
  }),
];

function togglePrint(messageId: string) {
  printSelectionStore.setState((prev) => {
    const next = new Set(prev);
    if (next.has(messageId)) next.delete(messageId);
    else next.add(messageId);
    return next;
  });
}

// ── SOURCE PICKER ──────────────────────────────────────────────────────────
const SOURCE_COLUMNS: ImportedColumn<ImportedSource>[] = [
  { id: "file", title: "File", width: 220, grow: 1, phone: true, text: (s) => s.file_name },
  { id: "status", title: "Status", width: 140, phone: true, text: (s) => statusLabel(s.status), sort: (s) => s.status },
  { id: "format", title: "Format", width: 80, text: (s) => s.format },
  { id: "device", title: "Phone", width: 130, text: (s) => s.device ?? "" },
  { id: "normalized", title: "Records", width: 90, text: (s) => formatCount(s.normalized), sort: (s) => s.normalized },
  {
    id: "imported",
    title: "Imported",
    width: 110,
    text: (s) => formatDate(s.imported_at),
    sort: (s) => s.imported_at ?? "",
  },
];

function SourcePicker({ onPick }: { onPick: (source: ImportedSource) => void }) {
  const query = useInfiniteQuery({
    queryKey: ["m-sources"],
    queryFn: ({ pageParam, signal }) => importedApi.sources(pageParam, undefined, signal),
    initialPageParam: 0,
    getNextPageParam: (last) => last.next_offset ?? undefined,
  });
  const rows = useMemo(() => query.data?.pages.flatMap((page) => page.items) ?? [], [query.data]);
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorBox error={query.error} onRetry={() => void query.refetch()} />;
  return (
    <ImportedGrid
      className="h-72"
      rows={rows}
      columns={SOURCE_COLUMNS}
      filterLabel="Filter files, phones, status"
      empty="Nothing imported yet."
      onRowClick={onPick}
      onReachEnd={() => {
        if (query.hasNextPage && !query.isFetchingNextPage) void query.fetchNextPage();
      }}
    />
  );
}

// ── CONVERSATIONS LIST ─────────────────────────────────────────────────────
function SourceConversations({ sourceId }: { sourceId: string }) {
  const query = useInfiniteQuery({
    queryKey: ["m-threads", sourceId],
    queryFn: ({ pageParam, signal }) => importedApi.threads(sourceId, pageParam, signal),
    initialPageParam: 0,
    getNextPageParam: (last) => last.next_offset ?? undefined,
  });
  const items = useMemo<SelectableItem[]>(
    () =>
      (query.data?.pages.flatMap((page) => page.items) ?? []).map((thread) => ({
        id: thread.id,
        href: `/conversations?source=${encodeURIComponent(sourceId)}&thread=${encodeURIComponent(thread.id)}`,
        contactName: thread.title,
        address: thread.participants.find((p) => !p.mine)?.id ?? null,
        type: thread.calls && !thread.messages ? "call" : "message",
        lastMessage: thread.last_message,
        lastDate: thread.last_at,
        count: thread.messages || thread.records,
        tag:
          thread.party === "first_party"
            ? "First-party"
            : thread.party === "third_party"
              ? "Third-party"
              : thread.party === "mixed"
                ? "First + third"
                : null,
      })),
    [query.data, sourceId]
  );
  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorBox error={query.error} onRetry={() => void query.refetch()} />;
  return (
    <>
      <SelectableConversations items={items} placement="desktop" />
      {query.hasNextPage ? (
        <LoadMore onClick={() => void query.fetchNextPage()} loading={query.isFetchingNextPage} />
      ) : null}
    </>
  );
}

// ── VIRTUAL ROW HEIGHT ESTIMATE ────────────────────────────────────────────
const ESTIMATED_ROW_HEIGHT = 64;

// ── MESSAGES — TanStack Table + TanStack Virtual + TanStack React Form ─────
function Messages({ threadId }: { threadId: string }) {
  const query = useInfiniteQuery({
    queryKey: ["m-messages", threadId, null],
    queryFn: ({ pageParam, signal }) => importedApi.messages(threadId, { cursor: pageParam, around: null }, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.older_cursor ?? undefined,
  });
  const messages = useMemo(() => [...(query.data?.pages ?? [])].reverse().flatMap((page) => page.items), [query.data]);

  // TanStack React Form for print-selection state
  const form = useForm({
    defaultValues: { selectedIds: [] as string[] },
  });

  const selectedIds = form.getFieldValue("selectedIds");

  // Sync TanStack React Form state with TanStack Store (shared across rows)
  const storeSelected = useStore(printSelectionStore);
  useMemo(() => {
    if (JSON.stringify([...storeSelected].sort()) !== JSON.stringify([...selectedIds].sort())) {
      printSelectionStore.setState(new Set(selectedIds));
    }
  }, [selectedIds, storeSelected]);

  // Add fetched messages to TanStack DB collection for reactive local queries
  useEffect(() => {
    if (messages.length > 0) {
      addMessages(messages);
    }
  }, [messages]);

  // TanStack DB live query: reactive filtering/sorting over the local collection
  const { data: liveMessages } = useLiveQuery((q) =>
    q.from({ m: messageCollection }).orderBy(({ m }) => m.at, "desc")
  );

  const displayRows = useMemo(
    () =>
      (liveMessages ?? messages.map((message, index) => ({
        ...toMessageRow(message, index),
        _index: index,
      }))).map((message, index) => {
        const dbMsg = message as MessageRecord & { _index?: number };
        return {
          ...toMessageRow(
            {
              id: dbMsg.id,
              at: dbMsg.at,
              body: dbMsg.body,
              sender: dbMsg.sender,
              outgoing: dbMsg.outgoing,
              attribution: { direction: dbMsg.outgoing ? "sent" : "received" },
              party: dbMsg.party,
              attachments: dbMsg.attachments,
              certainty: dbMsg.certainty,
            },
            index
          ),
          _index: index,
        };
      }),
    [liveMessages, messages]
  );

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorBox error={query.error} onRetry={() => void query.refetch()} />;

  // TanStack Table for message rows
  const table = useReactTable({
    data: displayRows,
    columns: COLUMNS,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    state: {
      sorting: [],
      columnFilters: [],
      pagination: { pageIndex: 0, pageSize: displayRows.length },
    },
    autoResetPage: false,
    autoResetSorting: false,
    autoResetFilters: false,
  });

  const rows = table.getRowModel().rows;

  // TanStack Virtual: virtual scroller for the message table
  const parentRef = useRef<HTMLDivElement>(null);

  const rowVirtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: useCallback(() => parentRef.current, []),
    estimateSize: useCallback(() => ESTIMATED_ROW_HEIGHT, []),
    overscan: 10,
  });

  const totalHeight = rowVirtualizer.getTotalSize();
  const startIndex = rowVirtualizer.startIndex;
  const endIndex = rowVirtualizer.endIndex;
  const virtualItems = rowVirtualizer.getVirtualItems();

  const handleSelectChange = (next: string[]) => {
    form.setFieldValue("selectedIds", next);
  };

  const handlePrint = async () => {
    if (selectedIds.length === 0) return;
    try {
      const { export_id } = await createSmsExport("sms_raw", selectedIds, "Selected messages", "");
      window.open(`/workspace/sms/print/${export_id}`, "_blank");
    } catch (error) {
      console.error("Export failed:", error);
    }
  };

  return (
    <div className="space-y-1.5 px-3 py-3" aria-label="Conversation">
      {query.hasNextPage ? (
        <LoadMore
          onClick={() => void query.fetchNextPage()}
          loading={query.isFetchingNextPage}
          label="Load earlier messages"
        />
      ) : (
        <p className="py-2 text-center text-xs text-pw-text-muted">Start of this conversation</p>
      )}

      <div
        ref={parentRef}
        className="overflow-auto border border-pw-border-subtle rounded-pw-control"
        style={{ height: "600px", position: "relative" }}
      >
        <div
          style={{
            height: totalHeight,
            width: "100%",
            position: "relative",
          }}
        >
          <table className="w-full text-left border-collapse">
            <thead>
              {table.getHeaderGroups().map((headerGroup) => (
                <tr key={headerGroup.id}>
                  {headerGroup.headers.map((header) => (
                    <th
                      key={header.id}
                      className="px-2 py-1 text-xs text-pw-text-muted border-b border-pw-border-subtle bg-pw-surface/50 sticky top-0 z-10"
                      style={{ position: "sticky", top: 0 }}
                      colSpan={header.colSpan}
                    >
                      {header.isPlaceholder ? null : flexRender(header.column.columnDef.header, header.getContext())}
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            <tbody>
              {virtualItems.map((virtualItem) => {
                const row = rows[virtualItem.index];
                const message = row.original;
                const isPrintSelected = selectedIds.includes(message.message.message_id);
                return (
                  <tr
                    key={message.message.message_id}
                    className={cn(
                      "border-b border-pw-border-subtle hover:bg-pw-surface-hover",
                      isPrintSelected && "bg-pw-accent-fill/5 ring-1 ring-pw-accent/20"
                    )}
                    style={{
                      position: "absolute",
                      top: 0,
                      left: 0,
                      width: "100%",
                      height: virtualItem.size,
                      transform: `translateY(${virtualItem.start}px)`,
                    }}
                  >
                    <td className="px-2 py-1">
                      <label
                        className="flex items-center gap-1 cursor-pointer shrink-0 mt-0.5"
                        onClick={() => {
                          const next = isPrintSelected
                            ? selectedIds.filter((id) => id !== message.message.message_id)
                            : [...selectedIds, message.message.message_id];
                          handleSelectChange(next);
                        }}
                      >
                        <Checkbox
                          checked={isPrintSelected}
                          onCheckedChange={(value) => {
                            const next =
                              value === true
                                ? [...selectedIds, message.message.message_id]
                                : selectedIds.filter((id) => id !== message.message.message_id);
                            handleSelectChange(next);
                          }}
                          className="size-5 shrink-0"
                          aria-label={`Mark message ${message.index + 1} for printing`}
                          data-testid={`message-print-checkbox-${message.message.message_id}`}
                          data-print-selected={isPrintSelected}
                        />
                      </label>
                    </td>
                    <td className="px-2 py-1 min-w-0">
                      <div className="flex items-start gap-2">
                        {flexRender(row.getValue("bubble"), row.getContext())}
                      </div>
                    </td>
                    <td className="px-2 py-1 text-xs text-pw-text-muted shrink-0 whitespace-nowrap mt-0.5">
                      {message.original.direction === "out" ? "You" : message.original.senderName ?? "Other"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {selectedIds.length > 0 && (
        <div className="mt-3 flex items-center gap-2 rounded-pw-control border p-2">
          <span className="text-xs font-semibold">{selectedIds.length} selected for print</span>
          <Button type="button" variant="outline" size="sm" onClick={() => handleSelectChange([])}>
            Clear
          </Button>
          <Button type="button" variant="default" size="sm" onClick={handlePrint}>
            Print {selectedIds.length}
          </Button>
        </div>
      )}
    </div>
  );
}

// ── PAGE ───────────────────────────────────────────────────────────────────
export default function ConversationsPage() {
  const router = useRouter();
  const params = useBrowserSearchParams();
  const sourceId = params.get("source");
  const threadId = params.get("thread");
  const [view, setView] = useState<"messages" | "extractions">("messages");
  return (
    <div className="mx-auto grid max-w-7xl gap-4 p-4 lg:grid-cols-[minmax(0,26rem)_minmax(0,1fr)]">
      <div className="min-w-0 space-y-4">
        <header>
          <h1 className="text-xl font-semibold">Imported conversations</h1>
          <p className="pt-1 text-sm text-pw-text-muted">
            Pick a file, check whole conversations, then extract entities and events or send them to Surreal.
          </p>
        </header>
        <section aria-label="Source files">
          <SourcePicker
            onPick={(source) =>
              void router.navigate({ href: `/conversations?source=${encodeURIComponent(source.id)}` })
            }
          />
        </section>
        <section aria-label="Conversations" className="rounded-pw-inset border border-pw-border-subtle">
          {sourceId ? (
            <SourceConversations sourceId={sourceId} />
          ) : (
            <Empty>Choose a file above to list its conversations.</Empty>
          )}
        </section>
      </div>
      <section aria-label="Conversation" className="min-w-0 rounded-pw-inset border border-pw-border-subtle">
        {threadId ? (
          <>
            <ConversationToolbar threadId={threadId} placement="desktop" />
            <div className="flex gap-2 px-3 pt-3" role="group" aria-label="View">
              <Button
                type="button"
                variant={view === "messages" ? "default" : "outline"}
                className="h-10"
                onClick={() => setView("messages")}
              >
                Messages
              </Button>
              <Button
                type="button"
                variant={view === "extractions" ? "default" : "outline"}
                className="h-10"
                onClick={() => setView("extractions")}
              >
                Extractions
              </Button>
            </div>
            {view === "messages" ? <Messages threadId={threadId} /> : <ExtractionsView threadId={threadId} />}
          </>
        ) : (
          <Empty>Open a conversation to read it and see what the extractors found.</Empty>
        )}
      </section>
    </div>
  );
}
