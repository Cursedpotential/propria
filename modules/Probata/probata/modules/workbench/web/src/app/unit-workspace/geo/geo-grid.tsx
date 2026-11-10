/** Geo tables on Glide Data Grid (the Workbench's table donor): any row set with typed columns, sortable by header
 * click, link columns that open their URL in a new tab on click, and row selection that tells the caller which row.
 * Inputs: rows, column specs, selected row id, selection callback. Output: a token-themed grid plus a CSV download of
 * exactly the rows and columns shown. Columns can be hidden (Columns menu), dragged into another order and resized; the
 * layout is remembered per table in this browser (localStorage). Effects: selection, opening a link, a file download,
 * the saved layout; no fetch.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Pattern: components/packages/package-items-grid.tsx; theme from the workspace tokens.
 */
import { CompactSelection, DataEditor, GridCellKind, type GridCell, type GridColumn, type GridSelection, type Item } from "@glideapps/glide-data-grid";
import { useCallback, useEffect, useMemo, useState } from "react";
import "@glideapps/glide-data-grid/dist/index.css";

import { useWorkspaceGridTheme } from "@/components/shared/workspace-grid-theme";

export interface GeoColumn<T> { id: string; title: string; width?: number; grow?: number; value: (row: T) => string | number | null | undefined; link?: (row: T) => string | null | undefined }

type Sort = { column: number; descending: boolean } | null;
/** What the owner changed about a table: column order, hidden columns, widths. */
interface Layout { order: string[]; hidden: string[]; widths: Record<string, number> }
const EMPTY: Layout = { order: [], hidden: [], widths: {} };

function readLayout(key: string): Layout {
  try { const raw = window.localStorage.getItem(key); return raw ? { ...EMPTY, ...(JSON.parse(raw) as Partial<Layout>) } : EMPTY; } catch { return EMPTY; }
}

function text(value: string | number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}

function csvCell(value: string): string {
  return /[",\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

/** Render the rows; clicking a link cell opens it, clicking any other cell selects the row. */
export function GeoGrid<T extends { id: string }>({ rows, columns: allColumns, selectedId, onSelect, label, fileName, height = 420 }: {
  rows: T[]; columns: GeoColumn<T>[]; selectedId?: string | null; onSelect?: (row: T) => void; label: string; fileName: string; height?: number;
}) {
  const [host, setHost] = useState<HTMLDivElement | null>(null);
  const theme = useWorkspaceGridTheme(host);
  const [sort, setSort] = useState<Sort>(null);
  const layoutKey = `geo-grid:${fileName.replace(/[-.].*$/, "")}`;
  const [layout, setLayout] = useState<Layout>(() => readLayout(layoutKey));
  useEffect(() => { try { window.localStorage.setItem(layoutKey, JSON.stringify(layout)); } catch { /* storage unavailable: the layout lasts for this page only */ } }, [layout, layoutKey]);
  const ordered = useMemo(() => {
    const rank = new Map(layout.order.map((id, i) => [id, i]));
    return [...allColumns].sort((a, b) => (rank.get(a.id) ?? 1000 + allColumns.indexOf(a)) - (rank.get(b.id) ?? 1000 + allColumns.indexOf(b)));
  }, [allColumns, layout.order]);
  const columns = useMemo(() => ordered.filter(c => !layout.hidden.includes(c.id)), [ordered, layout.hidden]);
  const change = (next: Partial<Layout>) => { setSort(null); setLayout(current => ({ ...current, ...next })); };
  const toggleColumn = (id: string) => change({ hidden: layout.hidden.includes(id) ? layout.hidden.filter(h => h !== id) : [...layout.hidden, id] });
  const moveColumn = (from: number, to: number) => {
    const ids = columns.map(c => c.id); const [moved] = ids.splice(from, 1); ids.splice(to, 0, moved);
    change({ order: [...ids, ...ordered.filter(c => layout.hidden.includes(c.id)).map(c => c.id)] });
  };
  const sorted = useMemo(() => {
    if (!sort) return rows;
    const column = columns[sort.column];
    const copy = [...rows];
    copy.sort((a, b) => {
      const x = column.value(a), y = column.value(b);
      const order = typeof x === "number" && typeof y === "number" ? x - y : text(x).localeCompare(text(y), undefined, { numeric: true });
      return sort.descending ? -order : order;
    });
    return copy;
  }, [rows, columns, sort]);
  const gridColumns = useMemo<GridColumn[]>(() => columns.map((column, i) => ({
    id: column.id, width: layout.widths[column.id] ?? column.width ?? 140, grow: layout.widths[column.id] ? undefined : column.grow,
    title: column.title + (sort?.column === i ? (sort.descending ? " ▼" : " ▲") : ""),
  })), [columns, sort, layout.widths]);
  const index = sorted.findIndex(row => row.id === selectedId);
  const selection = useMemo<GridSelection>(() => ({
    columns: CompactSelection.empty(), rows: CompactSelection.empty(),
    current: index >= 0 ? { cell: [0, index] as Item, range: { x: 0, y: index, width: columns.length, height: 1 }, rangeStack: [] } : undefined,
  }), [index, columns.length]);
  const getCellContent = useCallback(([col, row]: Item): GridCell => {
    const item = sorted[row];
    const column = columns[col];
    if (!item || !column) return { kind: GridCellKind.Text, data: "", displayData: "", allowOverlay: false, readonly: true };
    const href = column.link?.(item);
    if (column.link) return href
      ? { kind: GridCellKind.Uri, data: href, displayData: text(column.value(item)) || "Open", allowOverlay: false, readonly: true, hoverEffect: true }
      : { kind: GridCellKind.Text, data: "", displayData: "", allowOverlay: false, readonly: true };
    const value = text(column.value(item));
    return { kind: GridCellKind.Text, data: value, displayData: value, allowOverlay: false, readonly: true };
  }, [sorted, columns]);
  const download = () => {
    const lines = [columns.map(c => csvCell(c.title)).join(","), ...sorted.map(row => columns.map(c => csvCell(text(c.link?.(row) ?? c.value(row)))).join(","))];
    const url = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
    const a = document.createElement("a"); a.href = url; a.download = fileName; a.click(); URL.revokeObjectURL(url);
  };
  return <div className="pw-geo-grid">
    <div className="pw-geo-grid-bar"><span>{sorted.length.toLocaleString()} rows · {label}</span><span className="pw-geo-grid-tools">
      <details className="pw-geo-columns"><summary className="pw-button">Columns{layout.hidden.length ? ` (${layout.hidden.length} hidden)` : ""}</summary>
        <div role="group" aria-label="Columns shown"><p>Tick to show. Drag a column header in the table to move it.</p>
          {ordered.map(c => <label key={c.id} className="pw-geo-check"><input type="checkbox" checked={!layout.hidden.includes(c.id)} onChange={() => toggleColumn(c.id)} />{c.title}</label>)}
          <button type="button" className="pw-button" onClick={() => { setSort(null); setLayout(EMPTY); }}>Reset columns</button></div></details>
      <button type="button" className="pw-button" onClick={download}>Download CSV</button></span></div>
    <div ref={setHost} style={{ height }} role="region" aria-label={label}>
      {theme && <DataEditor width="100%" height="100%" columns={gridColumns} rows={sorted.length} rowHeight={32} headerHeight={34} theme={theme}
        getCellContent={getCellContent} gridSelection={selection} rowMarkers="number" smoothScrollY smoothScrollX keybindings={{ search: true }}
        onColumnMoved={moveColumn} onColumnResize={(column, width) => column.id && setLayout(current => ({ ...current, widths: { ...current.widths, [column.id as string]: Math.round(width) } }))}
        onHeaderClicked={col => setSort(current => current?.column === col ? (current.descending ? null : { column: col, descending: true }) : { column: col, descending: false })}
        onCellClicked={([col, row]) => {
          const item = sorted[row]; const column = columns[col];
          if (!item) return;
          const href = column?.link?.(item);
          if (href) window.open(href, "_blank", "noopener,noreferrer");
          onSelect?.(item);
        }} />}
    </div>
  </div>;
}
