/*
 * Copyright (C) 2017-2019 Dremio Corporation
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 *
 * Modified for the Propria Workbench. Adapter between /api/intake responses and the node and entity shapes used by
 * the ported dremio/dremio-oss dac/ui components (Tree, Home listing, Wiki). It stands where dac/ui's
 * /api/v3/catalog normalizr layer stood. Mapping: docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md.
 */
import type {
  IntakeContainerDetail,
  IntakeContainerMember,
  IntakeContainerSummary,
  IntakeEntry,
  IntakeMark,
  IntakePackageSummary,
  IntakeRoot,
  ManifestStatus,
  MemberStatus,
} from "@/lib/intake-client";
import type { DremioNode, DremioNodeType } from "./resource-tree-utils";

/** Node id for a path under a root; stable across refreshes so expansion and selection survive a reload. */
export function nodeId(root: string, path: string): string {
  return `${root}::${path}`;
}

/** Split a B2 path into its segments, ignoring empty segments from leading, trailing or doubled slashes. */
export function pathSegments(path: string): string[] {
  return path.split("/").filter(Boolean);
}

/** Text of the label pill for one mark (the Dremio "tag" beside a name). */
export function markTag(mark: IntakeMark): string {
  return `${mark.kind === "container" ? "Container" : "Package"}: ${mark.name}`;
}

/** Map a tree entry onto a Dremio entity type.
 * A folder or archive marked as a container is a SPACE (the Dremio "space" icon); an unmarked folder stays a FOLDER,
 * a file stays a FILE and an unmarked archive is ARCHIVE. A package is never a tree path, so it never appears here.
 */
export function entryNodeType(entry: Pick<IntakeEntry, "kind" | "marks">): DremioNodeType {
  const container = entry.marks.some((mark) => mark.kind === "container");
  if (entry.kind === "archive") return container ? "SPACE" : "ARCHIVE";
  if (entry.kind === "folder") return container ? "SPACE" : "FOLDER";
  return "FILE";
}

/** Convert one B2/catalog root into a Dremio SOURCE node. Children load lazily (`resources` stays undefined). */
export function rootToNode(root: IntakeRoot): DremioNode {
  return {
    id: nodeId(root.id, ""),
    name: root.label,
    type: "SOURCE",
    fullPath: [root.label],
    state: { status: "good" },
    meta: { root: root.id, path: "", kind: "root", rootKind: root.kind, ancestors: [] as string[] },
  };
}

/** Convert a tree entry into a Dremio node under its parent. Marks become label pills and are kept in `meta.marks`.
 * Inputs: the entry, its root, its parent node and optionally `unselectableReason`. Output: the node. Effects: none.
 * When `unselectableReason` is given the node is shown but cannot be checked, and the reason is kept in `meta.unselectableReason` for the surface to print.
 */
export function entryToNode(
  entry: IntakeEntry,
  root: IntakeRoot,
  parent: Pick<DremioNode, "id" | "fullPath" | "meta">,
  options: { unselectableReason?: string } = {}
): DremioNode {
  const ancestors = [...((parent.meta?.ancestors as string[] | undefined) ?? []), parent.id];
  return {
    id: nodeId(root.id, entry.path),
    name: entry.name,
    type: entryNodeType(entry),
    fullPath: [...parent.fullPath, entry.name],
    tags: entry.marks.map(markTag),
    meta: {
      root: root.id,
      path: entry.path,
      kind: entry.kind,
      size: entry.size,
      modified: entry.modified,
      b2_version: entry.b2_version,
      marks: entry.marks,
      entry,
      ancestors,
      unselectableReason: options.unselectableReason,
    },
  };
}

/** Convert a marked container summary into a Dremio SPACE node (listed in the "Containers" navigation section). */
export function containerToNode(container: IntakeContainerSummary): DremioNode {
  return {
    id: `container::${container.container_id}`,
    name: container.label || container.path,
    type: "SPACE",
    fullPath: [container.label || container.path],
    tags: [`Manifest: ${container.manifest_status}`],
    meta: {
      kind: "container",
      containerId: container.container_id,
      root: container.root,
      path: container.path,
      memberCount: container.member_count,
      packageCount: container.package_count,
      manifestStatus: container.manifest_status,
    },
  };
}

/** Convert a package into a Dremio VIRTUAL_DATASET node (a package is the dataset). */
export function packageToNode(
  pkg: IntakePackageSummary,
  container: Pick<IntakeContainerSummary, "container_id" | "label" | "path">
): DremioNode {
  return {
    id: `package::${pkg.package_id}`,
    name: pkg.name,
    type: "VIRTUAL_DATASET",
    fullPath: [container.label || container.path, pkg.name],
    tags: [`${pkg.member_count} member${pkg.member_count === 1 ? "" : "s"}`],
    meta: {
      kind: "package",
      packageId: pkg.package_id,
      containerId: container.container_id,
      memberCount: pkg.member_count,
    },
  };
}

/** Convert a container member into a Dremio file node; its ok/changed/missing status is kept in `meta.status`. */
export function memberToNode(
  member: IntakeContainerMember,
  container: Pick<IntakeContainerSummary, "container_id" | "label" | "path">
): DremioNode {
  const name = member.archive_entry ?? member.path.split("/").filter(Boolean).pop() ?? member.path;
  return {
    id: `member::${container.container_id}::${member.path}`,
    name,
    type: "FILE",
    fullPath: [container.label || container.path, ...pathSegments(member.path)],
    tags: member.status === "ok" ? [] : [member.status],
    meta: {
      kind: "member",
      containerId: container.container_id,
      path: member.path,
      size: member.size,
      b2_version: member.b2_version,
      status: member.status,
      archive_entry: member.archive_entry,
    },
  };
}

/** Whether a node can be expanded in the browse tree: roots and folders only; an archive is selected, never expanded. */
export function treeNodeExpandable(node: DremioNode): boolean {
  const kind = node.meta?.kind;
  return kind === "root" || kind === "folder";
}

export type Tone = "ok" | "warn" | "bad" | "neutral";
export interface OverviewField {
  label: string;
  value: string;
  tone?: Tone;
}
export interface DetailColumn {
  name: string;
  type: string;
  status?: MemberStatus;
  detail?: string;
}
/** What the Dremio Wiki/details panel renders for one entity. */
export interface CatalogEntity {
  id: string;
  name: string;
  fullPath: string[];
  iconName: string;
  tags: string[];
  overview: OverviewField[];
  columns: DetailColumn[];
  columnsTotalLabel?: string;
  wiki: string;
}

const MANIFEST_TONE: Record<ManifestStatus, Tone> = {
  written: "ok",
  pending: "warn",
  credential_missing: "bad",
  failed: "bad",
};
const MEMBER_TONE: Record<MemberStatus, Tone> = { ok: "ok", changed: "warn", missing: "bad" };

/** Tone for a manifest status badge. */
export function manifestTone(status: ManifestStatus): Tone {
  return MANIFEST_TONE[status];
}
/** Tone for a member status badge. */
export function memberTone(status: MemberStatus): Tone {
  return MEMBER_TONE[status];
}

/** Human text for a manifest status. */
export function manifestStatusText(status: ManifestStatus): string {
  switch (status) {
    case "pending":
      return "Manifest pending";
    case "written":
      return "Manifest written";
    case "credential_missing":
      return "Manifest not written: B2 credential missing";
    case "failed":
      return "Manifest write failed";
  }
}

/** Format a byte count for display. */
export function formatBytes(bytes: number | undefined): string {
  if (bytes === undefined || bytes === null) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KiB`;
  if (bytes < 1073741824) return `${(bytes / 1048576).toFixed(1)} MiB`;
  return `${(bytes / 1073741824).toFixed(2)} GiB`;
}

/** Wrap a value in an inline code span that cannot be broken out of by backticks in the value. */
function code(value: string): string {
  const longest = (value.match(/`+/g) ?? []).reduce((max, run) => Math.max(max, run.length), 0);
  const fence = "`".repeat(longest + 1);
  return `${fence}${value.includes("`") ? ` ${value} ` : value}${fence}`;
}

/** Describe one manifest mismatch as one line of text. */
function mismatchText(mismatch: unknown): string {
  if (typeof mismatch === "string") return mismatch;
  try {
    return JSON.stringify(mismatch);
  } catch {
    return String(mismatch);
  }
}

/** Generate the container's wiki (markdown) from its real manifest, packages and members. Nothing is invented: every line is a field the API returned. */
export function containerWiki(detail: IntakeContainerDetail, summary: IntakeContainerSummary | undefined): string {
  const lines: string[] = [];
  lines.push(
    `**${manifestStatusText(detail.manifest.status)}**${detail.manifest.revision !== undefined ? `, revision ${code(String(detail.manifest.revision))}` : ""}`
  );
  if (detail.manifest.path) lines.push("", `Manifest file: ${code(detail.manifest.path)}`);
  if (summary)
    lines.push(
      "",
      `Location: ${code(`${summary.root}:${summary.path}`)}`,
      "",
      `Members: ${summary.member_count}. Packages: ${summary.package_count}.`
    );
  if (detail.packages.length) {
    lines.push(
      "",
      "### Packages",
      ...detail.packages.map(
        (pkg) => `- ${code(pkg.name)}: ${pkg.member_count} member${pkg.member_count === 1 ? "" : "s"}`
      )
    );
  }
  if (detail.manifest.mismatches.length) {
    lines.push(
      "",
      `### Mismatches (${detail.manifest.mismatches.length})`,
      ...detail.manifest.mismatches.map((mismatch) => `- ${code(mismatchText(mismatch))}`)
    );
  }
  const flagged = detail.members.filter((member) => member.status !== "ok");
  if (flagged.length)
    lines.push(
      "",
      `### Flagged members on this page (${flagged.length})`,
      ...flagged.map((member) => `- ${code(member.path)}: ${member.status}`)
    );
  return lines.join("\n");
}

/** Build the Wiki/details-panel entity for a marked container. */
export function containerEntity(detail: IntakeContainerDetail, summary: IntakeContainerSummary): CatalogEntity {
  const flagged = detail.members.filter((member) => member.status !== "ok").length;
  const overview: OverviewField[] = [
    {
      label: "Manifest",
      value: manifestStatusText(detail.manifest.status),
      tone: manifestTone(detail.manifest.status),
    },
    {
      label: "Revision",
      value: detail.manifest.revision !== undefined ? String(detail.manifest.revision) : "Not written yet",
    },
    { label: "Root", value: summary.root },
    { label: "Path", value: summary.path },
    { label: "Members", value: String(summary.member_count) },
    { label: "Packages", value: String(summary.package_count) },
    {
      label: "Flagged members",
      value: flagged ? `${flagged} changed or missing on this page` : "None on this page",
      tone: flagged ? "warn" : "ok",
    },
  ];
  return {
    id: `container::${summary.container_id}`,
    name: summary.label || summary.path,
    fullPath: [summary.label || summary.path],
    iconName: "entities/space",
    tags: [`Container: ${summary.label || summary.path}`, ...detail.packages.map((pkg) => `Package: ${pkg.name}`)],
    overview,
    columns: detail.members.map((member) => ({
      name: member.archive_entry ? `${member.path} (${member.archive_entry})` : member.path,
      type: "FILE",
      status: member.status,
      detail: `${formatBytes(member.size)} · ${member.b2_version}`,
    })),
    wiki: containerWiki(detail, summary),
  };
}
