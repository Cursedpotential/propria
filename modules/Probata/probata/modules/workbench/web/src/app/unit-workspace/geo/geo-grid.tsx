/** Geo tables on Glide Data Grid (the Workbench's table donor): any row set with typed columns, sortable by header
 * click, link columns that open their URL in a new tab on click, and row selection that tells the caller which row.
 * Inputs: rows, column specs, selected row id, selection callback. Output: a token-themed grid plus a CSV download of
 * exactly the rows and columns shown. Columns can be hidden (Columns menu), dragged into another order and resized; the
 * layout is remembered per table in this browser (localStorage). Effects: selection, opening a link, a file download,
 * the saved layout; no fetch.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Pattern: components/packages/package-items-grid.tsx; theme from the workspace tokens.
 * The CSV download is also a helper (downloadCsv), and a grid can hand its download to the view's Export menu (onExport)
 * instead of showing its own button: Claude Code · Opus 5.5 · 2026-11-12.
 */
import { Grip, usePaneSize } from "./geo-pane";
import {
  CompactSelection,
  DataEditor,
  GridCellKind,
  type GridCell,
  type GridColumn,
  type GridSelection,
  type Item,
} from "@glideapps/glide-data-grid";
import { useCallback, useEffect, useMemo, useState } from "react";
import "@glideapps/glide-data-grid/dist/index.css";

import { useWorkspaceGridTheme } from "@/components/shared/workspace-grid-theme";

export interface GeoColumn<T> {
  id: string;
  title: string;
  width?: number;
  grow?: number;
  displayValue?: (row: T, raw: string) => string;
  value: (row: T) => string | number | null | undefined;
  sortValue?: (row: T) => string | number | null | undefined;
  link?: (row: T) => string | null | undefined;
}

type Sort = { id: string; descending: boolean } | null;
/** What the owner changed about a table: column order, hidden columns, widths. */
interface Layout {
  compact?: boolean;
  order: string[];
  hidden: string[];
  widths: Record<string, number>;
  sort?: { id: string; descending: boolean };
}
const EMPTY: Layout = { order: [], hidden: [], widths: {} };

function readLayout(key: string): Layout {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? { ...EMPTY, ...(JSON.parse(raw) as Partial<Layout>) } : EMPTY;
  } catch {
    return EMPTY;
  }
}

function text(value: string | number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}

function csvCell(value: string): string {
  return /[",\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

/** Download a CSV file of a header row and data rows. Inputs: the file name, the column titles, the rows as text.
 * Output: none. Effects: one browser download. */
export function downloadCsv(fileName: string, header: string[], rows: string[][]): void {
  const lines = [header.map(csvCell).join(","), ...rows.map((row) => row.map(csvCell).join(","))];
  const url = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  a.click();
  URL.revokeObjectURL(url);
}

/** Render the rows; clicking a link cell opens it, clicking any other cell selects it. Cells and ranges can be selected and copied (Ctrl+C). */
export function GeoGrid<T extends { id: string }>({
  rows,
  columns: allColumns,
  selectedId,
  onSelect,
  label,
  fileName,
  height = 420,
  onExport,
  onOpen,
  openLabel = "Open selected",
  actionColumns = [],
  selectedRows,
  onRowsSelected,
}: {
  rows: T[];
  columns: GeoColumn<T>[];
  selectedId?: string | null;
  onSelect?: (row: T) => void;
  label: string;
  fileName: string;
  height?: number;
  /** Given: the grid hands its CSV download (exactly the rows and columns shown) to the caller's Export menu and shows no button of its own. */
  onExport?: (download: () => void) => void;
  onOpen?: (row: T) => void;
  openLabel?: string;
  actionColumns?: string[];
  /** Optional explicit bulk-selection mode. IDs survive sorting; callers own the scope and selected set. */
  selectedRows?: string[];
  onRowsSelected?: (rows: T[]) => void;
}) {
  const [host, setHost] = useState<HTMLDivElement | null>(null);
  const theme = useWorkspaceGridTheme(host);
  const layoutKey = `geo-grid:${fileName.replace(/[-.].*$/, "")}`;
  const pane = usePaneSize(layoutKey, height, 200, 1600);
  const defaults: Layout = {
    ...EMPTY,
    compact: true,
    hidden: allColumns.filter((c) => c.id === "code" && c.title === "ID").map((c) => c.id),
  };
  const [layout, setLayout] = useState<Layout>(() => {
    const current = readLayout(layoutKey);
    if (current.compact) return current;
    return { ...current, compact: true, hidden: Array.from(new Set([...current.hidden, ...defaults.hidden])) };
  });
  const [initialSort] = useState(() => readLayout(layoutKey).sort);
  const [sort, setSort] = useState<Sort>(() => initialSort ?? null);
  useEffect(() => {
    try {
      window.localStorage.setItem(layoutKey, JSON.stringify(layout));
    } catch {
      /* storage unavailable: the layout lasts for this page only */
    }
  }, [layout, layoutKey]);
  const ordered = useMemo(() => {
    const rank = new Map(layout.order.map((id, i) => [id, i]));
    return [...allColumns].sort(
      (a, b) => (rank.get(a.id) ?? 1000 + allColumns.indexOf(a)) - (rank.get(b.id) ?? 1000 + allColumns.indexOf(b))
    );
  }, [allColumns, layout.order]);
  const columns = useMemo(() => ordered.filter((c) => !layout.hidden.includes(c.id)), [ordered, layout.hidden]);
  const change = (next: Partial<Layout>) => {
    setLayout((current) => ({ ...current, ...next }));
  };
  const toggleColumn = (id: string) =>
    change({ hidden: layout.hidden.includes(id) ? layout.hidden.filter((h) => h !== id) : [...layout.hidden, id] });
  const moveColumn = (from: number, to: number) => {
    const ids = columns.map((c) => c.id);
    const [moved] = ids.splice(from, 1);
    ids.splice(to, 0, moved);
    change({ order: [...ids, ...ordered.filter((c) => layout.hidden.includes(c.id)).map((c) => c.id)] });
  };
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const column = allColumns.find((c) => c.id === sort.id);
    if (!column) return rows;
    const copy = [...rows];
    copy.sort((a, b) => {
      const x = (column.sortValue ?? column.value)(a),
        y = (column.sortValue ?? column.value)(b);
      const order =
        typeof x === "number" && typeof y === "number"
          ? x - y
          : text(x).localeCompare(text(y), undefined, { numeric: true });
      return sort.descending ? -order : order;
    });
    return copy;
  }, [rows, allColumns, sort]);
  const gridColumns = useMemo<GridColumn[]>(
    () =>
      columns.map((column) => ({
        id: column.id,
        width: layout.widths[column.id] ?? column.width ?? 140,
        grow: layout.widths[column.id] ? undefined : column.grow,
        title: column.title + (sort?.id === column.id ? (sort.descending ? " ▼" : " ▲") : ""),
      })),
    [columns, sort, layout.widths]
  );
  const index = sorted.findIndex((row) => row.id === selectedId);
  // What the reader selected here is kept until the page picks another record, which then shows as the current row.
  const [own, setOwn] = useState<{ forId: string | null; value: GridSelection } | null>(null);
  const followed = useMemo<GridSelection>(
    () => ({
      columns: CompactSelection.empty(),
      rows: CompactSelection.empty(),
      current:
        index >= 0
          ? { cell: [0, index] as Item, range: { x: 0, y: index, width: columns.length, height: 1 }, rangeStack: [] }
          : undefined,
    }),
    [index, columns.length]
  );
  const cellSelection =
    own &&
    (own.forId === (selectedId ?? null) || (own.value.current && sorted[own.value.current.cell[1]]?.id === selectedId))
      ? own.value
      : followed;
  const selection = onRowsSelected
    ? {
        ...cellSelection,
        rows: CompactSelection.fromArray(
          sorted.flatMap((row, index) => (selectedRows?.includes(row.id) ? [index] : []))
        ),
      }
    : cellSelection;
  const setSelection = (value: GridSelection) => {
    setOwn({ forId: selectedId ?? null, value });
    if (onRowsSelected && !value.rows.equals(selection.rows))
      onRowsSelected(value.rows.toArray().flatMap((index) => (sorted[index] ? [sorted[index]] : [])));
  };
  const getCellContent = useCallback(
    ([col, row]: Item): GridCell => {
      const item = sorted[row];
      const column = columns[col];
      if (!item || !column)
        return { kind: GridCellKind.Text, data: "", displayData: "", allowOverlay: false, readonly: true };
      const href = column.link?.(item);
      if (column.link)
        return href
          ? {
              kind: GridCellKind.Uri,
              data: href,
              displayData: text(column.value(item)) || "Open",
              allowOverlay: false,
              readonly: true,
              hoverEffect: true,
            }
          : { kind: GridCellKind.Text, data: "", displayData: "", allowOverlay: false, readonly: true };
      const value = text(column.value(item));
      return {
        kind: GridCellKind.Text,
        data: value,
        displayData: column.displayValue?.(item, value) ?? value,
        allowOverlay: false,
        readonly: true,
      };
    },
    [sorted, columns]
  );
  const download = () =>
    downloadCsv(
      fileName,
      columns.map((c) => c.title),
      sorted.map((row) => columns.map((c) => text(c.link?.(row) ?? c.value(row))))
    );
  useEffect(() => {
    onExport?.(download);
  });
  return (
    <div className="pw-geo-grid">
      <div className="pw-geo-grid-bar">
        {onOpen ? (
          <button
            type="button"
            className="pw-geo-btn"
            disabled={!selection.current || !sorted[selection.current.cell[1]]}
            onClick={() => {
              const row = selection.current && sorted[selection.current.cell[1]];
              if (row) onOpen(row);
            }}
          >
            {openLabel}
          </button>
        ) : null}
        <span>
          {sorted.length.toLocaleString()} {label}
        </span>
        <span className="pw-geo-grid-tools">
          <details className="pw-geo-columns">
            <summary className="pw-button">Columns</summary>
            <div role="group" aria-label="Columns shown">
              {ordered.map((c) => (
                <label key={c.id} className="pw-geo-check">
                  <input type="checkbox" checked={!layout.hidden.includes(c.id)} onChange={() => toggleColumn(c.id)} />
                  {c.title}
                </label>
              ))}
              <button
                type="button"
                className="pw-button"
                onClick={() => {
                  setSort(null);
                  setLayout(defaults);
                }}
              >
                Reset columns
              </button>
            </div>
          </details>
          {onExport ? null : (
            <button type="button" className="pw-button" onClick={download}>
              CSV
            </button>
          )}
        </span>
      </div>
      <div ref={setHost} style={{ height: pane.size }} role="region" aria-label={label}>
        {theme && (
          <DataEditor
            width="100%"
            height="100%"
            columns={gridColumns}
            rows={sorted.length}
            rowHeight={32}
            headerHeight={34}
            theme={theme}
            getCellContent={getCellContent}
            gridSelection={selection}
            onGridSelectionChange={setSelection}
            getCellsForSelection
            rangeSelect="multi-rect"
            rowSelect={onRowsSelected ? "multi" : "none"}
            columnSelect="none"
            rowMarkers={onRowsSelected ? "both" : "number"}
            smoothScrollY
            smoothScrollX
            keybindings={{ search: true }}
            onColumnMoved={moveColumn}
            onColumnResize={(column, width) =>
              column.id &&
              setLayout((current) => ({
                ...current,
                widths: { ...current.widths, [column.id as string]: Math.round(width) },
              }))
            }
            onHeaderClicked={(col) => {
              const next =
                sort?.id === columns[col].id
                  ? sort.descending
                    ? null
                    : { id: columns[col].id, descending: true }
                  : { id: columns[col].id, descending: false };
              setSort(next);
              setLayout((current) => ({ ...current, sort: next ?? undefined }));
            }}
            onCellActivated={([, row]) => {
              const item = sorted[row];
              if (item) onOpen?.(item);
            }}
            onCellClicked={([col, row]) => {
              const item = sorted[row];
              const column = columns[col];
              if (!item) return;
              const href = column?.link?.(item);
              if (href) window.open(href, "_blank", "noopener,noreferrer");
              if (href) return;
              if (column && actionColumns.includes(column.id) && onOpen) {
                onOpen(item);
                return;
              }
              onSelect?.(item);
            }}
          />
        )}
      </div>
      <Grip pane={pane} label="Resize table height" />
    </div>
  );
}
