import { useEffect, useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, CircleAlert, Database, File, Folder, FolderOpen, ExternalLink } from "lucide-react";
import { api, ApiError } from "../api";
import type { ContainerView, Finding, PackageUnit } from "../types";
import { EmptyState, ErrorState, Loading, ShortId, Tag } from "./State";

export const providerNames: Record<string, string> = {
  google_takeout: "Google Takeout",
  facebook: "Facebook / Meta",
  snapchat: "Snapchat",
  phone: "Phone messages",
  generic: "Unclassified",
};
const rulesText: Record<string, string> = {
  provider_named_source_root: "Folder name names the provider export",
  matching_phone_stem: "Files share one +number stem",
  takeout_multipart_filename: "Takeout multipart ZIP names",
  takeout_extracted_candidate: "Extracted Takeout folder",
  snapchat_export_stem: "Snapchat export folder name",
  facebook_export_root: "Facebook export folder name",
  message_export_structure: "Messenger folder structure",
  explicit_source_scope: "Provider chosen by you for this folder",
  no_provider_signature: "No provider signature found",
};

interface TreeNode {
  name: string;
  path: string;
  children: Map<string, TreeNode>;
  file: boolean;
}

function buildTree(paths: string[]): TreeNode {
  const root: TreeNode = { name: "", path: "", children: new Map(), file: false };
  for (const path of paths) {
    let node = root;
    path.split("/").forEach((part, i, parts) => {
      let next = node.children.get(part);
      if (!next) {
        next = { name: part, path: parts.slice(0, i + 1).join("/"), children: new Map(), file: i === parts.length - 1 };
        node.children.set(part, next);
      }
      node = next;
    });
  }
  return root;
}
function countFiles(node: TreeNode): number {
  return node.file ? 1 : [...node.children.values()].reduce((a, c) => a + countFiles(c), 0);
}

function TreeBranch({ node, depth, open: initial }: { node: TreeNode; depth: number; open: boolean }) {
  const [open, setOpen] = useState(initial);
  const kids = [...node.children.values()].sort(
    (a, b) => Number(a.file) - Number(b.file) || a.name.localeCompare(b.name)
  );
  if (node.file)
    return (
      <div className="tree-row" style={{ paddingLeft: depth * 16 + 20 }}>
        <File size={13} />
        <span>{node.name}</span>
      </div>
    );
  return (
    <>
      <button
        type="button"
        className="tree-row tree-folder"
        style={{ paddingLeft: depth * 16 }}
        onClick={() => setOpen(!open)}
      >
        {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
        {open ? <FolderOpen size={13} /> : <Folder size={13} />}
        <span>{node.name}</span>
        <small>{countFiles(node)}</small>
      </button>
      {open && kids.map((k) => <TreeBranch key={k.path} node={k} depth={depth + 1} open={false} />)}
    </>
  );
}

export function MemberTree({ paths, max = 4000 }: { paths: string[]; max?: number }) {
  const tree = useMemo(() => buildTree(paths.slice(0, max)), [paths, max]);
  const kids = [...tree.children.values()].sort(
    (a, b) => Number(a.file) - Number(b.file) || a.name.localeCompare(b.name)
  );
  return (
    <div className="member-tree">
      {kids.map((k) => (
        <TreeBranch key={k.path} node={k} depth={0} open={kids.length <= 3} />
      ))}
      {paths.length > max && (
        <p className="muted">
          Showing the first {max.toLocaleString()} of {paths.length.toLocaleString()} members.
        </p>
      )}
    </div>
  );
}

function findingText(f: Record<string, unknown>): string {
  const detail = typeof f.detail === "string" ? f.detail : f.detail ? JSON.stringify(f.detail) : "";
  const bits = [detail];
  if (typeof f.count === "number") bits.push(`${f.count} files`);
  if (typeof f.unresolved_count === "number") bits.push(`${f.unresolved_count} missing of ${f.expected_count ?? "?"}`);
  if (typeof f.path === "string") bits.push(f.path);
  if (typeof f.thread_folder === "string") bits.push("thread " + f.thread_folder);
  if (typeof f.name === "string") bits.push(f.name);
  if (typeof f.expected_by === "string") bits.push("expected by " + f.expected_by);
  return bits.filter(Boolean).join(" · ");
}
function missingList(f: Record<string, unknown>): string[] {
  if (Array.isArray(f.candidates))
    return (f.candidates as Array<Record<string, unknown>>).map(
      (c) => `${String(c.key)}  (${String(c.size ?? "?")} bytes, sha1 ${String(c.sha1 ?? "—")})`
    );
  for (const key of ["references", "missing", "paths"]) {
    const v = f[key];
    if (Array.isArray(v)) return v.map((x) => (typeof x === "string" ? x : JSON.stringify(x)));
  }
  return [];
}

export function FindingList({ findings }: { findings: Array<{ code: string; payload: Record<string, unknown> }> }) {
  if (!findings.length) return <p className="muted">No unresolved findings.</p>;
  return (
    <div className="finding-list">
      {findings.map((f, i) => {
        const missing = missingList(f.payload);
        return (
          <details className="finding-row" key={i}>
            <summary>
              <CircleAlert size={14} />
              <strong>{f.code.replaceAll("_", " ")}</strong>
              <span>{findingText(f.payload)}</span>
            </summary>
            {missing.length > 0 && (
              <ul className="missing-list">
                {missing.slice(0, 300).map((m) => (
                  <li key={m}>
                    <code>{m}</code>
                  </li>
                ))}
                {missing.length > 300 && <li className="muted">…{missing.length - 300} more</li>}
              </ul>
            )}
          </details>
        );
      })}
    </div>
  );
}

function PackageRow({ p }: { p: PackageUnit }) {
  const issues = p.payload.unresolved || [];
  return (
    <details className="package-row">
      <summary>
        <Database size={14} />
        <Link
          className="package-link"
          to="/packages/$packageId"
          params={{ packageId: p.unit_id }}
          title="Open package view"
        >
          <strong>{p.group_key}</strong>
        </Link>
        <small>
          {p.kind.replaceAll("_", " ")} · {p.representation} · {p.member_count} members
          {p.message_count ? ` · ${p.message_count} messages` : ""}
        </small>
        <Tag tone={p.confidence === "probable" ? "teal" : "neutral"}>{p.confidence}</Tag>
        {issues.length > 0 && <Tag tone="yellow">{issues.length} open</Tag>}
      </summary>
      <MemberTree paths={p.payload.members.map((m) => m.path)} max={500} />
      {issues.length > 0 && (
        <FindingList findings={issues.map((x) => ({ code: String(x.code ?? "unresolved"), payload: x }))} />
      )}
    </details>
  );
}

export function ContainerBody({ view, full = false }: { view: ContainerView; full?: boolean }) {
  const c = view.container,
    payload = c.payload;
  const ev = (payload.evidence || [])[0] as { rule?: string; observed?: string; strength?: number } | undefined;
  const basis = String(payload.identity_basis ?? "");
  const findings: Finding[] = view.findings;
  return (
    <div className="container-card">
      <div className="cc-head">
        <div>
          <div className="eyebrow">{providerNames[c.provider] ?? c.provider}</div>
          <h2>{c.export_key}</h2>
          <small className="muted">
            {c.source_label} · <ShortId id={c.unit_id} />
          </small>
        </div>
        <div className="cc-tags">
          <Tag tone={c.provider === "generic" ? "yellow" : "blue"}>{c.provider}</Tag>
          <Tag tone={c.confidence === "probable" || c.confidence === "verified" ? "teal" : "neutral"}>
            {c.confidence}
          </Tag>
          {!full && (
            <Link className="quiet-link" to="/containers/$containerId" params={{ containerId: c.unit_id }}>
              Open <ExternalLink size={13} />
            </Link>
          )}
        </div>
      </div>
      <dl className="data-list cc-facts">
        <dt>Evidence rule</dt>
        <dd>
          {rulesText[basis] ?? basis}
          {ev?.rule ? (
            <>
              {" "}
              · <code>{ev.rule}</code>
            </>
          ) : null}
          {ev?.strength !== null && ev?.strength !== undefined ? ` · strength ${ev.strength}` : ""}
        </dd>
        <dt>Members</dt>
        <dd>
          {c.member_count.toLocaleString()} files
          {payload.archives?.length ? ` · ${payload.archives.length} archives` : ""}
        </dd>
        <dt>Packages</dt>
        <dd>{view.packages.length}</dd>
        <dt>Findings</dt>
        <dd>{findings.length}</dd>
      </dl>
      <div className="cc-grid">
        <section>
          <h3 className="section-subtitle">Members</h3>
          <MemberTree paths={payload.members || []} max={full ? 20000 : 3000} />
        </section>
        <section>
          <h3 className="section-subtitle">Packages ({view.packages.length})</h3>
          {view.packages.length === 0 ? (
            <p className="muted">No packages found in this cell.</p>
          ) : (
            <div className="package-list">
              {view.packages.map((p) => (
                <PackageRow key={p.unit_id} p={p} />
              ))}
            </div>
          )}
          <h3 className="section-subtitle">Unresolved findings and missing parts ({findings.length})</h3>
          <FindingList findings={findings} />
        </section>
      </div>
    </div>
  );
}

export function ContainerCard({ id, full = false }: { id: string; full?: boolean }) {
  const client = useQueryClient();
  const { data, isPending, error } = useQuery({
    queryKey: ["container-view", id],
    queryFn: () => api.containerView(id),
    retry: (count, err) => !(err instanceof ApiError && err.status === 404) && count < 1,
  });
  // A 404 means the list the click came from is stale (a merge or cleanup ran since); refresh it.
  useEffect(() => {
    if (error instanceof ApiError && error.status === 404) void client.invalidateQueries({ queryKey: ["containers"] });
  }, [error, client]);
  if (isPending) return <Loading message="Loading cell…" />;
  if (error instanceof ApiError && error.status === 404)
    return (
      <div className="surface pad">
        <EmptyState title="This cell no longer exists" subtitle="It was merged into another cell or removed." />
        <p className="muted" style={{ textAlign: "center" }}>
          <Link className="quiet-link" to="/containers">
            All cells
          </Link>
        </p>
      </div>
    );
  if (error) return <ErrorState error={error} />;
  return (
    <>
      {data.merged_from && (
        <p role="status" className="inline-note">
          The cell you opened ({data.merged_from}) was merged into this one.
        </p>
      )}
      <ContainerBody view={data} full={full} />
    </>
  );
}
