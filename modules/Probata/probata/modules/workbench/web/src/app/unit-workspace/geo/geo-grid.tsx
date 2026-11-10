/** Geo tables on Glide Data Grid (the Workbench's table donor): any row set with typed columns, sortable by header
 * click, link columns that open their URL in a new tab on click, and row selection that tells the caller which row.
 * Inputs: rows, column specs, selected row id, selection callback. Output: a token-themed grid plus a CSV download of
 * exactly the rows shown. Effects: selection, opening a link, a file download; no fetch.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Pattern: components/packages/package-items-grid.tsx; theme from the workspace tokens.
 */
import { CompactSelection, DataEditor, GridCellKind, type GridCell, type GridColumn, type GridSelection, type Item, type Theme } from "@glideapps/glide-data-grid";
import { useCallback, useMemo, useState } from "react";
import "@glideapps/glide-data-grid/dist/index.css";

export interface GeoColumn<T> { id: string; title: string; width?: number; grow?: number; value: (row: T) => string | number | null | undefined; link?: (row: T) => string | null | undefined }

type Sort = { column: number; descending: boolean } | null;

function text(value: string | number | null | undefined): string {
  return value === null || value === undefined ? "" : String(value);
}

function csvCell(value: string): string {
  return /[",\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

/** Glide paints to a canvas, so its colours are read from the workspace tokens on the host element (no ThemeProvider:
 * the Workspace page has none, and the older grid theme reads the retired tokens). */
function useWorkspaceGridTheme(host: HTMLElement | null): Partial<Theme> | undefined {
  return useMemo(() => {
    if (!host) return undefined;
    const css = getComputedStyle(host);
    const v = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
    return {
      accentColor: v("--pw-color-accent", "#5aa8f7"), accentLight: v("--pw-color-surface-selected", "#1e2a38"),
      textDark: v("--pw-color-text-primary", "#f2f3f5"), textMedium: v("--pw-color-text-secondary", "#c3c8ce"), textLight: v("--pw-color-text-muted", "#9aa1a9"),
      textHeader: v("--pw-color-text-secondary", "#c3c8ce"), textHeaderSelected: v("--pw-color-on-accent", "#0b0d10"),
      bgCell: v("--pw-color-surface", "#15181c"), bgCellMedium: v("--pw-color-surface-raised", "#1b1f24"),
      bgHeader: v("--pw-color-surface-raised", "#1b1f24"), bgHeaderHasFocus: v("--pw-color-surface-hover", "#222830"),
      bgHeaderHovered: v("--pw-color-surface-hover", "#222830"), bgBubble: v("--pw-color-surface-tile", "#20252b"),
      bgSearchResult: v("--pw-color-surface-selected", "#1e2a38"), borderColor: v("--pw-color-border-subtle", "rgba(255,255,255,0.08)"),
      horizontalBorderColor: v("--pw-color-border-subtle", "rgba(255,255,255,0.08)"), linkColor: v("--pw-color-accent", "#5aa8f7"),
      fontFamily: v("--pw-font-ui", "system-ui, sans-serif"), baseFontStyle: "13px", headerFontStyle: "600 12px",
    };
  }, [host]);
}

/** Render the rows; clicking a link cell opens it, clicking any other cell selects the row. */
export function GeoGrid<T extends { id: string }>({ rows, columns, selectedId, onSelect, label, fileName, height = 420 }: {
  rows: T[]; columns: GeoColumn<T>[]; selectedId?: string | null; onSelect?: (row: T) => void; label: string; fileName: string; height?: number;
}) {
  const [host, setHost] = useState<HTMLDivElement | null>(null);
  const theme = useWorkspaceGridTheme(host);
  const [sort, setSort] = useState<Sort>(null);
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
    id: column.id, width: column.width ?? 140, grow: column.grow,
    title: column.title + (sort?.column === i ? (sort.descending ? " ▼" : " ▲") : ""),
  })), [columns, sort]);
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
    <div className="pw-geo-grid-bar"><span>{sorted.length.toLocaleString()} rows · {label}</span><button type="button" className="pw-button" onClick={download}>Download CSV</button></div>
    <div ref={setHost} style={{ height }} role="region" aria-label={label}>
      {theme && <DataEditor width="100%" height="100%" columns={gridColumns} rows={sorted.length} rowHeight={32} headerHeight={34} theme={theme}
        getCellContent={getCellContent} gridSelection={selection} rowMarkers="number" smoothScrollY keybindings={{ search: true }}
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
