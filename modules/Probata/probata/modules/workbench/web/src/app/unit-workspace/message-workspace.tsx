import {
  useEffect,
  useLayoutEffect,
  useCallback,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type CSSProperties,
  type PointerEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnOrderState,
  type ColumnPinningState,
  type ColumnSizingState,
  type SortingState,
  type VisibilityState,
} from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import { createStore } from "@tanstack/store";
import { createCollection, localOnlyCollectionOptions } from "@tanstack/db";
import { useLiveQuery } from "@tanstack/react-db";
import { useForm } from "@tanstack/react-form";
import { Checkbox } from "@/components/ui/checkbox";
import { MessageBubbleContent } from "@/components/sbv/message-bubble";
import { HumanMessagePreviewDialog } from "./human-message-preview-dialog";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { messageWorkspaceData } from "@/lib/message-workspace-data";
import type { MessageAiScope } from "@/lib/message-ai-scope";
import {
  EMPTY_FILTER,
  WINDOW_SIZE,
  contactLabel,
  displayContactNumbers,
  formatContactDisplay,
  phonePlatform,
  usPhoneDisplay,
  messageContactLabel,
  messageActorLabel,
  peerNumber,
  messageChronologicalSort,
  messagePageDelta,
  messageDirection,
  loadedSelectionState,
  parseSearchMode,
  wantsRelevance,
  messageSearchSort,
  messageSearchLabel,
  easternDateBoundary,
  easternDateTime,
  windowOffsets,
  indexMessageWindows,
  reindexRows,
  rowKey,
  selectRows,
  selectedGroups,
  type Attachment,
  type Conversation,
  type Filter,
  type Message,
  type MessageTable,
  type Selection,
} from "./message-workspace-model";
import { FilterToolbar } from "./message-filter-toolbar";
import "./message-workspace.css";

function handleMessagePageKey(event: KeyboardEvent<HTMLDivElement>) {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
  if (
    event.target instanceof HTMLElement &&
    event.target.closest("input,textarea,select,[contenteditable=true],[role=textbox]")
  )
    return;
  const delta = messagePageDelta(event.key, event.currentTarget.clientHeight);
  if (!delta) return;
  event.preventDefault();
  event.currentTarget.scrollBy({ top: delta, behavior: "instant" });
}

const selectionStore = createStore<Selection>(new Map());
const subscribe = (notify: () => void) => {
  const subscription = selectionStore.subscribe(notify);
  return () => subscription.unsubscribe();
};
const DEFAULT_ORDER = [
  "select",
  "date",
  "contact",
  "direction",
  "body",
  "platform",
  "source",
  "phone",
  "attachments",
  "device",
  "raw",
  "original",
];
const DEFAULT_VISIBILITY = { phone: false, attachments: false, device: false, raw: false, original: false };
const PREF_KEY = "propria-message-workspace-columns-v1";
type Preferences = {
  order: ColumnOrderState;
  visibility: VisibilityState;
  sizing: ColumnSizingState;
  pinning: ColumnPinningState;
  compact: boolean;
  mode: "simplified" | "detailed";
};
const DEFAULT_PREFS: Preferences = {
  order: DEFAULT_ORDER,
  visibility: DEFAULT_VISIBILITY,
  sizing: {},
  pinning: { left: ["select"] },
  compact: false,
  mode: "simplified",
};
function readPrefs(): Preferences {
  try {
    const raw = localStorage.getItem(PREF_KEY);
    if (!raw) return DEFAULT_PREFS;
    const value = JSON.parse(raw) as Partial<Preferences>;
    return {
      ...DEFAULT_PREFS,
      ...value,
      visibility: { ...DEFAULT_VISIBILITY, ...value.visibility },
      pinning: { ...value.pinning, left: ["select", ...(value.pinning?.left ?? []).filter((id) => id !== "select")] },
    };
  } catch {
    return DEFAULT_PREFS;
  }
}
function ctl(props: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button {...props} type={props.type ?? "button"} className={`mw-control ${props.className ?? ""}`} />;
}
const Control = ctl;
const helper = createColumnHelper<Message>();
const scrollAnchors = new Map<string, number>();
const virtualIndexKey = (index: number) => index;
const bubbleEstimate = () => 110;
function shortDate(date?: string | null) {
  if (!date) return "Timestamp unavailable";
  const value = new Date(date);
  return Number.isFinite(value.getTime())
    ? value.toLocaleDateString("en-US", {
        weekday: "short",
        month: "short",
        day: "numeric",
        year: "numeric",
        timeZone: "America/New_York",
      })
    : date;
}
function shortTime(date?: string | null) {
  const value = date && new Date(date);
  return value && Number.isFinite(value.getTime())
    ? value.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: "America/New_York" })
    : "";
}
function Stack({ title, detail }: { title?: ReactNode; detail?: ReactNode }) {
  return (
    <>
      <span className="mw-truncate">{title || "Unknown"}</span>
      {detail && <span className="mw-truncate mw-subtitle">{detail}</span>}
    </>
  );
}
/** Resolve a single origin row on demand without dropping the timeline's scroll position. */
function RawMessageLink({ row, label }: { row: Message; label: string }) {
  const [open, setOpen] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const href = row.source?.raw_href;
  const expected = row.source?.record;
  const source = useQuery({
    queryKey: ["message-raw-record", href, expected],
    enabled: open && !!href,
    retry: false,
    staleTime: 60_000,
    queryFn: async ({ signal }) => {
      if (!href) throw new Error("Missing original record reference.");
      const response = await fetch(href, { signal, credentials: "same-origin", mode: "same-origin" });
      if (!response.ok) throw new Error(`Source request failed (HTTP ${response.status}).`);
      const raw = (await response.json()) as Record<string, unknown>;
      if (!raw.id || (expected && raw.id !== expected)) throw new Error("Original record identity mismatch.");
      return raw;
    },
  });
  if (!href) return <span>{label}</span>;
  const original = source.data;
  const body = original?.body ?? original?.text ?? original?.content;
  return (
    <>
      <a
        href={href}
        aria-label={`View original ${label} record`}
        onClick={(event) => {
          if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
          event.preventDefault();
          setOpen(true);
          dialog.current?.showModal();
        }}
      >
        {label}
      </a>
      <dialog
        ref={dialog}
        className="mw-original"
        aria-label="Original message"
        onClose={() => setOpen(false)}
        onDoubleClick={(event) => event.stopPropagation()}
        onContextMenu={(event) => event.stopPropagation()}
      >
        <header className="mw-panel-head">
          <strong>{label} · Original record</strong>
          <Control onClick={() => dialog.current?.close()}>Close</Control>
        </header>
        {open && source.isPending && <p role="status">Reading original…</p>}
        {source.isError && (
          <p role="alert">
            {source.error.message} <Control onClick={() => void source.refetch()}>Retry</Control>
          </p>
        )}
        {original && (
          <div className="mw-original-content">
            <strong>{messageContactLabel(row)}</strong>
            <div>{peerNumber(row)}</div>
            <time>
              {shortDate(row.date)} {shortTime(row.date)} ET
            </time>
            <p>{typeof body === "string" ? body : "No standalone text field. See the original fields below."}</p>
            <details>
              <summary>Original fields and provenance</summary>
              <pre>{JSON.stringify(original, null, 2)}</pre>
            </details>
          </div>
        )}
      </dialog>
    </>
  );
}

function SourceLinks({ row, raw = true, file = true }: { row: Message; raw?: boolean; file?: boolean }) {
  return (
    <>
      {raw &&
        (row.source?.raw_href ? (
          <RawMessageLink row={row} label={row.platform || "Raw record"} />
        ) : (
          <span className="mw-truncate">Raw link unavailable</span>
        ))}
      {file &&
        (row.source?.href ? (
          <a className="mw-truncate underline" href={row.source.href} target="_blank" rel="noreferrer">
            {row.source.name || "Original Cell file"}
          </a>
        ) : (
          <span className="mw-truncate">Original link unavailable</span>
        ))}
    </>
  );
}
function MediaPreview({ part }: { part: Attachment }) {
  if (!part.href || !part.streamable) return <p>{part.original_name || "Attachment"} · unavailable</p>;
  return (
    <div className="grid gap-1">
      {part.mime.startsWith("image/") && (
        <img src={part.href} alt={part.original_name} loading="lazy" className="mw-attachment" />
      )}
      {part.mime.startsWith("audio/") && <audio controls preload="none" src={part.href} />}
      {part.mime.startsWith("video/") && <video controls preload="none" src={part.href} className="mw-attachment" />}
      <a className="underline break-all" href={part.href} target="_blank" rel="noreferrer">
        {part.original_name || part.mime}
      </a>
    </div>
  );
}

function ResizeHandle({ resize, bottom = false }: { resize: (delta: number) => void; bottom?: boolean }) {
  function start(event: PointerEvent<HTMLDivElement>) {
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    let last = bottom ? event.clientY : event.clientX;
    const node = event.currentTarget;
    const move = (event: globalThis.PointerEvent) => {
      const current = bottom ? event.clientY : event.clientX;
      resize(current - last);
      last = current;
    };
    const end = () => {
      node.removeEventListener("pointermove", move);
      node.removeEventListener("pointerup", end);
      node.removeEventListener("lostpointercapture", end);
    };
    node.addEventListener("pointermove", move);
    node.addEventListener("pointerup", end);
    node.addEventListener("lostpointercapture", end);
  }
  return (
    <div
      role="separator"
      aria-label="Resize panel"
      aria-orientation={bottom ? "horizontal" : "vertical"}
      tabIndex={0}
      className="mw-sash"
      data-bottom={bottom}
      onPointerDown={start}
      onKeyDown={(event) => {
        if (["ArrowLeft", "ArrowUp", "ArrowRight", "ArrowDown"].includes(event.key)) {
          event.preventDefault();
          resize(["ArrowLeft", "ArrowUp"].includes(event.key) ? -12 : 12);
        }
      }}
    />
  );
}

function MessageGrid({
  rows,
  tableId,
  selected,
  prefs,
  setPrefs,
  sorting,
  setSorting,
  ranking,
  inspect,
  scope,
  busy,
  total,
  positions,
  onRangeChange,
  jumpIndex,
  onJumpHandled,
}: {
  rows: Message[];
  jumpIndex: number | null;
  onJumpHandled: () => void;
  total: number;
  positions: ReadonlyMap<string, number>;
  onRangeChange: (start: number, end: number) => void;
  tableId: string;
  singleRaw?: boolean;
  selected: Selection;
  prefs: Preferences;
  setPrefs: React.Dispatch<React.SetStateAction<Preferences>>;
  sorting: SortingState;
  ranking: boolean;
  setSorting: React.Dispatch<React.SetStateAction<SortingState>>;
  inspect: (row: Message) => void;
  scope: string;
  busy: boolean;
}) {
  const columns = useMemo(
    () => [
      helper.display({
        id: "select",
        header: "Select",
        size: 35,
        minSize: 35,
        maxSize: 35,
        enableHiding: false,
        enableResizing: false,
        cell: ({ row }) => (
          <Checkbox
            aria-label={`Select message ${row.original.id}`}
            checked={selected.has(rowKey(tableId, row.original.id))}
            onCheckedChange={(checked) =>
              selectionStore.setState((old) => selectRows(old, tableId, [row.original.id], checked === true))
            }
          />
        ),
      }),
      helper.accessor("date", {
        header: "Date / Time",
        size: 120,
        cell: ({ getValue }) => <Stack title={shortDate(getValue())} detail={shortTime(getValue())} />,
      }),
      helper.display({
        id: "contact",
        header: "Contact / phone",
        size: 190,
        cell: ({ row }) => (
          <Stack
            title={
              row.original.original_address
                ? messageContactLabel(row.original)
                : formatContactDisplay(
                    row.original.annotation?.display_name ||
                      row.original.annotation?.contact_name ||
                      row.original.contact_name ||
                      row.original.sender ||
                      "",
                    phonePlatform(row.original.platform, row.original.kind, row.original.table)
                  )
            }
            detail={prefs.visibility.phone === false ? displayContactNumbers(row.original) : undefined}
          />
        ),
      }),
      helper.display({
        id: "phone",
        header: "Phone",
        size: 145,
        cell: ({ row }) => <span className="mw-truncate">{displayContactNumbers(row.original)}</span>,
      }),
      helper.accessor("direction", {
        header: "Direction",
        size: 92,
        cell: ({ getValue }) => <span>{getValue() || "Unknown"}</span>,
      }),
      helper.accessor("body", {
        header: "Message / attachments",
        size: 420,
        cell: ({ row, getValue }) => (
          <Stack
            title={getValue()}
            detail={
              prefs.visibility.attachments === false && row.original.attachments?.length
                ? row.original.attachments.map((part) => part.original_name || part.mime).join(", ")
                : undefined
            }
          />
        ),
      }),
      helper.display({
        id: "attachments",
        header: "Attachments",
        size: 180,
        cell: ({ row }) => (
          <button type="button" className="mw-truncate text-left underline" onClick={() => inspect(row.original)}>
            {row.original.attachments?.length
              ? row.original.attachments.map((part) => part.original_name || part.mime).join(", ")
              : "-"}
          </button>
        ),
      }),
      helper.display({
        id: "platform",
        header: "Platform / device",
        size: 145,
        cell: ({ row }) => (
          <Stack
            title={row.original.platform}
            detail={
              prefs.visibility.device === false
                ? row.original.device_name || usPhoneDisplay(row.original.device_line || "", true)
                : undefined
            }
          />
        ),
      }),
      helper.display({
        id: "device",
        header: "Device",
        size: 140,
        cell: ({ row }) => (
          <span className="mw-truncate">
            {row.original.device_name || usPhoneDisplay(row.original.device_line || "", true) || "Unknown"}
          </span>
        ),
      }),
      helper.display({
        id: "source",
        header: "Source",
        size: 185,
        cell: ({ row }) => (
          <SourceLinks
            row={row.original}
            raw={prefs.visibility.raw === false}
            file={prefs.visibility.original === false}
          />
        ),
      }),
      helper.display({
        id: "raw",
        header: "Raw DB",
        size: 185,
        cell: ({ row }) => <SourceLinks row={row.original} file={false} />,
      }),
      helper.display({
        id: "original",
        header: "Original Cell",
        size: 185,
        cell: ({ row }) => <SourceLinks row={row.original} raw={false} />,
      }),
    ],
    [selected, tableId, prefs.visibility, inspect]
  );
  const table = useReactTable({
    data: rows,
    columns,
    getRowId: (row) => rowKey(tableId, row.id),
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    state: {
      columnOrder: prefs.order,
      columnVisibility: prefs.visibility,
      columnSizing: prefs.sizing,
      columnPinning: prefs.pinning,
      sorting: ranking ? [] : sorting,
    },
    onSortingChange: setSorting,
    columnResizeMode: "onChange",
    onColumnSizingChange: (update) =>
      setPrefs((old) => ({ ...old, sizing: typeof update === "function" ? update(old.sizing) : update })),
  });
  const ordered = table.getRowModel().rows;
  // Non-date sorts preserve their former loaded-window semantics. Date order
  // always comes from the server, so sparse absolute indices remain stable.
  const sortedByIndex = new Map<number, (typeof ordered)[number]>();
  const localSort = !ranking && sorting.some((item) => item.id !== "date");
  if (localSort) {
    const grouped = new Map<number, typeof ordered>();
    for (const row of ordered) {
      const index = positions.get(row.original.id);
      if (index === undefined) continue;
      const start = Math.floor(index / WINDOW_SIZE) * WINDOW_SIZE;
      const group = grouped.get(start) ?? [];
      group.push(row);
      grouped.set(start, group);
    }
    for (const [start, group] of grouped) group.forEach((row, index) => sortedByIndex.set(start + index, row));
  } else {
    for (const [index, row] of reindexRows(ordered, positions, (row) => row.original.id)) sortedByIndex.set(index, row);
  }
  const scroll = useRef<HTMLDivElement>(null);
  const virtual = useVirtualizer({
    count: total,
    getScrollElement: () => scroll.current,
    estimateSize: () => (prefs.compact ? 28 : 39),
    overscan: 9,
    getItemKey: virtualIndexKey,
    initialOffset: () => (scrollAnchors.get(scope) ?? 0) * (prefs.compact ? 28 : 39),
    onChange: (instance) => {
      if (instance.range) onRangeChange(instance.range.startIndex, instance.range.endIndex);
    },
  });
  useEffect(() => {
    if (jumpIndex !== null && total > 0) {
      virtual.scrollToIndex(jumpIndex, { align: "start" });
      onJumpHandled();
    }
  }, [jumpIndex, total, virtual, onJumpHandled]);
  const sizes = (column: ReturnType<typeof table.getAllLeafColumns>[number]): CSSProperties => ({
    width: column.getSize(),
    minWidth: column.getSize(),
    ...(column.getIsPinned() === "left" ? { left: column.getStart("left") } : {}),
  });
  function reorder(from: string, to: string) {
    if (!from || from === "select" || to === "select") return;
    setPrefs((old) => {
      const order = old.order.filter((id) => id !== from);
      order.splice(order.indexOf(to), 0, from);
      return { ...old, order };
    });
  }
  return (
    <div
      className="mw-scroller"
      ref={scroll}
      tabIndex={0}
      onKeyDown={handleMessagePageKey}
      aria-label="Virtualized message grid"
      aria-busy={busy}
    >
      <div className={`mw-grid ${prefs.compact ? "mw-compact" : ""}`} style={{ width: table.getTotalSize() }}>
        <div className="mw-header" role="row">
          {[
            ...(table.getLeftHeaderGroups()[0]?.headers ?? []),
            ...(table.getCenterHeaderGroups()[0]?.headers ?? []),
            ...(table.getRightHeaderGroups()[0]?.headers ?? []),
          ].map((header) => (
            <div
              key={header.id}
              role="columnheader"
              className={`mw-cell mw-heading ${header.column.getIsPinned() === "left" ? "mw-pinned" : ""}`}
              style={sizes(header.column)}
              draggable={header.id !== "select"}
              onDragStart={(event) => event.dataTransfer.setData("text/plain", header.id)}
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => reorder(event.dataTransfer.getData("text/plain"), header.id)}
            >
              {header.id === "select" ? (
                <Checkbox
                  aria-label="Select all loaded rows"
                  checked={loadedSelectionState(
                    selected,
                    tableId,
                    rows.map((row) => row.id)
                  )}
                  onCheckedChange={(value) =>
                    selectionStore.setState((old) =>
                      selectRows(
                        old,
                        tableId,
                        rows.map((row) => row.id),
                        value === true
                      )
                    )
                  }
                />
              ) : (
                <button
                  type="button"
                  title={
                    header.column.getCanSort()
                      ? header.id === "date"
                        ? "Sort source by date"
                        : "Sort loaded windows"
                      : undefined
                  }
                  disabled={!header.column.getCanSort()}
                  onClick={header.column.getToggleSortingHandler()}
                >
                  {flexRender(header.column.columnDef.header, header.getContext())}
                  {header.column.getIsSorted() === "asc"
                    ? " ASC"
                    : header.column.getIsSorted() === "desc"
                      ? " DESC"
                      : ""}
                </button>
              )}
              {header.column.getCanResize() && (
                <div
                  className="mw-resize-col"
                  onMouseDown={header.getResizeHandler()}
                  onTouchStart={header.getResizeHandler()}
                />
              )}
            </div>
          ))}
        </div>
        <div role="rowgroup" style={{ height: virtual.getTotalSize(), position: "relative" }}>
          {virtual.getVirtualItems().map((item) => {
            const row = sortedByIndex.get(item.index);
            if (!row)
              return (
                <div
                  key={item.index}
                  data-index={item.index}
                  className="mw-row mw-placeholder"
                  style={{ minHeight: prefs.compact ? 28 : 39, transform: `translateY(${item.start}px)` }}
                >
                  Loading message...
                </div>
              );
            return (
              <div
                key={item.index}
                data-index={item.index}
                ref={virtual.measureElement}
                role="row"
                aria-selected={selected.has(row.id)}
                className="mw-row"
                data-direction={messageDirection(row.original.direction)}
                data-stripe={item.index % 2 ? "odd" : "even"}
                style={{ minHeight: prefs.compact ? 28 : 39, transform: `translateY(${item.start}px)` }}
                onDoubleClick={() => inspect(row.original)}
                onContextMenu={(event) => {
                  event.preventDefault();
                  inspect(row.original);
                }}
              >
                {[...row.getLeftVisibleCells(), ...row.getCenterVisibleCells(), ...row.getRightVisibleCells()].map(
                  (cell) => (
                    <div
                      role="cell"
                      key={cell.id}
                      className={`mw-cell ${cell.column.getIsPinned() === "left" ? "mw-pinned" : ""}`}
                      data-column={cell.column.id}
                      style={sizes(cell.column)}
                      onClick={cell.column.id === "body" ? () => inspect(row.original) : undefined}
                    >
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </div>
                  )
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

type AnnotationValues = {
  revision: number;
  important: boolean;
  sentiment: "" | "positive" | "negative" | "neutral";
  disputed: boolean;
  notes: string;
  reviewed: boolean;
  case_relevant: boolean;
  display_name: string;
  contact_id: string;
};
function AnnotationEditor({
  message,
  initial,
  contactName,
  onSaved,
}: {
  message: Message;
  initial: AnnotationValues;
  contactName?: string | null;
  onSaved: () => void;
}) {
  const [error, setError] = useState("");
  const [contactSearch, setContactSearch] = useState("");
  const contacts = useQuery({
    queryKey: ["message-workspace-contacts", contactSearch],
    queryFn: ({ signal }) => messageWorkspaceData.listContacts(contactSearch, signal),
    enabled: contactSearch.trim().length >= 2,
    retry: false,
  });
  const form = useForm({
    defaultValues: initial,
    onSubmit: async ({ value }) => {
      setError("");
      try {
        await messageWorkspaceData.saveAnnotation(message, value);
        onSaved();
      } catch (error) {
        setError(error instanceof Error ? error.message : String(error));
      }
    },
  });
  return (
    <form
      className="grid gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        void form.handleSubmit();
      }}
    >
      <form.Field name="display_name">
        {(field) => (
          <label>
            Display name (message override)
            <input
              value={field.state.value}
              onChange={(event) => field.handleChange(event.target.value)}
              className="mw-control"
            />
          </label>
        )}
      </form.Field>
      <form.Field name="contact_id">
        {(field) => (
          <div className="grid gap-1">
            <label>
              Find associated contact
              <input
                className="mw-control"
                placeholder="Search contacts by name"
                value={contactSearch}
                onChange={(event) => setContactSearch(event.target.value)}
              />
            </label>
            {contacts.isError && <span role="alert">{contacts.error.message}</span>}
            <label>
              Associated contact
              <select
                className="mw-control"
                value={field.state.value}
                onChange={(event) => field.handleChange(event.target.value)}
              >
                <option value="">No association override</option>
                {field.state.value && !contacts.data?.items.some((item) => item.id === field.state.value) && (
                  <option value={field.state.value}>
                    {formatContactDisplay(contactLabel(contactName)) || "Current associated contact"}
                  </option>
                )}
                {contacts.data?.items.map((item) => (
                  <option key={item.id} value={item.id}>
                    {formatContactDisplay(contactLabel(item.name, item.canonical_name)) || "Unnamed contact"}
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}
      </form.Field>
      <form.Field name="notes">
        {(field) => (
          <label>
            Notes
            <textarea
              rows={4}
              value={field.state.value}
              onChange={(event) => field.handleChange(event.target.value)}
              className="border border-pw-border-subtle bg-pw-surface p-1"
            />
          </label>
        )}
      </form.Field>
      <form.Field name="important">
        {(field) => (
          <label className="flex items-center gap-2">
            <Checkbox checked={field.state.value} onCheckedChange={(value) => field.handleChange(value === true)} />
            Important
          </label>
        )}
      </form.Field>
      <form.Field name="reviewed">
        {(field) => (
          <label className="flex items-center gap-2">
            <Checkbox checked={field.state.value} onCheckedChange={(value) => field.handleChange(value === true)} />
            Reviewed
          </label>
        )}
      </form.Field>
      <form.Field name="case_relevant">
        {(field) => (
          <label className="flex items-center gap-2">
            <Checkbox checked={field.state.value} onCheckedChange={(value) => field.handleChange(value === true)} />
            Case relevant
          </label>
        )}
      </form.Field>
      <form.Field name="disputed">
        {(field) => (
          <label className="flex items-center gap-2">
            <Checkbox checked={field.state.value} onCheckedChange={(value) => field.handleChange(value === true)} />
            Disputed
          </label>
        )}
      </form.Field>
      <form.Field name="sentiment">
        {(field) => (
          <label>
            Sentiment
            <select
              value={field.state.value}
              onChange={(event) => field.handleChange(event.target.value as AnnotationValues["sentiment"])}
              className="mw-control"
            >
              <option value="">Unspecified</option>
              <option value="positive">Positive</option>
              <option value="neutral">Neutral</option>
              <option value="negative">Negative</option>
            </select>
          </label>
        )}
      </form.Field>
      <form.Subscribe selector={(state) => state.isSubmitting}>
        {(submitting) => (
          <Control type="submit" disabled={submitting}>
            {submitting ? "Saving..." : "Save annotation"}
          </Control>
        )}
      </form.Subscribe>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
function Inspector({
  message,
  close,
  mode,
  setMode,
  onSaved,
}: {
  message: Message;
  close: () => void;
  mode: "right" | "bottom";
  setMode: (mode: "right" | "bottom") => void;
  onSaved: () => void;
}) {
  const query = useQuery({
    queryKey: ["message-workspace-annotation", message.id],
    queryFn: ({ signal }) => messageWorkspaceData.getAnnotation(message, signal),
    retry: false,
  });
  return (
    <>
      <div className="mw-panel-head">
        <strong>Message inspector</strong>
        <div className="mw-controls">
          <Control onClick={() => setMode(mode === "right" ? "bottom" : "right")}>
            {mode === "right" ? "Dock bottom" : "Dock right"}
          </Control>
          <Control onClick={close}>Close</Control>
        </div>
      </div>
      <div className="mw-panel-content">
        <div>
          <strong>{messageContactLabel(message)}</strong>
          <p>{displayContactNumbers(message)}</p>
          <p>
            {message.date || "Timestamp unavailable"} | {message.direction || "Direction unknown"}
          </p>
          <p>
            {message.platform || "Platform unknown"} |{" "}
            {message.device_name || usPhoneDisplay(message.device_line || "", true) || "Device unknown"}
          </p>
        </div>
        <p className="whitespace-pre-wrap break-words">{message.body}</p>
        <Control onClick={() => void navigator.clipboard.writeText(message.body || "")}>Copy message text</Control>
        {message.attachments?.map((part) => (
          <MediaPreview key={part.media_id} part={part} />
        ))}
        <div className="grid gap-1">
          <strong>Provenance</strong>
          <SourceLinks row={message} />
          {typeof message.lexical_score === "number" && Number.isFinite(message.lexical_score) && (
            <p>BM25 lexical score: {message.lexical_score.toFixed(3)}</p>
          )}
          <details>
            <summary>Source identifiers</summary>
            <p className="break-all">Record: {message.source?.record || message.id}</p>
          </details>
          {message.holder_direction_uncertain && (
            <p>Native received direction retained; the sender and a recipient resolve to the same holder identity.</p>
          )}
          {message.source?.kind && <p>Source kind: {message.source.kind}</p>}
          {message.source_time_status && <p>Source time: {message.source_time_status}</p>}
          {!!message.original_address && <p className="break-all">Original address: {message.original_address}</p>}
          <p className="break-all">Location: {message.source?.location || "Unavailable"}</p>
          <p>
            Version: {message.source?.version || "Unavailable"} | Member: {message.source?.member || "Unavailable"} |
            Position: {message.source?.position ?? "Unavailable"}
          </p>
        </div>
        {query.isPending && <p>Reading annotation...</p>}
        {query.isError && (
          <p role="alert">
            {query.error.message} <Control onClick={() => void query.refetch()}>Retry</Control>
          </p>
        )}
        {query.data && (
          <AnnotationEditor
            key={`${message.id}:${query.data.revision}`}
            message={message}
            contactName={query.data.contact_name}
            initial={{
              revision: query.data.revision,
              important: query.data.important ?? false,
              sentiment: query.data.sentiment ?? "",
              disputed: query.data.disputed ?? false,
              notes: query.data.notes ?? "",
              reviewed: query.data.reviewed ?? false,
              case_relevant: query.data.case_relevant ?? false,
              display_name: query.data.display_name ?? "",
              contact_id: query.data.contact_id ?? "",
            }}
            onSaved={() => {
              void query.refetch();
              onSaved();
            }}
          />
        )}
      </div>
    </>
  );
}
function sourceTableLabel(table?: MessageTable) {
  return table?.id === "message" ? "Katrina Unified" : (table?.label ?? "Select source");
}

function NavigationPanel({
  tables,
  current,
  chooseTable,
  items,
  selected,
  choose,
  close,
  loading,
}: {
  tables: MessageTable[];
  current?: MessageTable;
  chooseTable: (id: string) => void;
  items: Conversation[];
  selected: string;
  choose: (address: string) => void;
  close: () => void;
  loading: boolean;
}) {
  const [search, setSearch] = useState("");
  const phoneContext = phonePlatform(current?.id, current?.label);
  const filtered = items.filter(
    (item) =>
      !search ||
      [
        item.contact_name ?? "",
        item.address,
        formatContactDisplay(item.address, phoneContext),
        ...(item.aliases ?? []),
      ].some((value) => value.toLowerCase().includes(search.toLowerCase()))
  );
  return (
    <>
      <section className="mw-panel mw-source-box" aria-label="Source Table">
        <div className="mw-panel-head">
          <strong>Source Table</strong>
          <Control onClick={close}>Hide</Control>
        </div>
        <div className="mw-panel-content">
          <select
            aria-label="Source table"
            className="mw-control"
            value={current?.id || ""}
            onChange={(event) => {
              setSearch("");
              chooseTable(event.target.value);
            }}
          >
            {!current && <option value="">Select source table</option>}
            {tables.map((table) => (
              <option key={table.id} value={table.id}>
                {sourceTableLabel(table)} ({table.total.toLocaleString()})
              </option>
            ))}
          </select>
          {current?.id === "message" && <p className="mw-subtitle">Unified message timeline</p>}
          {current?.id === "katrina_message" && <p className="mw-subtitle">Separate device timeline</p>}
        </div>
      </section>
      {(current?.kind === "raw" || current?.id === "katrina_message") && (
        <section className="mw-panel mw-conversation-box" aria-label="Conversations">
          <div className="mw-panel-head">
            <strong>Conversations</strong>
          </div>
          <div className="mw-conversation-search">
            <input
              aria-label="Find conversation"
              placeholder="Find conversation"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              className="mw-control"
            />
          </div>
          <div className="mw-nav-list">
            <button type="button" aria-pressed={!selected} onClick={() => choose("")}>
              All conversations
            </button>
            {filtered.map((item, index) => {
              const name =
                formatContactDisplay(contactLabel(item.contact_name, item.address), phoneContext) ||
                `Unnamed conversation ${index + 1}`;
              const address = formatContactDisplay(contactLabel(item.address), phoneContext);
              return (
                <button
                  type="button"
                  key={item.address}
                  aria-pressed={selected === item.address}
                  onClick={() => choose(item.address)}
                  title={name}
                  className="mw-conversation-row"
                >
                  <span className="mw-truncate">{name}</span>
                  <small className="mw-conversation-count">({item.message_count})</small>
                  {phoneContext && address && address !== name && /^\d{10}$/.test(address) && (
                    <small className="mw-subtitle mw-conversation-address">{address}</small>
                  )}
                </button>
              );
            })}
            {loading ? (
              <p role="status">Reading conversations...</p>
            ) : (
              !filtered.length && <p>No conversations found.</p>
            )}
          </div>
        </section>
      )}
    </>
  );
}
type ImportReceipt = {
  run_id: string;
  status: string;
  pending_activities?: { activity_type: string }[];
  result?: { package?: string; native?: { added: number; already_present: number; normalized: number } };
  failure?: string;
  task?: { format?: string };
};
function ImportReceipts({ onComplete }: { onComplete: () => void }) {
  const [items, setItems] = useState<ImportReceipt[]>([]);
  const [state, setState] = useState("Connecting");
  useEffect(() => {
    let socket: WebSocket | undefined;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let initialized = false;
    const completed = new Set<string>();
    const connect = () => {
      if (document.hidden || socket) return;
      const url = new URL("/v1/activity/messages/live", window.location.href);
      url.protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(url);
      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (Array.isArray(data.items)) {
            const receipts = data.items as ImportReceipt[];
            const finished = receipts.filter((item) => item.status === "completed");
            if (initialized && finished.some((item) => !completed.has(item.run_id))) onComplete();
            finished.forEach((item) => completed.add(item.run_id));
            initialized = true;
            setItems(receipts);
            setState("Live");
          }
        } catch {
          setState("Invalid receipt");
        }
      };
      socket.onclose = () => {
        socket = undefined;
        setState("Reconnecting");
        timer = setTimeout(connect, 5000);
      };
    };
    function disconnect() {
      if (timer) clearTimeout(timer);
      if (socket) {
        socket.onclose = null;
        socket.close();
        socket = undefined;
      }
    }
    function visibility() {
      if (document.hidden) disconnect();
      else connect();
    }
    visibility();
    document.addEventListener("visibilitychange", visibility);
    return () => {
      disconnect();
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [onComplete]);
  const running = items.filter((item) => item.status === "running").length;
  const failed = items.filter((item) => !["running", "completed"].includes(item.status)).length;
  return (
    <details className="mw-pop">
      <summary className="mw-control">
        Imports | {state === "Live" ? (running ? `${running} running` : items[0]?.status || "Idle") : state}
      </summary>
      <div className="mw-pop-panel">
        {failed > 0 && <strong>{failed} failed</strong>}
        {items.map((item) => (
          <div key={item.run_id}>
            <strong>{item.result?.package || item.task?.format || "Message import"}</strong>
            <p>
              {item.status}{" "}
              {item.result?.native
                ? `| ${item.result.native.added} RAW | ${item.result.native.already_present} duplicates | ${item.result.native.normalized} normalized`
                : item.failure || item.pending_activities?.[0]?.activity_type || ""}
            </p>
          </div>
        ))}
        {!items.length && <p>No recent receipts.</p>}
      </div>
    </details>
  );
}

// The established SBV conversation bubble is the presentation; the workspace
// owns the same selection, bounded query page, and variable-height virtual rows.
function SimplifiedMessageList({
  singleRaw,
  rows,
  tableId,
  selected,
  inspect,
  scope,
  busy,
  total,
  positions,
  onRangeChange,
  jumpIndex,
  onJumpHandled,
}: Pick<
  React.ComponentProps<typeof MessageGrid>,
  | "rows"
  | "tableId"
  | "singleRaw"
  | "selected"
  | "inspect"
  | "scope"
  | "busy"
  | "total"
  | "positions"
  | "onRangeChange"
  | "jumpIndex"
  | "onJumpHandled"
>) {
  const scroll = useRef<HTMLDivElement>(null);
  const rowsByIndex = reindexRows(rows, positions, (row) => row.id);
  const virtual = useVirtualizer({
    count: total,
    getScrollElement: () => scroll.current,
    estimateSize: bubbleEstimate,
    overscan: 7,
    getItemKey: virtualIndexKey,
    initialOffset: () => (scrollAnchors.get(scope) ?? 0) * 110,
    onChange: (instance) => {
      if (instance.range) onRangeChange(instance.range.startIndex, instance.range.endIndex);
    },
  });
  useEffect(() => {
    if (jumpIndex !== null && total > 0) {
      virtual.scrollToIndex(jumpIndex, { align: "start" });
      onJumpHandled();
    }
  }, [jumpIndex, total, virtual, onJumpHandled]);
  return (
    <div
      className="mw-scroller mw-bubble-scroller"
      ref={scroll}
      tabIndex={0}
      onKeyDown={handleMessagePageKey}
      aria-label="Conversation messages"
      aria-busy={busy}
    >
      <div style={{ height: virtual.getTotalSize(), position: "relative" }}>
        {virtual.getVirtualItems().map((item) => {
          const row = rowsByIndex.get(item.index);
          if (!row)
            return (
              <article
                key={item.index}
                className="mw-bubble-row mw-placeholder"
                style={{ minHeight: 110, transform: `translateY(${item.start}px)` }}
              >
                Loading message...
              </article>
            );
          const identity = rowKey(tableId, row.id);
          const direction = messageDirection(row.direction);
          const actor = messageActorLabel(row);
          const number = peerNumber(row);
          const peer = contactLabel(row.annotation?.display_name, row.annotation?.contact_name, row.contact_name);
          const name = direction === "unknown" || row.holder_direction_uncertain ? actor : peer || actor;
          const showNumber = number && name.replace(/\D/g, "") !== number.replace(/\D/g, "");
          const platform = row.platform || row.kind || "Source";
          return (
            <article
              key={item.index}
              data-index={item.index}
              ref={virtual.measureElement}
              className="mw-bubble-row"
              style={{ transform: `translateY(${item.start}px)` }}
              onDoubleClick={() => inspect(row)}
              onContextMenu={(event) => {
                event.preventDefault();
                inspect(row);
              }}
            >
              <MessageBubbleContent
                direction={direction === "outgoing" ? "out" : direction === "incoming" ? "in" : "unknown"}
                body={row.body ?? null}
                senderLabel={
                  singleRaw && direction !== "unknown" && !row.holder_direction_uncertain ? undefined : (
                    <span className="mw-peer" title={actor}>
                      {name}
                      {showNumber && <small>{number}</small>}
                    </span>
                  )
                }
                sourceLink={
                  <div className="mw-platform">
                    <RawMessageLink row={row} label={platform} />
                  </div>
                }
                highlighted={selected.has(identity)}
                messageId={row.id}
                wide={row.attachments?.some((part) => part.mime.startsWith("audio/"))}
                footer={
                  <div className="mw-bubble-footer">
                    <time dateTime={row.date ?? undefined}>
                      {shortDate(row.date)} {shortTime(row.date)}
                    </time>
                    <label className="mw-controls">
                      <Checkbox
                        aria-label={`Select message ${item.index + 1} from ${actor}`}
                        checked={selected.has(identity)}
                        onCheckedChange={(checked) =>
                          selectionStore.setState((old) => selectRows(old, tableId, [row.id], checked === true))
                        }
                      />
                      Select
                    </label>
                    <button type="button" className="underline" onClick={() => inspect(row)}>
                      {row.annotation?.notes ? "Edit note" : "Details"}
                    </button>
                  </div>
                }
              >
                {row.annotation?.case_relevant && <span className="mw-relevant">Relevant</span>}
                {row.annotation?.notes && <p className="mw-note">Note · {row.annotation.notes}</p>}
                {row.attachments?.map((part) => (
                  <MediaPreview key={part.media_id} part={part} />
                ))}
              </MessageBubbleContent>
            </article>
          );
        })}
      </div>
    </div>
  );
}

// One reactive in-memory collection for the bounded current query window.
// Query remains the sole network cache; DB indexes drive the rendered table.
function ReactiveGrid({ rows, ...props }: React.ComponentProps<typeof MessageGrid>) {
  const [collection] = useState(() =>
    createCollection(localOnlyCollectionOptions<Message, string>({ getKey: (row) => row.id, initialData: rows }))
  );
  const previousRows = useRef(new Map(rows.map((row) => [row.id, row])));
  useEffect(() => {
    const next = new Set(rows.map((row) => row.id));
    const remove = [...collection.state.keys()].filter((id) => !next.has(id));
    if (remove.length) collection.delete(remove);
    for (const row of rows) {
      if (collection.has(row.id)) {
        if (previousRows.current.get(row.id) !== row)
          collection.update(row.id, (draft) => {
            Object.assign(draft, row);
          });
      } else collection.insert(row);
    }
    previousRows.current = new Map(rows.map((row) => [row.id, row]));
  }, [collection, rows]);
  const { data } = useLiveQuery((query) => query.from({ message: collection }));
  return props.prefs.mode === "simplified" ? (
    <SimplifiedMessageList {...props} rows={data ?? rows} />
  ) : (
    <MessageGrid {...props} rows={data ?? rows} />
  );
}
interface MessageWorkspaceProps {
  aiHostRef?: (element: HTMLDivElement | null) => void;
  onAiScopeChange?: (scope: MessageAiScope | null) => void;
}
export function MessageWorkspace({ aiHostRef, onAiScopeChange }: MessageWorkspaceProps = {}) {
  const queryClient = useQueryClient();
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const [prefs, setPrefs] = useState(readPrefs);
  const [sorting, setSorting] = useState<SortingState>([]);
  const [leftOpen, setLeftOpen] = useState(true);
  const [leftWidth, setLeftWidth] = useState(215);
  const [rightWidth, setRightWidth] = useState(310);
  const [inspectorHeight, setInspectorHeight] = useState(220);
  const [dock, setDock] = useState<"right" | "bottom">("right");
  const [inspector, setInspector] = useState<Message | null>(null);
  const [receipts, setReceipts] = useState<
    {
      export_id: string;
      message_count: number;
      kind: string;
      downloadUrl: string;
      printUrl: string;
      duplicates_removed?: number;
    }[]
  >([]);
  const [exportError, setExportError] = useState("");
  const [exportBusy, setExportBusy] = useState(false);
  const selected = useSyncExternalStore(subscribe, selectionStore.get);
  const requestedTable = params.get("mw_table") || "";
  const requestedThread = params.get("mw_thread") || "";
  const jumpAbort = useRef<AbortController | null>(null);
  const [jumpIndex, setJumpIndex] = useState<number | null>(null);
  const [jumping, setJumping] = useState(false);
  const [jumpNotice, setJumpNotice] = useState("");
  function onJumpHandled() {
    setJumpIndex(null);
  }
  const [visible, setVisible] = useState<{ scope: string; start: number; end: number } | null>(null);
  const filter: Filter = {
    ...EMPTY_FILTER,
    q: params.get("mw_q") || "",
    from: params.get("mw_from") || "",
    to: params.get("mw_to") || "",
    mode: parseSearchMode(params.get("mw_mode")),
    order:
      params.get("mw_order") === "relevance" &&
      parseSearchMode(params.get("mw_mode")) === "standard" &&
      !!params.get("mw_q")?.trim()
        ? "relevance"
        : "chronological",
    contact: params.get("mw_contact") || "",
    platform: params.get("mw_platform") || "",
    device: params.get("mw_device") || "",
    direction: params.get("mw_direction") || "",
  };
  const filterKey = JSON.stringify(filter);
  const setParams = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    void navigate.push(`/workspace?${next}`);
  };
  const tables = useQuery({
    queryKey: ["message-workspace-tables"],
    queryFn: ({ signal }) => messageWorkspaceData.listTables(signal),
    retry: false,
    staleTime: 120_000,
    gcTime: 600_000,
    refetchOnWindowFocus: false,
  });
  const choices = tables.data?.items ?? [];
  const current =
    choices.find((item) => item.id === requestedTable) ??
    (!requestedTable ? (choices.find((item) => item.id === "message") ?? choices[0]) : undefined);
  const isRaw = current?.kind === "raw";
  const hasConversations = isRaw || current?.id === "katrina_message";
  const effectivePlatform = current?.kind === "normalized" ? filter.platform : "";
  const threadScope = hasConversations ? requestedThread : "";
  // Exactly the same filter coordinates are forwarded to AI as to the rows API.
  // Serialize the small locator to avoid raising a new parent state update on
  // every virtual scroll render.
  const aiScopeKey = JSON.stringify(
    current
      ? ({
          table: current.id,
          address: threadScope || undefined,
          q: filter.q || undefined,
          from: easternDateBoundary(filter.from),
          to: easternDateBoundary(filter.to, true),
          mode: filter.mode,
          contact: filter.contact || undefined,
          platform: effectivePlatform || undefined,
          device: filter.device || undefined,
          direction: filter.direction || undefined,
        } satisfies MessageAiScope)
      : null
  );
  useLayoutEffect(() => {
    onAiScopeChange?.(JSON.parse(aiScopeKey) as MessageAiScope | null);
  }, [aiScopeKey, onAiScopeChange]);
  useEffect(() => () => onAiScopeChange?.(null), [onAiScopeChange]);
  const conversations = useQuery({
    queryKey: ["message-workspace-conversations", current?.id],
    queryFn: ({ signal }) => messageWorkspaceData.listConversations(current!.id, signal),
    enabled: hasConversations,
    retry: false,
    staleTime: 120_000,
    gcTime: 600_000,
    refetchOnWindowFocus: false,
  });
  const threads = conversations.data?.items ?? [];
  const chronologicalSort = messageChronologicalSort(prefs.mode, sorting.find((value) => value.id === "date")?.desc);
  const chronologicalFilterKey = JSON.stringify({ ...filter, order: "chronological" });
  const chronologicalScope = JSON.stringify([current?.id, threadScope, chronologicalFilterKey, chronologicalSort]);
  const rankedScope = JSON.stringify([current?.id, threadScope, filterKey, "relevance"]);
  function windowQuery(offset: number, queryScope: string, sort: "asc" | "desc" | "relevance", enabled = true) {
    return {
      queryKey: ["message-workspace-page", queryScope, offset],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        messageWorkspaceData.readWindow(
          {
            table: current!.id,
            address: threadScope || undefined,
            q: filter.q,
            from: easternDateBoundary(filter.from),
            to: easternDateBoundary(filter.to, true),
            mode: filter.mode,
            contact: filter.contact,
            platform: effectivePlatform,
            device: filter.device,
            direction: filter.direction,
            sort,
            offset,
            limit: WINDOW_SIZE,
          },
          signal
        ),
      enabled: !!current && enabled,
      retry: false as const,
      staleTime: 120_000,
      gcTime: 600_000,
      refetchOnWindowFocus: false,
    };
  }
  // Chronological first page is also the real server readiness check. Never
  // request relevance when the server reports literal fallback instead of BM25.
  const baseline = useQuery(windowQuery(0, chronologicalScope, chronologicalSort));
  const serverSort = messageSearchSort(filter, baseline.data?.search_backend, chronologicalSort);
  const ranking = serverSort === "relevance";
  const ranked = useQuery(windowQuery(0, rankedScope, "relevance", ranking));
  const scope = ranking ? rankedScope : chronologicalScope;
  const first = ranking ? ranked : baseline;
  useEffect(
    () => () => {
      jumpAbort.current?.abort();
    },
    [scope]
  );
  function onRangeChange(start: number, end: number) {
    scrollAnchors.set(scope, start);
    setVisible((previous) =>
      previous?.scope === scope && previous.start === start && previous.end === end ? previous : { scope, start, end }
    );
  }
  const anchor = scrollAnchors.get(scope) ?? 0;
  const range = visible?.scope === scope ? visible : { start: anchor, end: anchor + 20 };
  const total = first.data?.total ?? first.data?.items.length ?? 0;
  const startBlock = Math.floor(range.start / WINDOW_SIZE) * WINDOW_SIZE;
  const endBlock = Math.floor(range.end / WINDOW_SIZE) * WINDOW_SIZE;
  const offsets = useMemo(() => windowOffsets(startBlock, endBlock, total), [startBlock, endBlock, total]);
  const otherOffsets = useMemo(() => offsets.filter((offset) => offset !== 0), [offsets]);
  useEffect(() => {
    // Retain recent inactive windows for quick returns, but cap retained records.
    const inactive = queryClient.getQueryCache().findAll({ queryKey: ["message-workspace-page"], type: "inactive" });
    inactive
      .sort((a, b) => b.state.dataUpdatedAt - a.state.dataUpdatedAt)
      .slice(24)
      .forEach((query) => queryClient.removeQueries({ queryKey: query.queryKey, exact: true, type: "inactive" }));
  }, [queryClient, scope, startBlock, endBlock]);
  const windows = useQueries({
    queries: otherOffsets.map((offset) => windowQuery(offset, scope, serverSort)),
    combine: (results) => ({
      data: results.map((result) => result.data),
      isFetching: results.some((result) => result.isFetching),
      error: results.find((result) => result.isError)?.error,
    }),
  });
  const sparse = useMemo(
    () =>
      indexMessageWindows(
        offsets.map((offset) => ({
          offset,
          items: offset === 0 ? first.data?.items : windows.data[otherOffsets.indexOf(offset)]?.items,
        }))
      ),
    [offsets, otherOffsets, first.data, windows.data]
  );
  const rows = sparse.rows;
  const visibleRow = rows.find((row) => sparse.positions.get(row.id) === range.start) ?? rows[0];
  const activeThread = isRaw && threadScope ? threads.find((item) => item.address === threadScope) : undefined;
  const rawHeading = activeThread && contactLabel(activeThread.contact_name, visibleRow?.contact_name);
  const rawNumber =
    activeThread &&
    ((visibleRow && peerNumber(visibleRow)) ||
      formatContactDisplay(contactLabel(activeThread.address), phonePlatform(current?.id, current?.label)));
  const page = {
    isFetching: first.isFetching || windows.isFetching,
    isLoading: first.isLoading,
    isError: first.isError || !!windows.error,
    error: first.error || windows.error,
    refetch: () => {
      void queryClient.invalidateQueries({ queryKey: ["message-workspace-page", scope] });
      if (ranking) void queryClient.invalidateQueries({ queryKey: ["message-workspace-page", chronologicalScope] });
    },
  };
  async function jumpToDate(day: string, time: string) {
    if (ranking) {
      setJumpNotice("Jump to date/time uses chronological order. Choose Chronological in Advanced filters to jump.");
      return;
    }
    const date = easternDateTime(day, time || "00:00");
    if (!date) {
      setJumpNotice("Enter a valid Eastern date and time. The spring-forward hour does not exist.");
      return;
    }
    if (!current || !total) {
      setJumpNotice("No matching messages to jump to.");
      return;
    }
    jumpAbort.current?.abort();
    const controller = new AbortController();
    jumpAbort.current = controller;
    setJumping(true);
    setJumpNotice("");
    try {
      const from = easternDateBoundary(filter.from);
      const to = easternDateBoundary(filter.to, true);
      const before = from !== undefined && date < from;
      const after = to !== undefined && date >= to;
      let target: number;
      if (before || after) {
        target = chronologicalSort === "asc" ? (before ? 0 : total - 1) : before ? total - 1 : 0;
        setJumpNotice("Requested date is outside the active date range; jumped to its nearest end.");
      } else {
        const count = await messageWorkspaceData.readWindow(
          {
            table: current.id,
            address: threadScope || undefined,
            q: filter.q,
            mode: filter.mode,
            contact: filter.contact,
            platform: effectivePlatform,
            device: filter.device,
            direction: filter.direction,
            from: chronologicalSort === "asc" ? from : new Date(Date.parse(date) + 1).toISOString(),
            to: chronologicalSort === "asc" ? date : to,
            sort: chronologicalSort,
            offset: 0,
            limit: 1,
          },
          controller.signal
        );
        if (count.total === undefined) throw new Error("Source did not return a date count.");
        target = Math.min(total - 1, count.total);
      }
      if (!controller.signal.aborted) setJumpIndex(target);
    } catch (error) {
      if (!controller.signal.aborted) setJumpNotice(error instanceof Error ? error.message : String(error));
    } finally {
      if (jumpAbort.current === controller) setJumping(false);
    }
  }
  const exportForm = useForm({ defaultValues: { title: "Selected messages", notes: "" }, onSubmit: () => undefined });
  useEffect(() => {
    try {
      localStorage.setItem(PREF_KEY, JSON.stringify(prefs));
    } catch {}
  }, [prefs]);
  function chooseTable(id: string) {
    setJumpIndex(null);
    setJumpNotice("");
    setInspector(null);
    setParams({
      mw_table: id,
      mw_thread: "",
      mw_page: "0",
      ...(choices.find((table) => table.id === id)?.kind === "raw" ? { mw_platform: "" } : {}),
    });
  }
  function chooseThread(id: string) {
    setJumpIndex(null);
    setJumpNotice("");
    setInspector(null);
    setParams({ mw_thread: id, mw_page: "0" });
  }
  function applyFilter(value: Filter) {
    setParams({
      mw_q: value.q.trim(),
      mw_from: value.from,
      mw_to: value.to,
      mw_mode: value.mode,
      mw_order: wantsRelevance(value) ? "relevance" : "",
      mw_contact: value.contact,
      mw_platform: value.platform,
      mw_device: value.device,
      mw_direction: value.direction,
      mw_page: "0",
    });
  }
  async function exportSelection(kind: "print" | "sqlite" | "html" | "csv" | "json" | "evidence") {
    const groups = selectedGroups(selectionStore.state);
    if (!groups.length) return;
    setExportBusy(true);
    setExportError("");
    const popup = kind === "print" ? window.open("about:blank", "_blank") : null;
    try {
      const result = await messageWorkspaceData.createExport(groups, {
        title: exportForm.getFieldValue("title"),
        notes: exportForm.getFieldValue("notes"),
        evidence: kind === "evidence",
      });
      const downloadUrl =
        kind === "print" || kind === "evidence" || kind === "sqlite"
          ? result.downloadUrl
          : messageWorkspaceData.downloadUrl(result.export_id, kind);
      setReceipts((previous) => [...previous, { ...result, downloadUrl, kind }]);
      if (kind === "print") {
        if (popup) popup.location.assign(result.printUrl);
        else window.location.assign(result.printUrl);
      } else {
        const link = document.createElement("a");
        link.href = downloadUrl;
        link.download = "";
        link.click();
      }
    } catch (error) {
      popup?.close();
      setExportError(error instanceof Error ? error.message : String(error));
    } finally {
      setExportBusy(false);
    }
  }
  async function cleanExport(id: string) {
    try {
      await messageWorkspaceData.cleanupExport(id);
      setReceipts((previous) => previous.filter((receipt) => receipt.export_id !== id));
    } catch (error) {
      setExportError(error instanceof Error ? error.message : String(error));
    }
  }
  function inspect(row: Message) {
    setInspector({ ...row, table: current?.id });
  }
  const refresh = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["message-workspace-page"] });
    void queryClient.invalidateQueries({ queryKey: ["message-workspace-tables"] });
    void queryClient.invalidateQueries({ queryKey: ["message-workspace-conversations"] });
    void queryClient.invalidateQueries({ queryKey: ["message-workspace-facets"] });
  }, [queryClient]);
  const inspectorBody = inspector ? (
    <Inspector
      key={inspector.id}
      message={inspector}
      close={() => setInspector(null)}
      mode={dock}
      setMode={setDock}
      onSaved={refresh}
    />
  ) : null;
  return (
    <section className="mw" aria-label="Message workspace">
      <header className="mw-bar mw-title">
        <div className="mw-controls">
          <strong>Messages</strong>
          <span className="mw-subtitle">
            {current?.total.toLocaleString() ?? "-"} records | {sourceTableLabel(current)}
          </span>
        </div>
        <div className="mw-controls">
          <div className="mw-controls" role="group" aria-label="Message view">
            <Control
              aria-pressed={prefs.mode === "simplified"}
              onClick={() => setPrefs((old) => ({ ...old, mode: "simplified" }))}
            >
              Simplified
            </Control>
            <Control
              aria-pressed={prefs.mode === "detailed"}
              onClick={() => setPrefs((old) => ({ ...old, mode: "detailed" }))}
            >
              Detailed
            </Control>
          </div>
          {prefs.mode === "detailed" && (
            <>
              <details className="mw-pop">
                <summary className="mw-control">Columns</summary>
                <div className="mw-pop-panel">
                  {DEFAULT_ORDER.filter((id) => id !== "select").map((id) => (
                    <div key={id} className="flex items-center gap-2">
                      <label>
                        <input
                          type="checkbox"
                          checked={prefs.visibility[id] !== false}
                          onChange={(event) =>
                            setPrefs((old) => ({
                              ...old,
                              visibility: { ...old.visibility, [id]: event.target.checked },
                            }))
                          }
                        />{" "}
                        {id}
                      </label>
                      <Control
                        onClick={() =>
                          setPrefs((old) => ({
                            ...old,
                            pinning: {
                              left: old.pinning.left?.includes(id)
                                ? old.pinning.left.filter((key) => key !== id)
                                : [...(old.pinning.left ?? ["select"]), id],
                            },
                          }))
                        }
                      >
                        {prefs.pinning.left?.includes(id) ? "Unpin" : "Pin"}
                      </Control>
                    </div>
                  ))}
                  <Control onClick={() => setPrefs((old) => ({ ...DEFAULT_PREFS, mode: old.mode }))}>
                    Reset columns
                  </Control>
                </div>
              </details>
              <details className="mw-pop">
                <summary className="mw-control">View</summary>
                <div className="mw-pop-panel">
                  <Control onClick={() => setPrefs((old) => ({ ...old, compact: !old.compact }))}>
                    {prefs.compact ? "Show 39px rows" : "Single-line 28px"}
                  </Control>
                  <Control onClick={() => setLeftOpen(!leftOpen)}>
                    {leftOpen ? "Collapse" : "Expand"} navigation
                  </Control>
                  <Control onClick={() => setDock(dock === "right" ? "bottom" : "right")}>
                    Dock inspector {dock === "right" ? "bottom" : "right"}
                  </Control>
                </div>
              </details>
              <details className="mw-pop">
                <summary className="mw-control">More</summary>
                <div className="mw-pop-panel">
                  <Control onClick={refresh}>Refresh messages</Control>
                  <Control onClick={() => setParams({ mw_legacy: "1" })}>Open previous table viewer</Control>
                  <a className="underline" href="/sbv/" target="_blank" rel="noreferrer">
                    Open native SBV compatibility viewer
                  </a>
                  <p>
                    Date sorting applies to the source; other sorts apply within each loaded window. Drag headers to
                    reorder; drag dividers to resize.
                  </p>
                </div>
              </details>
            </>
          )}
          <div hidden={prefs.mode === "simplified"}>
            <ImportReceipts onComplete={refresh} />
          </div>
        </div>
      </header>
      {aiHostRef && <div className="mw-bar mw-ai-host" ref={aiHostRef} />}
      <FilterToolbar
        key={JSON.stringify([current?.id, threadScope, filterKey])}
        initial={filter}
        onApply={applyFilter}
        showPlatform={current?.kind === "normalized"}
        table={current?.id}
        address={threadScope || undefined}
        jump={(day, time) => void jumpToDate(day, time)}
        jumping={jumping}
        visibleDate={visibleRow?.date}
      />
      {jumpNotice && (
        <div role="status" className="mw-status">
          {jumpNotice}
          <Control onClick={() => setJumpNotice("")}>Dismiss</Control>
        </div>
      )}
      <div className="mw-bar mw-selection" aria-label="Selection toolbar">
        <span>{selected.size} selected</span>
        <Control disabled={!selected.size} onClick={() => selectionStore.setState(() => new Map())}>
          Clear
        </Control>
        <details className="mw-pop">
          <summary className="mw-control">Export options</summary>
          <div className="mw-pop-panel">
            <exportForm.Field name="title">
              {(field) => (
                <label>
                  Title
                  <input
                    className="mw-control"
                    value={field.state.value}
                    onChange={(event) => field.handleChange(event.target.value)}
                  />
                </label>
              )}
            </exportForm.Field>
            <exportForm.Field name="notes">
              {(field) => (
                <label>
                  Notes
                  <textarea value={field.state.value} onChange={(event) => field.handleChange(event.target.value)} />
                </label>
              )}
            </exportForm.Field>
            <Control disabled={!selected.size || exportBusy} onClick={() => void exportSelection("sqlite")}>
              Download SQLite file
            </Control>
            <Control disabled={!selected.size || exportBusy} onClick={() => void exportSelection("html")}>
              Download HTML
            </Control>
            <Control disabled={!selected.size || exportBusy} onClick={() => void exportSelection("csv")}>
              Download CSV
            </Control>
            <Control disabled={!selected.size || exportBusy} onClick={() => void exportSelection("json")}>
              Download JSON
            </Control>
          </div>
        </details>
        <Control disabled={!selected.size || exportBusy} onClick={() => void exportSelection("print")}>
          Print / Save PDF
        </Control>
        <Control disabled={!selected.size || exportBusy} onClick={() => void exportSelection("evidence")}>
          Evidence package
        </Control>
        <HumanMessagePreviewDialog groups={selectedGroups(selected)} />
        {!leftOpen && <Control onClick={() => setLeftOpen(true)}>Message sources</Control>}
        <label
          className="mw-select-all"
          title={
            rows.length === total
              ? `Select all ${total.toLocaleString()} matching messages`
              : `Select all ${rows.length.toLocaleString()} loaded matching messages, out of ${total.toLocaleString()}`
          }
        >
          <Checkbox
            aria-label={rows.length === total ? "Select all matching messages" : "Select all loaded matching messages"}
            disabled={!rows.length}
            checked={loadedSelectionState(
              selected,
              current?.id || "",
              rows.map((row) => row.id)
            )}
            onCheckedChange={(value) =>
              selectionStore.setState((old) =>
                selectRows(
                  old,
                  current?.id || "",
                  rows.map((row) => row.id),
                  value === true
                )
              )
            }
          />
          All
        </label>
      </div>
      {exportError && (
        <div role="alert" className="mw-status">
          {exportError}
        </div>
      )}
      {receipts.length > 0 && (
        <details className="mw-status">
          <summary>
            {receipts.length} temporary export{receipts.length === 1 ? "" : "s"}
          </summary>
          {receipts.map((receipt) => (
            <div key={receipt.export_id} role="status" className="mw-controls">
              <span>
                {receipt.message_count} records saved
                {receipt.duplicates_removed
                  ? ` (${receipt.duplicates_removed} duplicate source representations removed)`
                  : ""}{" "}
                | {receipt.kind}
              </span>
              <a className="underline" href={receipt.downloadUrl} download>
                Download again
              </a>
              <a className="underline" href={receipt.printUrl} target="_blank" rel="noreferrer">
                Reopen print preview
              </a>
              <Control onClick={() => void cleanExport(receipt.export_id)}>Clean up temporary export</Control>
            </div>
          ))}
        </details>
      )}
      <div className="mw-body">
        {leftOpen && (
          <>
            <aside className="mw-sidebar" style={{ width: leftWidth }}>
              <NavigationPanel
                tables={choices}
                current={current}
                chooseTable={chooseTable}
                items={threads}
                selected={threadScope}
                loading={conversations.isLoading}
                choose={chooseThread}
                close={() => setLeftOpen(false)}
              />
            </aside>
            <ResizeHandle resize={(delta) => setLeftWidth((value) => Math.min(430, Math.max(140, value + delta)))} />
          </>
        )}
        <div className="mw-main">
          {activeThread && (
            <header className="mw-thread-heading">
              <strong>{rawHeading || rawNumber || "Conversation"}</strong>
              {rawHeading && rawNumber && rawHeading !== rawNumber && <span>{rawNumber}</span>}
            </header>
          )}
          {tables.isError && (
            <div role="alert" className="mw-status">
              {tables.error.message} <Control onClick={() => void tables.refetch()}>Retry</Control>
            </div>
          )}
          {conversations.isError && (
            <div role="alert" className="mw-status">
              {conversations.error.message} <Control onClick={() => void conversations.refetch()}>Retry</Control>
            </div>
          )}
          {page.isError && (
            <div role="alert" className="mw-status">
              {page.error?.message || "Could not load message window"}{" "}
              <Control onClick={() => void page.refetch()}>Retry</Control>
            </div>
          )}
          {tables.isLoading || page.isLoading ? (
            <div role="status" className="mw-status">
              Reading messages...
            </div>
          ) : !current ? (
            <div className="mw-status">Source unavailable or not selected.</div>
          ) : total === 0 && !page.isError ? (
            <div className="mw-status">No matching messages.</div>
          ) : null}
          <ReactiveGrid
            key={scope}
            singleRaw={!!activeThread}
            rows={rows}
            tableId={current?.id || ""}
            selected={selected}
            prefs={prefs}
            setPrefs={setPrefs}
            sorting={sorting}
            ranking={ranking}
            setSorting={(value) => {
              setSorting(ranking && typeof value === "function" ? value([]) : value);
              if (filter.order === "relevance") setParams({ mw_order: "" });
            }}
            inspect={inspect}
            scope={scope}
            busy={page.isFetching}
            total={total}
            positions={sparse.positions}
            onRangeChange={onRangeChange}
            jumpIndex={jumpIndex}
            onJumpHandled={onJumpHandled}
          />
          {inspectorBody && dock === "bottom" && (
            <>
              <ResizeHandle
                bottom
                resize={(delta) => setInspectorHeight((value) => Math.max(130, Math.min(420, value - delta)))}
              />
              <aside className="mw-panel mw-inspector mw-inspector-bottom" style={{ height: inspectorHeight }}>
                {inspectorBody}
              </aside>
            </>
          )}
        </div>
        {inspectorBody && dock === "right" && (
          <>
            <ResizeHandle resize={(delta) => setRightWidth((value) => Math.max(220, Math.min(550, value - delta)))} />
            <aside className="mw-panel mw-inspector" style={{ width: rightWidth }}>
              {inspectorBody}
            </aside>
          </>
        )}
      </div>
      <footer className="mw-bar mw-footer">
        <span>
          {total ? Math.min(range.start + 1, total) : 0}-{Math.min(range.end + 1, total)} of {total.toLocaleString()}
        </span>
        <span>
          {rows.length} loaded | {selected.size} selected
          {prefs.mode === "detailed" && !ranking ? " | non-date sorts within loaded windows" : ""}
          {filter.q.trim() &&
            first.data?.search_backend &&
            ` | ${messageSearchLabel(first.data.search_backend, ranking)}`}
          {wantsRelevance(filter) &&
            baseline.data &&
            baseline.data.search_backend !== "bm25" &&
            " | Relevance unavailable; chronological results"}
          {ranking && ranked.isFetching && !ranked.data && " | Loading ranked results..."}
        </span>
      </footer>
    </section>
  );
}
