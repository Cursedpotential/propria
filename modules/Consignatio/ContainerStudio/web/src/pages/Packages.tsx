// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
import { useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type RowSelectionState,
  type SortingState,
} from "@tanstack/react-table";
import { Archive, CheckCheck, Download, ChevronDown, FileText, Filter, PackageOpen, Search, X } from "lucide-react";
import { api } from "../api";
import { downloadApi } from "../transport";
import { EmptyState, ErrorState, Loading, ShortId, Tag } from "../components/State";
import type { PackageUnit } from "../types";

const tones: Record<string, "neutral" | "teal" | "yellow" | "blue" | "red"> = {
  keep: "teal",
  priority: "blue",
  review: "yellow",
  exclude: "red",
  pending: "neutral",
};
export function Packages() {
  const queryClient = useQueryClient();
  const { data, isPending, error } = useQuery({ queryKey: ["packages"], queryFn: () => api.packages() });
  const [query, setQuery] = useState(""),
    [status, setStatus] = useState("all"),
    [sorting, setSorting] = useState<SortingState>([]),
    [selected, setSelected] = useState<RowSelectionState>({}),
    [focused, setFocused] = useState<PackageUnit | null>(null),
    [note, setNote] = useState("");
  const mut = useMutation({
    mutationFn: ({ ids, action }: { ids: string[]; action: PackageUnit["selection"] }) => api.triage(ids, action),
    onSuccess: async (r) => {
      setNote(`${r.changed_count} package selections updated.`);
      setSelected({});
      await queryClient.invalidateQueries({ queryKey: ["packages"] });
      await queryClient.invalidateQueries({ queryKey: ["roster"] });
    },
    onError: (e) => setNote(e instanceof Error ? e.message : "Update failed"),
  });
  const rows = useMemo(
    () =>
      (data || []).filter(
        (x) =>
          (status === "all" || x.selection === status) &&
          `${x.group_key} ${x.kind} ${x.representation} ${x.container_id}`.toLowerCase().includes(query.toLowerCase())
      ),
    [data, query, status]
  );
  const columns = useMemo<ColumnDef<PackageUnit>[]>(
    () => [
      {
        id: "select",
        header: ({ table }) => (
          <input
            type="checkbox"
            aria-label="Select all visible packages"
            checked={table.getIsAllPageRowsSelected()}
            onChange={table.getToggleAllPageRowsSelectedHandler()}
          />
        ),
        cell: ({ row }) => (
          <input
            type="checkbox"
            aria-label={"Select " + row.original.group_key}
            checked={row.getIsSelected()}
            onChange={row.getToggleSelectedHandler()}
          />
        ),
        enableSorting: false,
      },
      {
        accessorKey: "group_key",
        header: "PACKAGE / CONVERSATION",
        cell: ({ row }) => (
          <div className="table-name">
            <span className="table-icon">
              <PackageOpen size={17} />
            </span>
            <div>
              <Link className="name-button" to="/packages/$packageId" params={{ packageId: row.original.unit_id }}>
                {row.original.group_key}
              </Link>
              <small>
                <ShortId id={row.original.unit_id} /> ·{" "}
                <button
                  type="button"
                  className="link-button"
                  onClick={() => setFocused(row.original)}
                  aria-label={"Quick look at " + row.original.group_key}
                >
                  Quick look
                </button>
              </small>
            </div>
          </div>
        ),
        sortingFn: "alphanumeric",
      },
      {
        accessorKey: "representation",
        header: "FORMAT",
        cell: ({ getValue }) => <span className="mono lowercase">{String(getValue())}</span>,
      },
      {
        accessorKey: "member_count",
        header: "FILES",
        cell: ({ getValue }) => <span className="mono">{Number(getValue()).toLocaleString()}</span>,
      },
      {
        accessorKey: "message_count",
        header: "RECORDS",
        cell: ({ getValue }) => <span className="mono">{Number(getValue()).toLocaleString()}</span>,
      },
      {
        accessorKey: "selection",
        header: "SELECTION",
        cell: ({ getValue }) => <Tag tone={tones[String(getValue())] || "neutral"}>{String(getValue())}</Tag>,
      },
      {
        accessorKey: "confidence",
        header: "MATCH",
        cell: ({ getValue }) => <span className="confidence">{String(getValue())}</span>,
      },
    ],
    []
  );
  const table = useReactTable({
    data: rows,
    columns,
    state: { sorting, rowSelection: selected },
    onSortingChange: setSorting,
    onRowSelectionChange: setSelected,
    getRowId: (r) => r.unit_id,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} />;
  const ids = table.getSelectedRowModel().rows.map((r) => r.original.unit_id);
  return (
    <div className="fade-in">
      <div className="page-heading">
        <div>
          <div className="eyebrow">PACKAGE TRIAGE</div>
          <h1>
            Packages <span className="heading-muted">& selection</span>
          </h1>
          <p>
            These are candidates the detectors suggested. Choose which belong in the working collection, then adopt them
            into a cell you created. Originals are never deleted.
          </p>
        </div>
      </div>
      <div className="toolbar">
        <div className="search-field">
          <Search size={17} />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search threads, representations, IDs…"
          />
        </div>
        <div className="select-wrap">
          <Filter size={16} />
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setSelected({});
            }}
            aria-label="Filter by selection"
          >
            <option value="all">All selections</option>
            {Object.keys(tones).map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
          <ChevronDown size={14} />
        </div>
        <span className="record-count">{rows.length} packages</span>
      </div>
      {ids.length > 0 && (
        <div className="selection-bar">
          <strong>{ids.length} selected</strong>
          <span>Apply to entire selected set</span>
          <div className="selection-actions">
            {(["keep", "priority", "review", "exclude"] as const).map((action) => (
              <button
                key={action}
                disabled={mut.isPending}
                onClick={() => mut.mutate({ ids, action })}
                className={"action-" + action}
              >
                {action === "keep"
                  ? "Keep"
                  : action === "exclude"
                    ? "Exclude"
                    : action === "priority"
                      ? "Priority"
                      : "Review"}
              </button>
            ))}
          </div>
          <button className="icon-button" onClick={() => setSelected({})} aria-label="Clear selection">
            <X size={18} />
          </button>
        </div>
      )}
      {note && (
        <div className="inline-note">
          <CheckCheck size={17} />
          {note}
          <button className="icon-button" onClick={() => setNote("")}>
            <X size={15} />
          </button>
        </div>
      )}
      <section className="surface table-surface">
        {rows.length === 0 ? (
          <EmptyState title="No packages match" subtitle="Adjust your filters or discover a new source collection." />
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                {table.getHeaderGroups().map((group) => (
                  <tr key={group.id}>
                    {group.headers.map((header) => (
                      <th key={header.id}>
                        <button
                          className="sort-header"
                          onClick={header.column.getToggleSortingHandler()}
                          disabled={!header.column.getCanSort()}
                        >
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          {header.column.getIsSorted() && (
                            <span className="sort-indicator">{header.column.getIsSorted() === "asc" ? "↑" : "↓"}</span>
                          )}
                        </button>
                      </th>
                    ))}
                  </tr>
                ))}
              </thead>
              <tbody>
                {table.getRowModel().rows.map((row) => (
                  <tr key={row.id} className={row.getIsSelected() ? "row-checked" : ""}>
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="table-footer">
          <span>Source files remain immutable · Package choices are reversible</span>
          <span>{table.getSelectedRowModel().rows.length} selected</span>
        </div>
      </section>
      {focused && (
        <div className="drawer-backdrop" onClick={() => setFocused(null)} role="presentation">
          <aside className="detail-drawer" onClick={(e) => e.stopPropagation()} aria-label="Package detail">
            <div className="drawer-top">
              <span className="eyebrow">PACKAGE DETAIL</span>
              <button className="icon-button" onClick={() => setFocused(null)} aria-label="Close">
                <X size={19} />
              </button>
            </div>
            <div className="drawer-heading">
              <PackageOpen size={24} />
              <h2>{focused.group_key}</h2>
            </div>
            <Tag tone={tones[focused.selection]}>{focused.selection}</Tag>
            <p className="detail-caption">
              {focused.kind} · {focused.representation}
            </p>
            <dl className="data-list">
              <dt>Cell</dt>
              <dd>
                <ShortId id={focused.container_id} />
              </dd>
              <dt>Package ID</dt>
              <dd>
                <ShortId id={focused.unit_id} />
              </dd>
              <dt>Records</dt>
              <dd>{focused.message_count}</dd>
              <dt>Members</dt>
              <dd>{focused.member_count}</dd>
              <dt>Confidence</dt>
              <dd>{focused.confidence}</dd>
            </dl>
            <h3 className="section-subtitle">Source members</h3>
            <div className="drawer-items">
              {focused.payload.members.length ? (
                focused.payload.members.map((m, i) => (
                  <div className="drawer-item" key={i}>
                    <FileText size={16} />
                    <div>
                      <strong title={m.path}>{m.path.split("/").at(-1)}</strong>
                      <small>
                        {m.role}
                        {m.record_pointer ? " · record pointer" : ""}
                      </small>
                    </div>
                  </div>
                ))
              ) : (
                <div className="muted">No individually listed members.</div>
              )}
            </div>
            <button
              className="secondary-action wide"
              onClick={() => {
                const payload = JSON.stringify(
                  { schema_version: "1.0.0", manifest_type: "package_manifest", ...focused.payload },
                  null,
                  2
                );
                navigator.clipboard
                  ?.writeText(payload)
                  .then(() => setNote("Manifest copied to clipboard."))
                  .catch(() => setNote("Clipboard access unavailable."));
              }}
            >
              <Archive size={17} /> {focused.selection === "keep" ? "Copy issued manifest" : "Copy candidate JSON"}
            </button>
            {focused.selection === "keep" && (
              <button
                className="secondary-action wide"
                onClick={() =>
                  void downloadApi(
                    "/api/packages/" + encodeURIComponent(focused.unit_id) + "/manifest.yaml",
                    "package-" + focused.unit_id + ".yaml"
                  )
                    .then((saved) => setNote(saved ? "Manifest saved." : "Save canceled."))
                    .catch((e) => setNote(e instanceof Error ? e.message : "Export failed"))
                }
              >
                <Download size={17} /> Download package YAML
              </button>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
