// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
/** Pure mapping from Cell Studio's Unit API onto the Dremio donor node shapes and the Intake mode's text (plan C3).
 * The vault tree, a cell's member tree and the cell listing all render through the ported Dremio components
 * (`src/donors/dremio`); this file is the adapter that stands where Dremio's catalog normalizer stood. Wording follows the
 * standalone app (`modules/Consignatio/ContainerStudio/web/src/components/ContainerCard.tsx`), its functional spec. No I/O.
 */
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import type {
  StudioContainer,
  StudioListedContainer,
  StudioScanResult,
  StudioScanRoot,
  StudioTreeEntry,
} from "@/lib/studio-client";

/** Display names of the kit's provider plugins. */
export const PROVIDER_NAMES: Readonly<Record<string, string>> = {
  google_takeout: "Google Takeout",
  facebook: "Facebook / Meta",
  snapchat: "Snapchat",
  phone: "Phone messages",
  sms_backup: "SMS Backup & Restore",
  ai_chat: "AI chat exports",
  generic: "Unclassified",
};
/** The provider detectors the scan form offers; `auto` lets every plugin try. */
export const PROVIDER_OPTIONS: ReadonlyArray<{ value: string; label: string }> = [
  { value: "auto", label: "Auto-detect source type" },
  { value: "phone", label: "Phone messages" },
  { value: "snapchat", label: "Snapchat" },
  { value: "facebook", label: "Facebook / Messenger" },
  { value: "google_takeout", label: "Google Takeout" },
  { value: "generic", label: "Unclassified" },
];
/** Plain-language text for each cell identity rule. */
export const EVIDENCE_RULES: Readonly<Record<string, string>> = {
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

/** Display name of a provider, falling back to its raw id. */
export function providerName(provider: string): string {
  return PROVIDER_NAMES[provider] ?? provider;
}

/** True when a cell or package match is strong enough to show as confirmed (`probable` or `verified`). */
export function isStrongMatch(confidence: string): boolean {
  return confidence === "probable" || confidence === "verified";
}

/** Tree node id for a path inside a scan root; stable so expansion and selection survive a refetch. */
export function studioNodeId(root: string, path: string): string {
  return `studio::${root}::${path}`;
}

/** The top node for one scan root (a Dremio SOURCE). A root the API cannot reach shows the `bad` source status. */
export function rootNode(root: StudioScanRoot): DremioNode {
  return {
    id: studioNodeId(root.id, ""),
    name: root.name,
    type: "SOURCE",
    fullPath: [root.name],
    state: { status: root.exists ? "good" : "bad" },
    meta: { root: root.id, path: "", kind: "root", exists: root.exists },
  };
}

/** True for supported archive/compression suffixes and recognized 7z files (raw fallback). */
export function isArchiveName(name: string): boolean {
  return /\.(zip|tar|tgz|tbz2|txz|gz|bz2|xz|7z)$/i.test(name);
}

/** One folder or file of a root listing as a tree node: folders are FOLDER, archives ARCHIVE, the rest FILE. */
export function entryNode(entry: StudioTreeEntry, root: string, parent: DremioNode): DremioNode {
  const type = entry.kind === "dir" ? "FOLDER" : isArchiveName(entry.name) ? "ARCHIVE" : "FILE";
  return {
    id: studioNodeId(root, entry.path),
    name: entry.name,
    type,
    fullPath: [...parent.fullPath, entry.name],
    meta: { root, path: entry.path, kind: entry.kind, size: entry.size },
  };
}

/** Text shown for the selected folder: `root/sub/path`, or the root alone for the whole root. */
export function scopeLabel(root: string, subpath: string): string {
  return subpath ? `${root}/${subpath}` : root;
}

/** Build a member tree from flat member paths (folders FOLDER, archives ARCHIVE, files FILE), sorted folders first then by name.
 * Inputs: member paths and an id prefix that keeps two trees on one page apart. Output: the root nodes, each folder with its
 * children loaded and `meta.files` holding the count of files beneath it. Paths repeated in the input appear once.
 */
export function memberTree(paths: readonly string[], idPrefix: string): DremioNode[] {
  type Draft = { node: DremioNode; children: Map<string, Draft> };
  const top = new Map<string, Draft>();
  for (const path of paths) {
    const parts = path.split("/").filter(Boolean);
    let level = top;
    let trail: string[] = [];
    parts.forEach((part, index) => {
      trail = [...trail, part];
      const leaf = index === parts.length - 1;
      let draft = level.get(part);
      if (!draft) {
        const type = leaf ? (isArchiveName(part) ? "ARCHIVE" : "FILE") : "FOLDER";
        draft = {
          node: {
            id: `${idPrefix}::${trail.join("/")}`,
            name: part,
            type,
            fullPath: trail,
            meta: { path: trail.join("/"), kind: leaf ? "file" : "dir" },
          },
          children: new Map(),
        };
        level.set(part, draft);
      } else if (!leaf && draft.node.type !== "FOLDER") {
        draft.node = { ...draft.node, type: "FOLDER", meta: { ...draft.node.meta, kind: "dir" } };
      }
      level = draft.children;
    });
  }
  const finish = (drafts: Map<string, Draft>): DremioNode[] =>
    [...drafts.values()]
      .map((draft) => {
        if (draft.node.type !== "FOLDER") return draft.node;
        const resources = finish(draft.children);
        const files = resources.reduce(
          (sum, child) => sum + (child.type === "FOLDER" ? Number(child.meta?.files ?? 0) : 1),
          0
        );
        return { ...draft.node, resources, meta: { ...draft.node.meta, files } };
      })
      .sort((a, b) => Number(a.type !== "FOLDER") - Number(b.type !== "FOLDER") || a.name.localeCompare(b.name));
  return finish(top);
}

/** The cell's identity rule and its strongest evidence, as one line ("Files share one +number stem · `rule` · strength 0.9"). */
export function evidenceText(container: Pick<StudioContainer, "payload">): string {
  const payload = container.payload ?? {};
  const basis = String(payload.identity_basis ?? "");
  const evidence = (payload.evidence ?? [])[0] as { rule?: string; strength?: number } | undefined;
  const parts = [EVIDENCE_RULES[basis] ?? (basis || "Not recorded")];
  if (evidence?.rule) parts.push(evidence.rule);
  if (typeof evidence?.strength === "number") parts.push(`strength ${evidence.strength}`);
  return parts.join(" · ");
}

/** One-line summary of a finding: its detail, counts, path, thread and what expected it. */
export function findingText(payload: Record<string, unknown>): string {
  const detail =
    typeof payload.detail === "string"
      ? payload.detail
      : payload.detail
        ? JSON.stringify(payload.detail)
        : typeof payload.reason === "string"
          ? payload.reason
          : "";
  const bits = [detail];
  if (typeof payload.count === "number") bits.push(`${payload.count} files`);
  if (typeof payload.unresolved_count === "number")
    bits.push(`${payload.unresolved_count} missing of ${String(payload.expected_count ?? "?")}`);
  if (typeof payload.path === "string") bits.push(payload.path);
  if (typeof payload.thread_folder === "string") bits.push(`thread ${payload.thread_folder}`);
  if (typeof payload.name === "string") bits.push(payload.name);
  if (typeof payload.expected_by === "string") bits.push(`expected by ${payload.expected_by}`);
  return bits.filter(Boolean).join(" · ");
}

/** The missing parts or candidates a finding lists, one line each: candidates with key, size and SHA-1, else references, missing or paths. */
export function missingParts(payload: Record<string, unknown>): string[] {
  if (Array.isArray(payload.candidates)) {
    return (payload.candidates as Array<Record<string, unknown>>).map(
      (candidate) =>
        `${String(candidate.key)}  (${String(candidate.size ?? "?")} bytes, sha1 ${String(candidate.sha1 ?? "not recorded")})`
    );
  }
  for (const key of ["references", "missing", "paths"]) {
    const value = payload[key];
    if (Array.isArray(value)) return value.map((item) => (typeof item === "string" ? item : JSON.stringify(item)));
  }
  return [];
}

/** A finding's code as words ("expected_not_found" → "expected not found"). */
export function findingTitle(code: string): string {
  return code.replace(/_/g, " ");
}

/** The result banner of a scan: counts, then the listing statistics the kit returned. */
export function scanSummary(result: StudioScanResult): string {
  const parts = [
    `${result.candidate_containers} candidate containers`,
    `${result.candidate_packages} candidate packages`,
    `${result.unresolved} unresolved findings`,
  ];
  const stats = result.stats;
  if (stats) {
    const stat = (key: string, label: string) => {
      if (stats[key] !== undefined && stats[key] !== null) parts.push(`${String(stats[key])} ${label}`);
    };
    stat("rows", "catalog rows");
    stat("objects_read", "files read");
    stat("expected_found_elsewhere", "found elsewhere");
    stat("expected_not_found", "not found");
  }
  return parts.join(" · ");
}

/** One row of the Containers listing from the listing contract (`GET /listing/containers`): name, package and file counts,
 * created time. Inputs: one listed cell. Output: a Dremio listing row whose `meta.containerId` opens it. Pure.
 * Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan step 1). */
export function listedContainerRow(container: StudioListedContainer): DremioNode {
  const name = container.label?.trim() || container.container_id;
  const { packages, files } = container.counts;
  return {
    id: `studio-container::${container.container_id}`,
    name,
    type: "FOLDER",
    fullPath: ["Containers", name],
    tags: [
      `${packages.toLocaleString("en-US")} ${packages === 1 ? "package" : "packages"}`,
      `${files.toLocaleString("en-US")} ${files === 1 ? "file" : "files"}`,
    ],
    meta: { containerId: container.container_id, typeLabel: "Cell", status: "", modified: container.created_at ?? "" },
  };
}

/** The name a person reads for a cell: the name it was created with, then (for older rows) its source label, export key or id. */
export function containerLabel(
  container: Pick<StudioContainer, "unit_id" | "label" | "source_label" | "export_key">
): string {
  return container.label?.trim() || container.source_label?.trim() || container.export_key?.trim() || container.unit_id;
}

/** Shorten a long id to its head and tail for display; the full id stays in the title. */
export function shortId(id: string): string {
  return id.length > 26 ? `${id.slice(0, 14)}…${id.slice(-7)}` : id;
}

/** URL parameters that hold the Intake mode's place, so a reload or a shared link returns to it. */
export const INTAKE_PARAMS = {
  view: "studio_view",
  container: "studio_container",
  root: "studio_root",
  path: "studio_path",
  file: "studio_file",
} as const;
