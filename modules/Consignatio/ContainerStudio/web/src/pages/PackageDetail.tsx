import { useMemo, useState } from "react";
import { Link, useParams } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, CircleAlert, Search } from "lucide-react";
import { api, ApiError } from "../api";
import { EmptyState, ErrorState, Loading, Tag } from "../components/State";
import { PackageFileTree, formatSize } from "../components/PackageFileTree";
import { FilePreview } from "../components/FilePreview";
import type { PackageFile, PackageUnit } from "../types";

const selectionLabels: Record<PackageUnit["selection"], string> = {
  keep: "Kept",
  exclude: "Excluded",
  review: "Review",
  priority: "Priority",
  pending: "Pending",
};
const selectionTones: Record<PackageUnit["selection"], "neutral" | "teal" | "yellow" | "blue" | "red"> = {
  keep: "teal",
  priority: "blue",
  review: "yellow",
  exclude: "red",
  pending: "neutral",
};
const kindLabel = (kind: string) => {
  const s = kind.replaceAll("_", " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
};

/** Package view: the package's files as they sit in its cell, with a read-only preview of the selected file. */
export function PackageDetail() {
  const { packageId } = useParams({ from: "/packages/$packageId" });
  const pkg = useQuery({
    queryKey: ["package", packageId],
    queryFn: () => api.package(packageId),
    retry: (n, e) => !(e instanceof ApiError && e.status === 404) && n < 1,
  });
  const tree = useQuery({
    queryKey: ["package-tree", packageId],
    queryFn: () => api.packageTree(packageId),
    enabled: !!pkg.data,
    staleTime: 60_000,
  });
  const containerId = pkg.data?.container_id;
  const container = useQuery({
    queryKey: ["container-view", containerId],
    queryFn: () => api.containerView(containerId!),
    enabled: !!containerId,
    staleTime: 60_000,
  });
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState<PackageFile | null>(null);

  const totals = useMemo(() => {
    const entries = tree.data?.entries ?? [];
    const listed = new Set(entries.filter((e) => e.entry).map((e) => e.member));
    let files = 0,
      bytes = 0;
    for (const e of entries) {
      if (!(e.kind === "archive" && !e.entry && listed.has(e.member))) files++;
      if (!e.entry && e.size) bytes += e.size;
    }
    return { files, bytes };
  }, [tree.data]);

  if (pkg.isPending) return <Loading message="Loading package…" />;
  if (pkg.error instanceof ApiError && pkg.error.status === 404)
    return (
      <div className="surface pad">
        <EmptyState title="This package no longer exists" subtitle="It was merged into another package or removed." />
        <p className="muted" style={{ textAlign: "center" }}>
          <Link className="quiet-link" to="/packages">
            All packages
          </Link>
        </p>
      </div>
    );
  if (pkg.error) return <ErrorState error={pkg.error} />;
  const p = pkg.data;
  const containerName = container.data?.container.export_key ?? (container.isPending ? "Cell" : p.container_id);
  return (
    <div className="fade-in pv-page">
      <div className="pv-header">
        <div className="pv-header-main">
          <Link className="quiet-link pv-back" to="/containers/$containerId" params={{ containerId: p.container_id }}>
            <ChevronLeft size={15} aria-hidden="true" />
            {containerName}
          </Link>
          <h1 className="pv-title">
            {kindLabel(p.kind)} · {p.group_key}
          </h1>
          <div className="pv-pills">
            <Tag tone="blue">Package</Tag>
            <Tag tone={selectionTones[p.selection] ?? "neutral"}>{selectionLabels[p.selection] ?? p.selection}</Tag>
            <span className="muted pv-repr">{p.representation}</span>
          </div>
        </div>
        <div className="pv-totals mono">
          {tree.data
            ? `${totals.files.toLocaleString()} files · ${formatSize(totals.bytes)}`
            : `${p.member_count.toLocaleString()} files`}
        </div>
      </div>
      <div className="pv-panel surface">
        <aside className="pv-aside" aria-label="Files in this package">
          <label className="search-field pv-filter">
            <Search size={15} aria-hidden="true" />
            <input
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Filter files in this package"
              aria-label="Filter files in this package"
            />
          </label>
          {tree.isPending ? (
            <Loading message="Listing files…" />
          ) : tree.error ? (
            <ErrorState error={tree.error} />
          ) : (
            <>
              <PackageFileTree
                entries={tree.data.entries}
                filter={filter}
                selected={selected?.path ?? ""}
                onSelect={setSelected}
              />
              {tree.data.truncated && (
                <p className="inline-note pv-note">Archive listing truncated; not every entry is shown.</p>
              )}
              {tree.data.unreadable.length > 0 && (
                <div className="pv-unreadable" role="status">
                  {tree.data.unreadable.map((u) => (
                    <p key={u.member}>
                      <CircleAlert size={13} aria-hidden="true" />
                      <span>
                        <code>{u.member}</code> {u.detail}
                      </span>
                    </p>
                  ))}
                </div>
              )}
            </>
          )}
        </aside>
        <FilePreview key={selected?.path ?? ""} packageId={packageId} file={selected} />
      </div>
      <p className="pv-footer muted">Original stays in B2 · read-only preview</p>
    </div>
  );
}
