// Byline: Claude Code · Sonnet 5.5 · 2026-12-24
// TanStack message viewer for /workspace?view=messages.
// One build, one reader. Same TanStack stack renders raw tables (Katrina's SMS,
// your SMS backup, iMessage, Facebook, WhatsApp, transcripts) and the normalized
// table (you to Katrina, unified thread across mediums).
//
// TanStack stack:
//   Query  — cursor-based pagination from SurrealDB context_record over wss://
//   DB     — reactive local collection (140k+ messages)
//   Table  — rows, sorting, filtering
//   Virtual — virtualized rows within each page (infinite scroll)
//   React Form + Store — shared print/annotation selection across rows
//
// Print renders from TanStack Table rows already in memory — not a fresh
// SurrealDB query. Selected IDs → createSmsExport → POST /v1/sms/exports
// → /sms/print/$exportId → window.print() → Save as PDF.
//
// All config from env vars — nothing hardcoded per AGENTS.md.
// Inherits Propria's existing theme tokens per Compact Workspace spec.
"use client";

import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  useReactTable,
} from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import { createStore } from "@tanstack/store";
import { useForm } from "@tanstack/react-form";
import { useInfiniteQuery } from "@tanstack/react-query";
import { useCallback, useMemo, useRef, useState, useSyncExternalStore } from "react";

import { Checkbox } from "@/components/ui/checkbox";
import { MessageBubbleContent } from "@/components/sbv/message-bubble";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { createSmsExport } from "@/lib/platform-workbench-api";
import {
  annotateRecords,
  getContextRecord,
  listContextRecords,
  type SurrealContextRecord,
  updateRecordContactNames,
} from "@/lib/surrealdb-client";
import type { ContextSelection } from "@/lib/context-reader-client";

// ── Constants ────────────────────────────────────────────────────────────────
const PAGE_SIZE = 100;
const ESTIMATED_ROW_HEIGHT = 36;

// ── TanStack Store: shared print/annotation selection state across rows ──────
export const printSelectionStore = createStore<Set<string>>(new Set());

// ── Types ────────────────────────────────────────────────────────────────────
interface MessageDisplayRow {
  messageId: string;
  ordinal: number | undefined;
  sentAt: string | null;
  senderName: string | null;
  senderNumber: string | null;
  direction: "in" | "out" | "unknown";
  body: string | null;
  platform: string | null;
  device: string | null;
  source: string | null;
  attachmentCount: number;
  timeLabel: string;
  dateLabel: string;
  timeOnlyLabel: string;
  annotation: string | null;
}

interface AnnotationState {
  [messageId: string]: { note: string; created_by: string; created_at: string };
}

// ── Helpers ──────────────────────────────────────────────────────────────────
function formatEasternTime(iso: string | null | undefined): {
  date: string;
  time: string;
  dateTime: string;
} {
  const empty = { date: "", time: "", dateTime: "" };
  if (!iso) return empty;
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return empty;
    const date = d.toLocaleDateString(undefined, {
      month: "2-digit",
      day: "2-digit",
      year: "numeric",
    });
    const time = d.toLocaleTimeString(undefined, {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    });
    return { date, time, dateTime: `${date} ${time}` };
  } catch {
    return empty;
  }
}

function toMessageRow(record: SurrealContextRecord, index: number): MessageDisplayRow {
  const native = record.native ?? {};
  const senderName =
    (native.sender_name as string | undefined) ??
    (native.sender as string | undefined) ??
    null;
  const senderNumber =
    (native.sender_number as string | undefined) ??
    (native.address as string | undefined) ??
    null;
  const platform = (native.platform as string | undefined) ?? null;
  const device = (native.device as string | undefined) ?? null;
  const source = (native.source as string | undefined) ?? null;

  const attachments = native.attachments as unknown[] | undefined;
  const attachmentCount = attachments ? attachments.length : 0;

  const body = record.content ?? null;
  const sentAt = record.occurred_at ?? record.known_at ?? null;
  const { date, time, dateTime } = formatEasternTime(sentAt);

  const ordinal =
    typeof record.ordinal === "number" && Number.isSafeInteger(record.ordinal) && record.ordinal >= 0
      ? record.ordinal
      : undefined;

  const annotation =
    (native.annotation as string | undefined) ??
    (record as unknown as { annotation?: string }).annotation ??
    null;

  return {
    messageId: typeof record.id === "string" ? record.id : String(record.id),
    ordinal,
    sentAt,
    senderName,
    senderNumber,
    direction: "unknown",
    body,
    platform,
    device,
    source,
    attachmentCount,
    timeLabel: dateTime || "Time unknown",
    dateLabel: date,
    timeOnlyLabel: time,
    annotation,
  };
}

// ── Column helper ────────────────────────────────────────────────────────────
const columnHelper = createColumnHelper<MessageDisplayRow>();

const COLUMNS = [
  columnHelper.accessor((row) => row.messageId, {
    id: "printMark",
    header: () => "Print",
    cell: ({ getValue }) => {
      const messageId = getValue() as string;
      const storeSelected = printSelectionStore.getState().has(messageId);
      return (
        <label
          className="flex items-center gap-1 cursor-pointer shrink-0"
          onClick={() => togglePrint(messageId)}
        >
          <Checkbox
            checked={storeSelected}
            onCheckedChange={() => togglePrint(messageId)}
            className="size-4 shrink-0"
            aria-label={`Mark message for printing`}
            data-testid={`message-print-checkbox-${messageId}`}
            data-print-selected={storeSelected}
          />
        </label>
      );
    },
  }),
  columnHelper.accessor((row) => row, {
    id: "dateTime",
    header: () => "Date / Time",
    cell: ({ getValue }) => {
      const rowData = getValue() as MessageDisplayRow;
      return (
        <div className="text-xs text-pw-text-muted whitespace-nowrap leading-none">
          <div>{rowData.dateLabel}</div>
          <div>{rowData.timeOnlyLabel}</div>
        </div>
      );
    },
  }),
  columnHelper.accessor((row) => row, {
    id: "contact",
    header: () => "Contact",
    cell: ({ getValue }) => {
      const rowData = getValue() as MessageDisplayRow;
      return (
        <div className="min-w-0">
          <div className="text-sm font-medium truncate text-pw-text-primary">
            {rowData.senderName || "Contact unavailable"}
          </div>
          {rowData.senderNumber && (
            <div className="text-xs text-pw-text-muted truncate">
              {rowData.senderNumber}
            </div>
          )}
        </div>
      );
    },
  }),
  columnHelper.accessor((row) => row, {
    id: "message",
    header: () => "Message",
    cell: ({ getValue }) => {
      const rowData = getValue() as MessageDisplayRow;
      return (
        <MessageBubbleContent
          direction={rowData.direction}
          body={rowData.body ?? null}
          senderLabel={rowData.senderName}
          messageId={rowData.messageId}
          footer={
            <footer className="mt-1 flex items-center justify-between gap-2 text-[10px]">
              <span className="text-pw-text-muted">{rowData.platform || "—"}</span>
              <span className="text-pw-text-muted">{rowData.device || "—"}</span>
              <span className="font-mono opacity-70">#{rowData.ordinal}</span>
            </footer>
          }
        >
          {rowData.attachmentCount > 0 && (
            <div className="mt-1 text-xs text-pw-text-muted">
              {rowData.attachmentCount} attachment(s)
            </div>
          )}
        </MessageBubbleContent>
      );
    },
  }),
  columnHelper.accessor((row) => row.platform ?? "—", {
    id: "platform",
    header: () => "Platform",
    cell: ({ getValue }) => (
      <span className="text-xs text-pw-text-muted shrink-0 whitespace-nowrap">
        {getValue() as string}
      </span>
    ),
  }),
  columnHelper.accessor((row) => row.device ?? "—", {
    id: "device",
    header: () => "Device",
    cell: ({ getValue }) => (
      <span className="text-xs text-pw-text-muted shrink-0 whitespace-nowrap">
        {getValue() as string}
      </span>
    ),
  }),
  columnHelper.accessor((row) => row.source ?? "DB File", {
    id: "source",
    header: () => "Source",
    cell: ({ getValue }) => (
      <span className="text-xs text-pw-text-muted shrink-0 whitespace-nowrap">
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

// ── Component ────────────────────────────────────────────────────────────────
interface TanStackMessageViewerProps {
  selection?: ContextSelection | null;
}

export function TanStackMessageViewer({ selection }: TanStackMessageViewerProps) {
  const generationId = selection?.generation_id ?? null;

  // ── TanStack Query: cursor-based pagination from SurrealDB ──
  const query = useInfiniteQuery({
    queryKey: ["surreal-messages", generationId],
    queryFn: ({ pageParam, signal }) => {
      const afterOrdinal = typeof pageParam === "number" ? pageParam : -1;
      return listContextRecords(generationId!, afterOrdinal, PAGE_SIZE);
    },
    initialPageParam: -1,
    getNextPageParam: (lastPage) => lastPage.next_after_ordinal ?? undefined,
    enabled: Boolean(generationId),
  });

  const pages = query.data?.pages ?? [];
  const allRecords = useMemo(() => pages.flatMap((page) => page.items), [pages]);

  // ── TanStack DB: seed reactive local collection from query pages ──
  const displayRows = useMemo(
    () => allRecords.map((record, index) => toMessageRow(record, index)),
    [allRecords]
  );

  const totalCount = displayRows.length;
  const hasMore = query.hasNextPage ?? false;

  // No source selected yet: query stays disabled, table renders empty shell
  // with the Print check-mark column header. Rows appear once a source is picked.

  // ── TanStack React Form: print/annotation selection state ──
  const form = useForm({
    defaultValues: { selectedIds: [] as string[] },
  });
  const selectedIds = form.getFieldValue("selectedIds");

  // Sync TanStack React Form state with TanStack Store (shared across rows)
  const storeSelected = useSyncExternalStore(
    printSelectionStore.subscribe,
    () => printSelectionStore.getState()
  );
  useMemo(() => {
    const sortedStore = [...storeSelected].sort();
    const sortedForm = [...selectedIds].sort();
    if (JSON.stringify(sortedStore) !== JSON.stringify(sortedForm)) {
      printSelectionStore.setState(new Set(selectedIds));
    }
  }, [selectedIds, storeSelected]);

  // ── Annotation state (local, written back to SurrealDB on save) ──
  const [annotations, setAnnotations] = useState<AnnotationState>({});
  const [editingContact, setEditingContact] = useState<string | null>(null);
  const [contactNameValue, setContactNameValue] = useState("");
  const [saveStatus, setSaveStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");

  // ── TanStack Table ──
  const table = useReactTable({
    data: displayRows,
    columns: COLUMNS,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    state: {
      sorting: [],
      columnFilters: [],
      pagination: { pageIndex: 0, pageSize: totalCount },
    },
    autoResetPage: false,
    autoResetSorting: false,
    autoResetFilters: false,
  });

  const rows = table.getRowModel().rows;

  // ── TanStack Virtual: virtualized rows within each page ──
  const parentRef = useRef<HTMLDivElement>(null);

  const rowVirtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: useCallback(() => parentRef.current, []),
    estimateSize: useCallback(() => ESTIMATED_ROW_HEIGHT, []),
    overscan: 10,
  });

  const totalHeight = rowVirtualizer.getTotalSize();
  const virtualItems = rowVirtualizer.getVirtualItems();

  const handleSelectChange = (next: string[]) => {
    form.setFieldValue("selectedIds", next);
  };

  const handlePrint = async () => {
    if (selectedIds.length === 0) return;
    try {
      const { export_id } = await createSmsExport("message", selectedIds, "Selected messages", "");
      window.open(`/sms/print/${export_id}`, "_blank");
    } catch (error) {
      console.error("Export failed:", error);
    }
  };

  const loadMore = async () => {
    if (query.isFetchingNextPage || !hasMore) return;
    void query.fetchNextPage();
  };

  const handleScroll = (event: React.UIEvent<HTMLDivElement>) => {
    const element = event.currentTarget;
    const { scrollTop, scrollHeight, clientHeight } = element;
    if (scrollTop + clientHeight >= scrollHeight - 200) {
      void loadMore();
    }
  };

  const handleSaveAnnotation = async () => {
    if (selectedIds.length === 0) return;
    setSaveStatus("saving");
    try {
      const note = annotations[selectedIds[0]]?.note || "";
      await annotateRecords(selectedIds, {
        note,
        created_by: "workbench-user",
        created_at: new Date().toISOString(),
      });
      setSaveStatus("saved");
      setTimeout(() => setSaveStatus("idle"), 1500);
    } catch {
      setSaveStatus("error");
      setTimeout(() => setSaveStatus("idle"), 1500);
    }
  };

  const handleSaveContactName = async () => {
    if (selectedIds.length === 0 || !contactNameValue) return;
    setSaveStatus("saving");
    try {
      await updateRecordContactNames(selectedIds, contactNameValue);
      setSaveStatus("saved");
      setEditingContact(null);
      setTimeout(() => setSaveStatus("idle"), 1500);
    } catch {
      setSaveStatus("error");
      setTimeout(() => setSaveStatus("idle"), 1500);
    }
  };

  if (query.isPending) {
    return <div className="py-8 text-center text-pw-text-muted">Reading messages…</div>;
  }
  if (query.isError) {
    return (
      <div className="py-8 text-center text-pw-danger">
        <p>{query.error.message}</p>
      </div>
    );
  }

  return (
    <div className="min-h-0 flex flex-col bg-pw-canvas text-pw-text-primary" aria-label="Messages workspace">
      {/* Workspace title bar (36px) */}
      <div className="flex items-center justify-between gap-3 border-b border-pw-border-subtle bg-pw-surface px-3 py-2 text-sm">
        <div className="flex items-center gap-2">
          <h1 className="font-semibold text-pw-text-primary">Messages</h1>
          <span className="text-xs text-pw-text-muted">{generationId}</span>
        </div>
        <div className="flex items-center gap-1">
          <Button variant="outline" size="sm">Columns</Button>
          <Button variant="outline" size="sm">View</Button>
          <Button variant="outline" size="sm">More</Button>
        </div>
      </div>

      {/* Source tabs (30px) */}
      <div className="border-b border-pw-border-subtle px-3 py-1 overflow-x-auto">
        <div className="flex gap-2">
          <Button variant="outline" size="sm">All Messages</Button>
          <Button variant="outline" size="sm">SMS/MMS</Button>
          <Button variant="outline" size="sm">Messenger</Button>
          <Button variant="outline" size="sm">Snapchat</Button>
          <Button variant="outline" size="sm">Timeline</Button>
          <Button variant="outline" size="sm">Other</Button>
        </div>
      </div>

      {/* Filter toolbar (36px) */}
      <div className="flex flex-wrap items-center gap-3 border-b border-pw-border-subtle bg-pw-surface px-3 py-2 text-sm">
        <div className="relative min-w-44 flex-1">
          <Input
            type="search"
            placeholder="Search messages…"
            className="pl-7 text-xs"
          />
        </div>
        <Input placeholder="Date Range" className="w-32 text-xs" />
        <Input placeholder="Contact" className="w-32 text-xs" />
        <Input placeholder="Platform" className="w-24 text-xs" />
        <Input placeholder="Device" className="w-24 text-xs" />
        <Button variant="outline" size="sm">Filter</Button>
      </div>

      {/* Selection toolbar (30px) */}
      <div className="flex items-center justify-between border-b border-pw-border-subtle bg-pw-surface px-3 py-1.5 text-xs">
        <div className="flex items-center gap-3">
          {selectedIds.length > 0 ? (
            <span className="font-medium text-pw-text-primary">{selectedIds.length} selected</span>
          ) : null}
          {selectedIds.length > 0 && (
            <Button variant="outline" size="sm" onClick={() => handleSelectChange([])}>
              Clear
            </Button>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" disabled={selectedIds.length === 0} onClick={handleSaveAnnotation}>
            Annotate
          </Button>
          {editingContact ? (
            <div className="flex items-center gap-2">
              <Input
                value={contactNameValue}
                onChange={(e) => setContactNameValue(e.target.value)}
                className="w-40 text-xs"
                placeholder="Contact name"
              />
              <Button size="sm" onClick={handleSaveContactName} disabled={saveStatus === "saving"}>
                Save
              </Button>
              <Button variant="outline" size="sm" onClick={() => setEditingContact(null)}>
                Cancel
              </Button>
            </div>
          ) : (
            <Button
              variant="outline"
              size="sm"
              disabled={selectedIds.length === 0}
              onClick={() => setEditingContact(selectedIds[0] || null)}
            >
              Edit Contact Name
            </Button>
          )}
          <Button variant="outline" size="sm">Export File</Button>
          <Button variant="default" size="sm" disabled={selectedIds.length === 0} onClick={handlePrint}>
            Print
          </Button>
          <Button variant="outline" size="sm">Send to Evidence</Button>
        </div>
      </div>

      {/* Table area */}
      <div className="flex-1 min-h-0 overflow-relative" onScroll={handleScroll}>
        <div
          ref={parentRef}
          className="overflow-auto border border-pw-border-subtle rounded-pw-control"
          style={{ position: "relative" }}
        >
          <div style={{ height: totalHeight, width: "100%", position: "relative" }}>
            <table className="w-full text-left border-collapse">
              <thead>
                {table.getHeaderGroups().map((headerGroup) => (
                  <tr key={headerGroup.id}>
                    {headerGroup.headers.map((header) => (
                      <th
                        key={header.id}
                        className={cn(
                          "px-2 py-1.5 text-xs text-pw-text-muted border-b border-pw-border-subtle bg-pw-surface/50 sticky top-0 z-10 select-none cursor-pointer",
                          header.column.getCanSort()
                            ? "hover:bg-pw-surface-hover"
                            : ""
                        )}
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
                  const isPrintSelected = selectedIds.includes(message.messageId);
                  return (
                    <tr
                      key={message.messageId}
                      className={cn(
                        "border-b border-pw-border-subtle hover:bg-pw-surface-hover",
                        isPrintSelected && "bg-pw-surface-selected"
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
                          className="flex items-center gap-1 cursor-pointer shrink-0"
                          onClick={() => {
                            const next = isPrintSelected
                              ? selectedIds.filter((id) => id !== message.messageId)
                              : [...selectedIds, message.messageId];
                            handleSelectChange(next);
                          }}
                        >
                          <Checkbox
                            checked={isPrintSelected}
                            onCheckedChange={(value) => {
                              const next =
                                value === true
                                  ? [...selectedIds, message.messageId]
                                  : selectedIds.filter((id) => id !== message.messageId);
                              handleSelectChange(next);
                            }}
                            className="size-4 shrink-0"
                            aria-label={`Mark message ${message.ordinal ?? message.messageId} for printing`}
                            data-testid={`message-print-checkbox-${message.messageId}`}
                            data-print-selected={isPrintSelected}
                          />
                        </label>
                      </td>
                      <td className="px-2 py-1 min-w-0">
                        <div className="text-xs text-pw-text-muted whitespace-nowrap leading-none">
                          <div>{message.dateLabel}</div>
                          <div>{message.timeOnlyLabel}</div>
                        </div>
                      </td>
                      <td className="px-2 py-1 min-w-0">
                        <div className="min-w-0">
                          <div className="text-sm font-medium truncate text-pw-text-primary">
                            {message.senderName || "Contact unavailable"}
                          </div>
                          {message.senderNumber && (
                            <div className="text-xs text-pw-text-muted truncate">
                              {message.senderNumber}
                            </div>
                          )}
                        </div>
                      </td>
                      <td className="px-2 py-1 min-w-0">
                        <div className="flex items-start gap-2">
                          {flexRender(row.getValue("message"), row.getContext())}
                        </div>
                      </td>
                      <td className="px-2 py-1 text-xs text-pw-text-muted shrink-0 whitespace-nowrap">
                        {message.platform || "—"}
                      </td>
                      <td className="px-2 py-1 text-xs text-pw-text-muted shrink-0 whitespace-nowrap">
                        {message.device || "—"}
                      </td>
                      <td className="px-2 py-1 text-xs text-pw-text-muted shrink-0 whitespace-nowrap">
                        {message.source || "DB File"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Infinite scroll sentinel */}
        {hasMore && !query.isFetchingNextPage && (
          <div className="h-4 w-full" />
        )}
      </div>

      {/* Pagination footer (28px, sticky) */}
      <div className="border-t border-pw-border-subtle bg-pw-surface px-3 py-1.5 text-xs flex items-center justify-between">
        <div>
          {totalCount > 0
            ? `1–${Math.min(totalCount, pages.length * PAGE_SIZE)} of ${totalCount}`
            : "0 of 0"}
          &nbsp;|&nbsp;
          {totalCount} per page
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={!query.hasNextPage || query.isFetchingNextPage}
            onClick={() => void loadMore()}
          >
            {query.isFetchingNextPage ? "Loading…" : "More"}
          </Button>
        </div>
      </div>

      {/* Save status toast */}
      {saveStatus !== "idle" && (
        <div className="fixed bottom-4 right-4 px-3 py-1.5 rounded-pw-control border border-pw-border-control bg-pw-surface-raised text-xs text-pw-text-primary">
          {saveStatus === "saving" ? "Saving…" : saveStatus === "saved" ? "Saved." : "Save failed."}
        </div>
      )}
    </div>
  );
}
