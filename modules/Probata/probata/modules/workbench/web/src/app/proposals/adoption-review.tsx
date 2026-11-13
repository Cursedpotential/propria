/** Adoption review: what an adopt_packages proposal would bring in, with a preview of every file before Matt approves.
 * A ZIP is one row with one checkbox; its conversations are listed under it and previewable, without checkboxes of their own.
 * A loose package is its own row with its own checkbox (owner, 2026-11-12 23:25: "zip would be a zip level checkbox").
 * Built on TanStack Table (row selection, sub-rows, expansion) and the Studio file viewer (`StudioFileViewer`), not hand-rolled.
 * Reads: each candidate package, the package tree with the whole ZIP (`/packages/{id}/tree?archives=true`), previews.
 * Writes: none. The checkboxes report which rows Matt has unticked; the approve route itself takes no selection yet.
 * Each top-level row says where it lands ("Lands at: <container>/<path>", from the proposal's `placement`, the same rule
 * adoption uses: the package's own name, no scan folders; owner 2026-11-13 08:22 "No subfolders"), with a warning when
 * another source would land at the same path.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12; placement line 2026-11-13.
 */
import { useEffect, useMemo, useState } from "react";
import { useQueries } from "@tanstack/react-query";
import {
  flexRender,
  getCoreRowModel,
  getExpandedRowModel,
  useReactTable,
  type ColumnDef,
  type ExpandedState,
  type RowSelectionState,
} from "@tanstack/react-table";
import {
  Archive,
  ChevronDown,
  ChevronRight,
  Eye,
  FileText,
  MessageSquare,
} from "lucide-react";
import {
  StudioFileViewer,
  packageSource,
} from "@/components/studio/package-view";
import { proposalApi, type ProposalPlacement } from "@/lib/studio-membership-client";
import {
  adoptionRows,
  messageCount,
  type AdoptionRow,
} from "@/lib/studio-proposals";
import "@/components/studio/studio.css";

const ICONS = {
  zip: Archive,
  package: FileText,
  conversation: MessageSquare,
} as const;

export function AdoptionReview({
  packageIds,
  onUnticked,
  containerId,
  placement,
  placementError,
}: {
  packageIds: string[];
  onUnticked: (packageIds: string[]) => void;
  containerId?: string;
  placement?: ProposalPlacement[];
  placementError?: string;
}) {
  const candidates = useQueries({
    queries: packageIds.map((id) => ({
      queryKey: ["studio", "candidate-package", id, 5],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        proposalApi.candidatePackage(id, 5, signal),
      retry: false,
      staleTime: 60_000,
    })),
  });
  const loaded = candidates.filter((q) => q.data).length;
  const failed = candidates.filter((q) => q.isError).length;
  const rows = useMemo(
    () =>
      adoptionRows(
        packageIds,
        new Map(packageIds.map((id, i) => [id, candidates[i]?.data])),
      ),
    // eslint-disable-next-line react-hooks/exhaustive-deps -- rebuild when a candidate arrives, not on every render
    [packageIds.join("|"), loaded],
  );
  const [unticked, setUnticked] = useState<Record<string, boolean>>({});
  const [expanded, setExpanded] = useState<ExpandedState>(true);
  const [preview, setPreview] = useState<AdoptionRow | null>(null);
  const rowSelection = useMemo<RowSelectionState>(
    () => Object.fromEntries(rows.map((r) => [r.id, !unticked[r.id]])),
    [rows, unticked],
  );

  useEffect(() => {
    onUnticked(rows.filter((r) => unticked[r.id]).flatMap((r) => r.packageIds));
  }, [rows, unticked, onUnticked]);

  const columns = useMemo<ColumnDef<AdoptionRow>[]>(
    () => [
      {
        id: "select",
        cell: ({ row }) =>
          row.getCanSelect() ? (
            <input
              type="checkbox"
              className="pp-check"
              checked={row.getIsSelected()}
              onChange={row.getToggleSelectedHandler()}
              aria-label={`Adopt ${row.original.kind === "zip" ? "the whole ZIP" : "package"} ${row.original.label}`}
            />
          ) : (
            <span className="pp-check-spacer" aria-hidden="true" />
          ),
      },
      {
        id: "what",
        cell: ({ row }) => {
          const Icon = ICONS[row.original.kind];
          const c = row.original.candidate;
          const count = messageCount(c?.stats);
          const detail =
            row.original.kind === "zip"
              ? `ZIP · ${row.original.packageIds.length} ${row.original.packageIds.length === 1 ? "conversation" : "conversations"} proposed`
              : [
                  c?.kind?.replaceAll("_", " "),
                  c?.platform,
                  count
                    ? `${count.value.toLocaleString()} ${count.label.toLowerCase()}`
                    : null,
                ]
                  .filter(Boolean)
                  .join(" · ");
          return (
            <div className="pp-adopt-what">
              {row.getCanExpand() ? (
                <button
                  type="button"
                  className="pp-expand"
                  onClick={row.getToggleExpandedHandler()}
                  aria-expanded={row.getIsExpanded()}
                  aria-label={
                    row.getIsExpanded()
                      ? "Hide its conversations"
                      : "Show its conversations"
                  }
                >
                  {row.getIsExpanded() ? (
                    <ChevronDown size={18} />
                  ) : (
                    <ChevronRight size={18} />
                  )}
                </button>
              ) : null}
              <Icon size={18} aria-hidden="true" className="pp-adopt-icon" />
              <span className="pp-adopt-text">
                <strong>{row.original.label}</strong>
                {detail && <small>{detail}</small>}
                {row.depth === 0 &&
                  landsAt(placement, row.original.packageIds).map((p) => (
                    <small key={p.path} className="pp-lands-at">
                      Lands at: {containerId}/{p.path ?? "(no safe path)"}
                      {p.collisions.map((c, i) => (
                        <span key={i} className="pp-error" role="alert">
                          {" "}Warning: {c.source_path ?? c.source_uri} ({c.package_id}
                          {c.already_in_container ? ", already in the container" : ""}) would land at the same
                          path; placement refuses it until one is renamed.
                        </span>
                      ))}
                    </small>
                  ))}
              </span>
            </div>
          );
        },
      },
      {
        id: "preview",
        cell: ({ row }) => (
          <button
            type="button"
            className="pp-preview-button"
            aria-pressed={preview?.id === row.original.id}
            onClick={() =>
              setPreview(preview?.id === row.original.id ? null : row.original)
            }
          >
            <Eye size={16} aria-hidden="true" />
            {row.original.kind === "zip" ? "Files" : "Preview"}
          </button>
        ),
      },
    ],
    [preview, placement, containerId],
  );

  const table = useReactTable({
    data: rows,
    columns,
    getRowId: (row) => row.id,
    getSubRows: (row) => row.subRows,
    getCoreRowModel: getCoreRowModel(),
    getExpandedRowModel: getExpandedRowModel(),
    enableRowSelection: (row) => row.depth === 0,
    enableSubRowSelection: false,
    state: { rowSelection, expanded },
    onRowSelectionChange: (updater) => {
      const next =
        typeof updater === "function" ? updater(rowSelection) : updater;
      setUnticked(
        Object.fromEntries(
          rows.filter((r) => !next[r.id]).map((r) => [r.id, true]),
        ),
      );
    },
    onExpandedChange: setExpanded,
  });

  return (
    <section className="pp-section" aria-label="What would be adopted">
      <h3 className="pp-subtitle">What would be adopted</h3>
      {loaded + failed < packageIds.length && (
        <p className="pp-note" role="status">
          Reading {packageIds.length - loaded - failed} of {packageIds.length}{" "}
          packages…
        </p>
      )}
      {placementError && (
        <p className="pp-error" role="alert">
          Where these files would land could not be worked out: {placementError}
        </p>
      )}
      {failed > 0 && (
        <p className="pp-error" role="alert">
          {failed} {failed === 1 ? "package" : "packages"} could not be read;
          they are listed by ID.
        </p>
      )}
      <ul className="pp-adopt" role="list">
        {table.getRowModel().rows.map((row) => (
          <li
            key={row.id}
            className={
              "pp-adopt-row pp-adopt-row--" +
              row.original.kind +
              (row.depth ? " pp-adopt-row--child" : "")
            }
          >
            {row.getVisibleCells().map((cell) => (
              <div
                key={cell.id}
                className={"pp-adopt-cell pp-adopt-cell--" + cell.column.id}
              >
                {flexRender(cell.column.columnDef.cell, cell.getContext())}
              </div>
            ))}
          </li>
        ))}
      </ul>
      {preview && (
        <AdoptionPreview
          key={preview.id}
          row={preview}
          onClose={() => setPreview(null)}
        />
      )}
    </section>
  );
}

/** Where a row's packages land: one entry per distinct container path, with every collision named. Pure. */
function landsAt(placement: ProposalPlacement[] | undefined, packageIds: string[]) {
  const out = new Map<string, { path: string | null; collisions: ProposalPlacement["collisions"] }>();
  for (const p of placement ?? []) {
    if (!packageIds.includes(p.package_id)) continue;
    const key = p.container_relative_path ?? "";
    const seen = out.get(key) ?? { path: p.container_relative_path, collisions: [] };
    for (const c of p.collisions) {
      if (!seen.collisions.some((x) => x.source_uri === c.source_uri && x.package_id === c.package_id)) seen.collisions.push(c);
    }
    out.set(key, seen);
  }
  return [...out.values()];
}

/** The Studio file viewer on one row: a ZIP opens with every file it holds; a conversation opens on its own record. */
function AdoptionPreview({
  row,
  onClose,
}: {
  row: AdoptionRow;
  onClose: () => void;
}) {
  const source = useMemo(
    () => packageSource(row.previewPackageId, { archives: true }),
    [row.previewPackageId],
  );
  return (
    <div className="pp-viewer">
      <StudioFileViewer
        source={source}
        title={row.label}
        subtitle={
          row.kind === "zip"
            ? "Every file in this ZIP"
            : (row.candidate?.source_uri ?? undefined)
        }
        initialEntry={row.previewEntry}
        onClose={onClose}
      />
    </div>
  );
}
