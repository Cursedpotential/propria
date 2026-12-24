import {
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type CSSProperties,
  type PointerEvent,
  type ReactNode,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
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
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { messageWorkspaceData } from "@/lib/message-workspace-data";
import {
  EMPTY_FILTER,
  WINDOW_SIZE,
  contactNumbers,
  easternDateBoundary,
  pageOffset,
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
import "./message-workspace.css";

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
};
const DEFAULT_PREFS: Preferences = {
  order: DEFAULT_ORDER,
  visibility: DEFAULT_VISIBILITY,
  sizing: {},
  pinning: { left: ["select"] },
  compact: false,
};
function readPrefs(): Preferences {
  try {
    const raw = localStorage.getItem(PREF_KEY);
    if (!raw) return DEFAULT_PREFS;
    const value = JSON.parse(raw) as Partial<Preferences>;
    return {
      ...DEFAULT_PREFS,
      ...value,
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
const scrollPositions = new Map<string, number>();
function shortDate(date?: string | null) {
  if (!date) return "Timestamp unavailable";
  const value = new Date(date);
  return Number.isFinite(value.getTime()) ? value.toLocaleDateString() : date;
}
function shortTime(date?: string | null) {
  const value = date && new Date(date);
  return value && Number.isFinite(value.getTime())
    ? value.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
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
function SourceLinks({ row, raw = true, file = true }: { row: Message; raw?: boolean; file?: boolean }) {
  return (
    <>
      {raw &&
        (row.source?.raw_href ? (
          <a className="mw-truncate underline" href={row.source.raw_href} target="_blank" rel="noreferrer">
            Raw record Â· {row.source.record || row.id}
          </a>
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
  if (!part.href || !part.streamable) return <p>{part.original_name || part.media_id} Â· unavailable</p>;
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

function FilterToolbar({ initial, onApply }: { initial: Filter; onApply: (value: Filter) => void }) {
  const form = useForm({ defaultValues: initial, onSubmit: ({ value }) => onApply(value) });
  return (
    <form
      className="mw-bar mw-filters"
      onSubmit={(event) => {
        event.preventDefault();
        void form.handleSubmit();
      }}
    >
      <form.Field name="q">
        {(field) => (
          <input
            aria-label="Search messages"
            placeholder="Search messages"
            className="mw-control mw-grow"
            value={field.state.value}
            onChange={(event) => field.handleChange(event.target.value)}
          />
        )}
      </form.Field>
      <form.Field name="from">
        {(field) => (
          <input
            aria-label="From date (Eastern)"
            type="date"
            className="mw-control"
            value={field.state.value}
            onChange={(event) => field.handleChange(event.target.value)}
          />
        )}
      </form.Field>
      <form.Field name="to">
        {(field) => (
          <input
            aria-label="Through date (Eastern)"
            type="date"
            className="mw-control"
            value={field.state.value}
            onChange={(event) => field.handleChange(event.target.value)}
          />
        )}
      </form.Field>
      <form.Field name="contact">
        {(field) => (
          <input
            aria-label="Contact filter"
            placeholder="Contact"
            className="mw-control mw-wide"
            value={field.state.value}
            onChange={(event) => field.handleChange(event.target.value)}
          />
        )}
      </form.Field>
      <form.Field name="platform">
        {(field) => (
          <input
            aria-label="Platform filter"
            placeholder="Platform"
            className="mw-control mw-wide"
            value={field.state.value}
            onChange={(event) => field.handleChange(event.target.value)}
          />
        )}
      </form.Field>
      <form.Field name="device">
        {(field) => (
          <input
            aria-label="Device filter"
            placeholder="Device"
            className="mw-control mw-wide"
            value={field.state.value}
            onChange={(event) => field.handleChange(event.target.value)}
          />
        )}
      </form.Field>
      <details className="mw-pop">
        <summary className="mw-control">Advanced filters</summary>
        <div className="mw-pop-panel">
          <form.Field name="mode">
            {(field) => (
              <label>
                Search mode{" "}
                <select
                  value={field.state.value}
                  onChange={(event) => field.handleChange(event.target.value === "fuzzy" ? "fuzzy" : "standard")}
                  className="mw-control"
                >
                  <option value="standard">Standard</option>
                  <option value="fuzzy">Fuzzy</option>
                </select>
              </label>
            )}
          </form.Field>
          <form.Field name="direction">
            {(field) => (
              <label>
                Direction{" "}
                <select
                  className="mw-control"
                  value={field.state.value}
                  onChange={(event) => field.handleChange(event.target.value)}
                >
                  <option value="">All</option>
                  <option value="received">Incoming</option>
                  <option value="sent">Outgoing</option>
                </select>
              </label>
            )}
          </form.Field>
          <p>Filters apply to the entire selected source. Dates are Eastern calendar days.</p>
        </div>
      </details>
      <Control type="submit">Apply</Control>
      <Control
        onClick={() => {
          form.reset(EMPTY_FILTER);
          onApply(EMPTY_FILTER);
        }}
      >
        Reset
      </Control>
    </form>
  );
}
function SourceTabs({
  tables,
  current,
  choose,
}: {
  tables: MessageTable[];
  current?: string;
  choose: (id: string) => void;
}) {
  return (
    <nav className="mw-bar mw-tabs" aria-label="Message sources">
      {tables.map((table) => (
        <button
          className="mw-tab"
          type="button"
          key={table.id}
          aria-pressed={table.id === current}
          onClick={() => choose(table.id)}
        >
          {table.label} <span className="mw-subtitle">{table.total.toLocaleString()}</span>
        </button>
      ))}
    </nav>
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
  inspect,
  scope,
  busy,
}: {
  rows: Message[];
  tableId: string;
  selected: Selection;
  prefs: Preferences;
  setPrefs: React.Dispatch<React.SetStateAction<Preferences>>;
  sorting: SortingState;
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
              row.original.annotation?.display_name ||
              row.original.annotation?.contact_name ||
              row.original.contact_name ||
              row.original.sender
            }
            detail={prefs.visibility.phone === false ? contactNumbers(row.original) : undefined}
          />
        ),
      }),
      helper.display({
        id: "phone",
        header: "Phone",
        size: 145,
        cell: ({ row }) => <span className="mw-truncate">{contactNumbers(row.original)}</span>,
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
              : "â€”"}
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
              prefs.visibility.device === false ? row.original.device_name || row.original.device_line : undefined
            }
          />
        ),
      }),
      helper.display({
        id: "device",
        header: "Device",
        size: 140,
        cell: ({ row }) => (
          <span className="mw-truncate">{row.original.device_name || row.original.device_line || "Unknown"}</span>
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
      sorting,
    },
    onSortingChange: setSorting,
    columnResizeMode: "onChange",
    onColumnSizingChange: (update) =>
      setPrefs((old) => ({ ...old, sizing: typeof update === "function" ? update(old.sizing) : update })),
  });
  const ordered = table.getRowModel().rows;
  const scroll = useRef<HTMLDivElement>(null);
  const virtual = useVirtualizer({
    count: ordered.length,
    getScrollElement: () => scroll.current,
    estimateSize: () => (prefs.compact ? 28 : 39),
    overscan: 9,
    getItemKey: (index) => ordered[index].id,
  });
  useEffect(() => {
    if (scroll.current) scroll.current.scrollTop = scrollPositions.get(scope) ?? 0;
  }, [scope]);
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
      onScroll={() => {
        if (scroll.current) scrollPositions.set(scope, scroll.current.scrollTop);
      }}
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
                  aria-label="Select all visible page rows"
                  checked={rows.length > 0 && rows.every((row) => selected.has(rowKey(tableId, row.id)))}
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
                        : "Sort loaded page"
                      : undefined
                  }
                  disabled={!header.column.getCanSort()}
                  onClick={header.column.getToggleSortingHandler()}
                >
                  {flexRender(header.column.columnDef.header, header.getContext())}
                  {header.column.getIsSorted() === "asc"
                    ? " â†‘"
                    : header.column.getIsSorted() === "desc"
                      ? " â†“"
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
            const row = ordered[item.index];
            if (!row) return null;
            return (
              <div
                key={row.id}
                data-index={item.index}
                ref={virtual.measureElement}
                role="row"
                aria-selected={selected.has(row.id)}
                className="mw-row"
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
  onSaved,
}: {
  message: Message;
  initial: AnnotationValues;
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
                  <option value={field.state.value}>{field.state.value}</option>
                )}
                {contacts.data?.items.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name || item.canonical_name || item.id}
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
            {submitting ? "Savingâ€¦" : "Save annotation"}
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
          <strong>
            {message.annotation?.display_name ||
              message.annotation?.contact_name ||
              message.contact_name ||
              message.sender ||
              "Unknown"}
          </strong>
          <p>{contactNumbers(message)}</p>
          <p>
            {message.date || "Timestamp unavailable"} Â· {message.direction || "Direction unknown"}
          </p>
          <p>
            {message.platform || "Platform unknown"} Â· {message.device_name || message.device_line || "Device unknown"}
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
          <p className="break-all">Record: {message.source?.record || message.id}</p>
          <p className="break-all">Location: {message.source?.location || "Unavailable"}</p>
          <p>
            Version: {message.source?.version || "Unavailable"} Â· Member: {message.source?.member || "Unavailable"} Â·
            Position: {message.source?.position ?? "Unavailable"}
          </p>
        </div>
        {query.isPending && <p>Reading annotationâ€¦</p>}
        {query.isError && (
          <p role="alert">
            {query.error.message} <Control onClick={() => void query.refetch()}>Retry</Control>
          </p>
        )}
        {query.data && (
          <AnnotationEditor
            key={`${message.id}:${query.data.revision}`}
            message={message}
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
function NavigationPanel({
  items,
  selected,
  choose,
  close,
}: {
  items: Conversation[];
  selected: string;
  choose: (address: string) => void;
  close: () => void;
}) {
  const [search, setSearch] = useState("");
  const filtered = items.filter(
    (item) => !search || `${item.contact_name || ""} ${item.address}`.toLowerCase().includes(search.toLowerCase())
  );
  return (
    <>
      <div className="mw-panel-head">
        <strong>Conversations</strong>
        <Control onClick={close}>Hide</Control>
      </div>
      <div className="mw-panel-content">
        <input
          aria-label="Find conversation"
          placeholder="Find conversation"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="mw-control"
        />
        <div className="mw-nav-list">
          <button type="button" aria-pressed={!selected} onClick={() => choose("")}>
            All conversations
          </button>
          {filtered.map((item) => (
            <button
              type="button"
              key={item.address}
              aria-pressed={selected === item.address}
              onClick={() => choose(item.address)}
              title={item.address}
            >
              {item.contact_name || item.address} <small>({item.message_count})</small>
            </button>
          ))}
        </div>
        {!filtered.length && <p>No conversations found.</p>}
      </div>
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
function ImportReceipts() {
  const [items, setItems] = useState<ImportReceipt[]>([]);
  const [state, setState] = useState("Connecting");
  useEffect(() => {
    let socket: WebSocket | undefined;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const connect = () => {
      if (document.hidden || socket) return;
      const url = new URL("/v1/activity/messages/live", window.location.href);
      url.protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(url);
      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (Array.isArray(data.items)) {
            setItems(data.items);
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
  }, []);
  const running = items.filter((item) => item.status === "running").length;
  const failed = items.filter((item) => !["running", "completed"].includes(item.status)).length;
  return (
    <details className="mw-pop">
      <summary className="mw-control">
        Imports Â· {state === "Live" ? (running ? `${running} running` : items[0]?.status || "Idle") : state}
      </summary>
      <div className="mw-pop-panel">
        {failed > 0 && <strong>{failed} failed</strong>}
        {items.map((item) => (
          <div key={item.run_id}>
            <strong>{item.result?.package || item.task?.format || "Message import"}</strong>
            <p>
              {item.status}{" "}
              {item.result?.native
                ? `Â· ${item.result.native.added} RAW Â· ${item.result.native.already_present} duplicates Â· ${item.result.native.normalized} normalized`
                : item.failure || item.pending_activities?.[0]?.activity_type || ""}
            </p>
          </div>
        ))}
        {!items.length && <p>No recent receipts.</p>}
      </div>
    </details>
  );
}

// One reactive in-memory collection for the bounded current query window.
// Query remains the sole network cache; DB indexes drive the rendered table.
function ReactiveGrid({ rows, ...props }: React.ComponentProps<typeof MessageGrid>) {
  const [collection] = useState(() =>
    createCollection(localOnlyCollectionOptions<Message, string>({ getKey: (row) => row.id, initialData: rows }))
  );
  useEffect(() => {
    const next = new Set(rows.map((row) => row.id));
    const remove = [...collection.state.keys()].filter((id) => !next.has(id));
    if (remove.length) collection.delete(remove);
    for (const row of rows) {
      if (collection.has(row.id)) {
        collection.update(row.id, (draft) => {
          Object.assign(draft, row);
        });
      } else collection.insert(row);
    }
  }, [collection, rows]);
  const { data } = useLiveQuery((query) => query.from({ message: collection }));
  return <MessageGrid {...props} rows={data ?? rows} />;
}
const EMPTY_ROWS: Message[] = [];
export function MessageWorkspace() {
  const queryClient = useQueryClient();
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const [prefs, setPrefs] = useState(readPrefs);
  const [sorting, setSorting] = useState<SortingState>([]);
  const [leftOpen, setLeftOpen] = useState(false);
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
  const pageSize = [75, 150, 200, 250].includes(Number(params.get("mw_size")))
    ? Number(params.get("mw_size"))
    : WINDOW_SIZE;
  const requestedPage = Math.min(
    Math.floor(Number.MAX_SAFE_INTEGER / pageSize),
    Math.max(0, Number.parseInt(params.get("mw_page") || "0", 10) || 0)
  );
  const filter: Filter = {
    ...EMPTY_FILTER,
    q: params.get("mw_q") || "",
    from: params.get("mw_from") || "",
    to: params.get("mw_to") || "",
    mode: params.get("mw_mode") === "fuzzy" ? "fuzzy" : "standard",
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
  });
  const choices = tables.data?.items ?? [];
  const current =
    choices.find((item) => item.id === requestedTable) ??
    (!requestedTable ? (choices.find((item) => item.kind === "normalized") ?? choices[0]) : undefined);
  const conversations = useQuery({
    queryKey: ["message-workspace-conversations", current?.id],
    queryFn: ({ signal }) => messageWorkspaceData.listConversations(current!.id, signal),
    enabled: !!current,
    retry: false,
  });
  const threads = conversations.data?.items ?? [];
  const offset = pageOffset(requestedPage, undefined, pageSize);
  const serverSort = sorting.find((value) => value.id === "date")?.desc === false ? "asc" : "desc";
  const scope = JSON.stringify([current?.id, requestedThread, filterKey, offset, pageSize, serverSort]);
  const page = useQuery({
    queryKey: ["message-workspace-page", scope],
    queryFn: ({ signal }) =>
      messageWorkspaceData.readWindow(
        {
          table: current!.id,
          address: requestedThread || undefined,
          q: filter.q,
          from: easternDateBoundary(filter.from),
          to: easternDateBoundary(filter.to, true),
          mode: filter.mode,
          contact: filter.contact,
          platform: filter.platform,
          device: filter.device,
          direction: filter.direction,
          sort: serverSort,
          offset,
          limit: pageSize,
        },
        signal
      ),
    enabled: !!current,
    retry: false,
  });
  const sourceRows = page.data?.items ?? EMPTY_ROWS;
  const rows = sourceRows;
  const total = page.data?.total;
  const exportForm = useForm({ defaultValues: { title: "Selected messages", notes: "" }, onSubmit: () => undefined });
  useEffect(() => {
    try {
      localStorage.setItem(PREF_KEY, JSON.stringify(prefs));
    } catch {}
  }, [prefs]);
  function chooseTable(id: string) {
    setInspector(null);
    setParams({ mw_table: id, mw_thread: "", mw_page: "0" });
  }
  function chooseThread(id: string) {
    setInspector(null);
    setParams({ mw_thread: id, mw_page: "0" });
  }
  function applyFilter(value: Filter) {
    setParams({
      mw_q: value.q.trim(),
      mw_from: value.from,
      mw_to: value.to,
      mw_mode: value.mode,
      mw_contact: value.contact,
      mw_platform: value.platform,
      mw_device: value.device,
      mw_direction: value.direction,
      mw_page: "0",
    });
  }
  function goto(pageNumber: number) {
    setParams({ mw_page: String(pageOffset(pageNumber, total, pageSize) / pageSize) });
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
  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["message-workspace-page"] });
  }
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
            {current?.total.toLocaleString() ?? "â€”"} records Â· {current?.label ?? "Select source"}
          </span>
        </div>
        <div className="mw-controls">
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
                        setPrefs((old) => ({ ...old, visibility: { ...old.visibility, [id]: event.target.checked } }))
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
              <Control onClick={() => setPrefs(DEFAULT_PREFS)}>Reset columns</Control>
            </div>
          </details>
          <details className="mw-pop">
            <summary className="mw-control">View</summary>
            <div className="mw-pop-panel">
              <Control onClick={() => setPrefs((old) => ({ ...old, compact: !old.compact }))}>
                {prefs.compact ? "Show 39px rows" : "Single-line 28px"}
              </Control>
              <Control onClick={() => setLeftOpen(!leftOpen)}>{leftOpen ? "Collapse" : "Expand"} navigation</Control>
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
                Date sorting applies to the source; other sorts apply to the loaded page. Drag headers to reorder; drag
                dividers to resize.
              </p>
            </div>
          </details>
          <ImportReceipts />
        </div>
      </header>
      <SourceTabs tables={choices} current={current?.id} choose={chooseTable} />
      <FilterToolbar key={filterKey} initial={filter} onApply={applyFilter} />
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
        {!leftOpen && <Control onClick={() => setLeftOpen(true)}>Conversations</Control>}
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
                · {receipt.kind}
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
            <aside className="mw-panel" style={{ width: leftWidth }}>
              <NavigationPanel
                items={threads}
                selected={requestedThread}
                choose={chooseThread}
                close={() => setLeftOpen(false)}
              />
            </aside>
            <ResizeHandle resize={(delta) => setLeftWidth((value) => Math.min(430, Math.max(140, value + delta)))} />
          </>
        )}
        <div className="mw-main">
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
              {page.error.message} <Control onClick={() => void page.refetch()}>Retry</Control>
            </div>
          )}
          {tables.isLoading || page.isLoading ? (
            <div role="status" className="mw-status">
              Reading messagesâ€¦
            </div>
          ) : !current ? (
            <div className="mw-status">Source unavailable or not selected.</div>
          ) : !rows.length && !page.isError ? (
            <div className="mw-status">No matching messages in this page.</div>
          ) : null}
          <ReactiveGrid
            key={scope}
            rows={rows}
            tableId={current?.id || ""}
            selected={selected}
            prefs={prefs}
            setPrefs={setPrefs}
            sorting={sorting}
            setSorting={(value) => {
              setSorting(value);
              setParams({ mw_page: "0" });
            }}
            inspect={inspect}
            scope={scope}
            busy={page.isFetching}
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
        <div className="mw-controls">
          <Control disabled={requestedPage === 0 || page.isFetching} onClick={() => goto(0)}>
            First
          </Control>
          <Control disabled={requestedPage === 0 || page.isFetching} onClick={() => goto(requestedPage - 1)}>
            Previous
          </Control>
          <span>
            {sourceRows.length ? offset + 1 : 0}â€“{offset + sourceRows.length}
            {total !== undefined ? ` of ${total.toLocaleString()}` : ""}
          </span>
          <Control
            disabled={page.data?.next_offset === null || page.data?.next_offset === undefined || page.isFetching}
            onClick={() => goto(requestedPage + 1)}
          >
            Next
          </Control>
          <Control
            disabled={total === undefined || offset + sourceRows.length >= total || page.isFetching}
            onClick={() => goto(Math.ceil((total ?? 0) / pageSize) - 1)}
          >
            Last
          </Control>
        </div>
        <label>
          Rows{" "}
          <select
            className="mw-control"
            aria-label="Messages per page"
            value={pageSize}
            onChange={(event) => setParams({ mw_size: event.target.value, mw_page: "0" })}
          >
            {[75, 150, 200, 250].map((size) => (
              <option key={size} value={size}>
                {size}
              </option>
            ))}
          </select>
        </label>
        <span>
          {rows.length} shown Â· {selected.size} selected Â· non-date sorts apply to current page
        </span>
      </footer>
    </section>
  );
}
