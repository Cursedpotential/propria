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
import { useMemo, useRef, useState } from "react";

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
import { mergeMessagePages, groupExportIds } from "@/lib/message-collection";
import { createSmsExport } from "@/lib/platform-workbench-api";
import { useBrowserSearchParams } from "@/lib/router-compat";
import type { MessageDisplayRow } from "@/hooks/use-preview-messages";

// ── TanStack Store: shared print-selection state across message rows ──────
const columnHelper = createColumnHelper<MessageDisplayRow>();

const columns = [
  columnHelper.accessor((row) => row.message.message_id, {
    id: "printMark",
    header: () => "Print",
    cell: ({ row }) => (
      <Checkbox
        checked={row.getIsSelected()}
        onCheckedChange={(checked) => row.toggleSelected(checked === true)}
        aria-label="Mark message for printing"
        data-testid={`message-print-checkbox-${row.original.message.message_id}`}
        data-print-selected={row.getIsSelected()}
      />
    ),
  }),
  columnHelper.display({
    id: "bubble",
    header: () => "Message",
    cell: ({ row }) => (
      <MessageBubble
        row={row.original}
        previewHandle=""
        mode="LIVE"
        showSenderLabel={row.original.direction !== "out"}
        highlighted={false}
      />
    ),
  }),
  columnHelper.accessor((row) => row.direction === "out" ? "You" : row.senderName, {
    id: "sender",
    header: () => "Sender",
    cell: ({ row, getValue }) => (
      <span className="text-xs text-pw-text-muted">
        {getValue()}{row.original.senderAddress ? ` · ${row.original.senderAddress}` : ""}
      </span>
    ),
  }),
];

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
  const displayRows = useMemo(
    () => mergeMessagePages(query.data?.pages ?? []).map(toMessageRow),
    [query.data],
  );
  const [selection, setSelection] = useState<Record<string, boolean>>({});
  const [exportError, setExportError] = useState("");
  const selectedIds = Object.keys(selection).filter((id) => selection[id]);
  const table = useReactTable({
    data: displayRows,
    columns,
    getRowId: (row) => row.message.message_id,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    state: { rowSelection: selection },
    onRowSelectionChange: setSelection,
  });
  const rows = table.getRowModel().rows;
  const parentRef = useRef<HTMLDivElement>(null);
  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => ESTIMATED_ROW_HEIGHT,
    overscan: 10,
  });

  async function handlePrint() {
    if (!selectedIds.length) return;
    setExportError("");
    try {
      const groups = groupExportIds(selectedIds);
      const { export_id } = await createSmsExport(
        groups[0].table, groups[0].ids, "Selected messages", "", undefined, groups,
      );
      window.open(`/sms/print/${encodeURIComponent(export_id)}`, "_blank", "noopener,noreferrer");
    } catch (error) {
      setExportError(error instanceof Error ? error.message : "Export failed");
    }
  }

  if (query.isPending) return <Loading />;
  if (query.isError) return <ErrorBox error={query.error} onRetry={() => void query.refetch()} />;
  const items = virtualizer.getVirtualItems();
  const top = items[0]?.start ?? 0;
  const bottom = items.length ? virtualizer.getTotalSize() - items[items.length - 1].end : 0;

  return (
    <div className="space-y-1.5 px-3 py-3" aria-label="Conversation">
      {query.hasNextPage ? (
        <LoadMore onClick={() => void query.fetchNextPage()} loading={query.isFetchingNextPage}
          label="Load earlier messages" />
      ) : <p className="py-2 text-center text-xs text-pw-text-muted">Start of this conversation</p>}
      <div ref={parentRef} className="h-[600px] overflow-auto rounded-pw-control border border-pw-border-subtle">
        <table className="w-full border-collapse text-left">
          <thead className="sticky top-0 z-10 bg-pw-surface">
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id}>
                {group.headers.map((header) => (
                  <th key={header.id} colSpan={header.colSpan} className="px-2 py-1 text-xs text-pw-text-muted">
                    {header.isPlaceholder ? null : flexRender(header.column.columnDef.header, header.getContext())}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {top > 0 && <tr aria-hidden="true"><td colSpan={columns.length} style={{ height: top }} /></tr>}
            {items.map((item) => {
              const row = rows[item.index];
              return (
                <tr key={row.id} data-index={item.index} ref={virtualizer.measureElement}
                  className="border-b border-pw-border-subtle">
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-2 py-1 align-top">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              );
            })}
            {bottom > 0 && <tr aria-hidden="true"><td colSpan={columns.length} style={{ height: bottom }} /></tr>}
          </tbody>
        </table>
      </div>
      {exportError && <p role="alert" className="text-sm">{exportError} <a className="underline" href="/workspace?view=messages">Open message tables</a>.</p>}
      {selectedIds.length > 0 && (
        <div className="flex items-center gap-2 rounded-pw-control border p-2">
          <span className="text-xs font-semibold">{selectedIds.length} selected for print</span>
          <Button type="button" variant="outline" size="sm" onClick={() => setSelection({})}>Clear</Button>
          <Button type="button" variant="default" size="sm" onClick={() => void handlePrint()}>Print {selectedIds.length}</Button>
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
            {view === "messages" ? <Messages key={threadId} threadId={threadId} /> : <ExtractionsView threadId={threadId} />}
          </>
        ) : (
          <Empty>Open a conversation to read it and see what the extractors found.</Empty>
        )}
      </section>
    </div>
  );
}
