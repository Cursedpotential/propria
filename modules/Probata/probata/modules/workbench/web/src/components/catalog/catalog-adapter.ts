/** Map the platform catalog onto the Dremio node and entity shapes for the Catalog mode (plan D8, owner 2026-11-04):
 * Space = type folder (messaging/phone-transcripts, ai-chats/<platform>, ...), folder = container, virtual dataset = package.
 * This is the only module that knows both shapes. It does no network I/O and invents nothing: a value the catalog does not
 * carry is shown as not recorded. The C4 accepted-cell record lands here when its field names are agreed.
 */
import type { CatalogEntity, DetailColumn, OverviewField } from "@/donors/dremio/adapter";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import type { CatalogDeclaredMember, CatalogUnit, CatalogUnitVersion } from "@/lib/platform-catalog-client";

/** Type folders under `casevault/containers/` that have a subtype level (PLAN §4); every other type folder is one level. */
export const TWO_LEVEL_TYPES: ReadonlySet<string> = new Set(["exports", "messaging", "telephony", "ai-chats"]);
/** Space used for packages whose declaration has no Case Vault home yet. */
export const UNPLACED_SPACE = "Not in the Case Vault yet";
/** Folder used for packages that name no cell. */
export const NO_CONTAINER = "No cell recorded";
export const NOT_RECORDED = "Not recorded";

const ARCHIVE = /\.(zip|7z|tar|tgz|gz|bz2|xz|rar|tar\.gz|tar\.bz2|tar\.xz)$/i;
const TYPES: Array<[RegExp, string]> = [
  [/\.pdf$/i, "PDF"],
  [/\.(jpe?g|png|gif|webp|heic|heif|bmp|tiff?|svg)$/i, "Image"],
  [/\.(mp4|mov|m4v|avi|mkv|webm|3gp|wmv)$/i, "Video"],
  [/\.(mp3|m4a|wav|aac|ogg|opus|flac|amr|wma)$/i, "Audio"],
  [/\.(txt|md|log|rtf)$/i, "Text"],
  [/\.(sqlite3?|db|duckdb|parquet|mdb|accdb)$/i, "Database"],
  [/\.(json|ndjson|jsonl|xml|csv|tsv|vcf|ics|yaml|yml)$/i, "Data"],
  [/\.(html?|mhtml?)$/i, "Web page"],
  [/\.(eml|mbox|msg|pst)$/i, "Email"],
  [/\.(docx?|odt|pages)$/i, "Document"],
  [/\.(xlsx?|ods|numbers)$/i, "Spreadsheet"],
  [/\.(pptx?|odp|key)$/i, "Presentation"],
];

/** The Type column text for one path: Folder for a trailing slash, Archive (zip/7z/tar...) for archives, then PDF, Image, Video,
 * Audio, Text, Database, Data, Web page, Email, Document, Spreadsheet, Presentation, else File (.ext) or File. Inputs: a path or name. Effects: none. */
export function fileType(path: string): string {
  if (!path) return "File";
  if (path.endsWith("/")) return "Folder";
  const name = path.split("/").filter(Boolean).pop() ?? path;
  const archive = name.match(ARCHIVE);
  if (archive) return `Archive (${archive[1].toLowerCase()})`;
  for (const [pattern, label] of TYPES) if (pattern.test(name)) return label;
  const ext = name.includes(".") ? name.split(".").pop() : "";
  return ext ? `File (.${ext.toLowerCase()})` : "File";
}

/** The Case Vault key a declaration names as its home, or "" when it has none. */
export function homeKey(unit: CatalogUnit): string {
  const home = unit.declaration?.home;
  if (!home) return "";
  return typeof home === "string" ? home : (home.key ?? "");
}

export interface VaultPlace {
  space: string;
  container: string;
  prefix: string;
}
/** Read the type folder and cell folder from a Case Vault key (`.../containers/<type>[/<subtype>]/<container>/...`).
 * Inputs: a key or URI. Output: the place, or null when the key is not under `containers/`. Effects: none. */
export function vaultPlace(key: string): VaultPlace | null {
  const path = key.replace(/^[a-z0-9]+:\/\/[^/]+\//i, "").replace(/^[a-z0-9]+:[^/]*\//i, "");
  const parts = path.split("/").filter(Boolean);
  const at = parts.indexOf("containers");
  if (at < 0 || parts.length <= at + 1) return null;
  const depth = TWO_LEVEL_TYPES.has(parts[at + 1]) ? 2 : 1;
  const container = parts[at + 1 + depth];
  if (!container) return null;
  return {
    space: parts.slice(at + 1, at + 1 + depth).join("/"),
    container,
    prefix: parts.slice(0, at + 2 + depth).join("/") + "/",
  };
}

/** The version to open a package with: the newest enriched one (has a generation), else the first registered one. */
export function preferredVersion(unit: CatalogUnit): CatalogUnitVersion | undefined {
  const versions = Object.values(unit.versions ?? {});
  return versions.find((version) => version.selection?.generation_id) ?? versions[0];
}

/** URL parameters that select a package in the nine-card unit workspace (`context_unit`, `occurrence`, `version`, `generation`).
 * Inputs: the unit. Output: the params, with null for a coordinate the catalog does not hold so the caller removes it. Effects: none. */
export function packageWorkspaceParams(unit: CatalogUnit): Record<string, string | null> {
  const selection = preferredVersion(unit)?.selection;
  return {
    context_unit: unit.unit_id,
    occurrence: selection?.occurrence_id ?? null,
    version: selection?.version_id ?? null,
    generation: selection?.generation_id ?? null,
  };
}

function packageName(unit: CatalogUnit): string {
  return unit.declaration?.unit_slug || unit.unit_id;
}
function members(unit: CatalogUnit): CatalogDeclaredMember[] {
  return unit.declaration?.members ?? [];
}
function memberCount(unit: CatalogUnit): number {
  return unit.declaration?.member_count ?? members(unit).length;
}
function containerIdOf(unit: CatalogUnit): string {
  return unit.declaration?.container_id || (typeof unit.container_id === "string" ? unit.container_id : "") || "";
}

/** The Type column for a package: its members' type when they share one, `Package (mixed)` otherwise, `Package` when members are not listed inline. */
export function packageType(unit: CatalogUnit): string {
  const types = new Set(members(unit).map((member) => fileType(member.native_path)));
  if (types.size === 1) return [...types][0];
  return types.size ? "Package (mixed)" : "Package";
}

/** Status text for a package: missing required members first, then the metadata state of its preferred version. */
export function packageStatus(unit: CatalogUnit): string {
  const missing = unit.missing_required_members?.length ?? 0;
  if (missing) return `${missing}_missing_member${missing === 1 ? "" : "s"}`;
  return preferredVersion(unit)?.metadata_state === "enriched_from_retained_generation" ? "processed" : "registered";
}

/** Build the one catalog tree: type-folder SPACEs holding cell FOLDERs holding package VIRTUAL_DATASETs.
 * Inputs: every listed unit. Output: sorted space nodes with all children loaded. Effects: none.
 * Units without a Case Vault home go under the `Not in the Case Vault yet` space; units naming no cell under `No cell recorded`. */
export function buildCatalogTree(units: CatalogUnit[]): DremioNode[] {
  const spaces = new Map<
    string,
    Map<string, { name: string; containerId: string; prefix: string; units: CatalogUnit[] }>
  >();
  for (const unit of units) {
    const place = vaultPlace(homeKey(unit));
    const containerId = containerIdOf(unit);
    const space = place?.space ?? UNPLACED_SPACE;
    const folderKey = containerId || place?.container || NO_CONTAINER;
    const folders = spaces.get(space) ?? new Map();
    spaces.set(space, folders);
    const folder = folders.get(folderKey) ?? {
      name: place?.container || containerId || NO_CONTAINER,
      containerId,
      prefix: place?.prefix ?? "",
      units: [],
    };
    folder.units.push(unit);
    folders.set(folderKey, folder);
  }
  const byName = (a: DremioNode, b: DremioNode) => a.name.localeCompare(b.name);
  return [...spaces.entries()]
    .map(([space, folders]) => {
      const containers = [...folders.entries()]
        .map(([key, folder]) => {
          const packages = folder.units
            .map((unit) => ({
              id: `package::${unit.unit_id}`,
              name: packageName(unit),
              type: "VIRTUAL_DATASET" as const,
              fullPath: [space, folder.name, packageName(unit)],
              tags: [`${memberCount(unit)} member${memberCount(unit) === 1 ? "" : "s"}`],
              meta: {
                kind: "package",
                unitId: unit.unit_id,
                containerKey: key,
                space,
                typeLabel: packageType(unit),
                status: packageStatus(unit),
                modified: unit.date_end ?? undefined,
              },
            }))
            .sort(byName);
          return {
            id: `container::${space}::${key}`,
            name: folder.name,
            type: "FOLDER" as const,
            fullPath: [space, folder.name],
            resources: packages,
            tags: [`${packages.length} package${packages.length === 1 ? "" : "s"}`],
            meta: {
              kind: "container",
              containerId: folder.containerId,
              containerKey: key,
              space,
              prefix: folder.prefix,
              typeLabel: folder.prefix ? "Folder" : "Cell",
              unitIds: folder.units.map((unit) => unit.unit_id),
            },
          } satisfies DremioNode;
        })
        .sort(byName);
      return {
        id: `space::${space}`,
        name: space,
        type: "SPACE" as const,
        fullPath: [space],
        resources: containers,
        tags: [`${containers.length} container${containers.length === 1 ? "" : "s"}`],
        meta: { kind: "space", space, typeLabel: "Type folder" },
      } satisfies DremioNode;
    })
    .sort((a, b) => (a.name === UNPLACED_SPACE ? 1 : b.name === UNPLACED_SPACE ? -1 : a.name.localeCompare(b.name)));
}

/** Find a node by id anywhere in the tree. */
export function findNode(tree: DremioNode[], id: string | undefined): DremioNode | undefined {
  if (!id) return undefined;
  for (const node of tree) {
    if (node.id === id) return node;
    const found = findNode(node.resources ?? [], id);
    if (found) return found;
  }
  return undefined;
}

function code(value: string): string {
  const longest = (value.match(/`+/g) ?? []).reduce((max, run) => Math.max(max, run.length), 0);
  const fence = "`".repeat(longest + 1);
  return `${fence}${value.includes("`") ? ` ${value} ` : value}${fence}`;
}
function text(value: unknown): string {
  return typeof value === "string" && value ? value : NOT_RECORDED;
}

/** One member's lineage: its original vault/v1 path and version (C4 fields `original_v1_path`, `original_version_id`),
 * its Case Vault key and pinned B2 version. A field the catalog does not carry reads `Not recorded`. */
export function memberLineage(member: CatalogDeclaredMember): {
  originalPath: string;
  originalVersion: string;
  vaultRef: string;
  b2Version: string;
} {
  const meta = member.metadata ?? {};
  return {
    originalPath: text(meta.original_v1_path),
    originalVersion: text(meta.original_version_id),
    vaultRef: text(member.source?.source_ref),
    b2Version: text(member.source?.provider_version_id),
  };
}

/** The processing lineage of a unit: one line per registered version with its parser generation and metadata state. */
export function processingLines(unit: CatalogUnit): string[] {
  return Object.values(unit.versions ?? {}).map((version) => {
    const gen = version.generation;
    const parser = gen ? `${gen.parser_id ?? "parser"} ${gen.parser_version ?? ""}`.trim() : "not processed";
    return `- ${code(version.selection?.version_id ?? NOT_RECORDED)}: ${parser}${gen?.generation_id ? `, generation ${code(gen.generation_id)}` : ""} (${(version.metadata_state ?? "unknown").replace(/_/g, " ")})`;
  });
}

/** Details-panel entity for a package: Overview, Columns (members with type and lineage), Wiki (generated lineage). */
export function packageEntity(unit: CatalogUnit, node?: DremioNode): CatalogEntity {
  const declaration = unit.declaration ?? {};
  const place = vaultPlace(homeKey(unit));
  const overview: OverviewField[] = [
    { label: "Package (unit)", value: unit.unit_id },
    { label: "Cell", value: containerIdOf(unit) || place?.container || NOT_RECORDED },
    { label: "Type folder", value: place?.space ?? UNPLACED_SPACE, tone: place ? undefined : "warn" },
    { label: "Case Vault home", value: homeKey(unit) || NOT_RECORDED, tone: homeKey(unit) ? undefined : "warn" },
    { label: "Type", value: packageType(unit) },
    { label: "Category", value: text(declaration.category ?? unit.classification?.category) },
    { label: "Members", value: String(memberCount(unit)) },
    {
      label: "Declaration revision",
      value: declaration.revision !== undefined ? String(declaration.revision) : NOT_RECORDED,
    },
    { label: "Dates", value: unit.date_start ? `${unit.date_start} to ${unit.date_end ?? ""}` : NOT_RECORDED },
  ];
  if (unit.missing_required_members?.length)
    overview.push({ label: "Missing members", value: unit.missing_required_members.join(", "), tone: "bad" });
  if (unit.missing_metadata?.length)
    overview.push({ label: "Missing metadata", value: unit.missing_metadata.join(", "), tone: "warn" });
  const columns: DetailColumn[] = members(unit).map((member) => {
    const lineage = memberLineage(member);
    return {
      name: member.native_path,
      type: fileType(member.native_path),
      detail: `from ${lineage.originalPath} · B2 ${lineage.b2Version}`,
      status: member.source ? "ok" : "missing",
    };
  });
  const lines = [`**${packageName(unit)}**${declaration.source_root ? ` from ${code(declaration.source_root)}` : ""}`];
  if (members(unit).length) {
    lines.push(
      "",
      "### Lineage",
      "| Member | Type | Original (vault/v1) | Original version | Case Vault | B2 version |",
      "|---|---|---|---|---|---|"
    );
    for (const member of members(unit)) {
      const l = memberLineage(member);
      lines.push(
        `| ${code(member.native_path)} | ${fileType(member.native_path)} | ${code(l.originalPath)} | ${code(l.originalVersion)} | ${code(l.vaultRef)} | ${code(l.b2Version)} |`
      );
    }
  } else if (memberCount(unit))
    lines.push(
      "",
      `${memberCount(unit)} members are recorded by reference in the cell; they are not listed inline in the catalog row.`
    );
  const runs = processingLines(unit);
  lines.push("", "### Processing", ...(runs.length ? runs : ["No processing recorded."]));
  return {
    id: node?.id ?? `package::${unit.unit_id}`,
    name: packageName(unit),
    fullPath: node?.fullPath ?? [packageName(unit)],
    iconName: "entities/dataset-view",
    tags: [`Type: ${packageType(unit)}`, ...(declaration.category ? [`Category: ${declaration.category}`] : [])],
    overview,
    columns,
    wiki: lines.join("\n"),
  };
}

/** Details-panel entity for a cell: Overview, Columns (its packages with their type), Wiki (packages and member lineage summary). */
export function containerEntity(node: DremioNode, units: CatalogUnit[]): CatalogEntity {
  const meta = node.meta ?? {};
  const own = units.filter((unit) => (meta.unitIds as string[] | undefined)?.includes(unit.unit_id));
  const total = own.reduce((sum, unit) => sum + memberCount(unit), 0);
  const overview: OverviewField[] = [
    { label: "Cell", value: text(meta.containerId) },
    { label: "Type folder", value: String(meta.space) },
    { label: "Case Vault folder", value: text(meta.prefix), tone: meta.prefix ? undefined : "warn" },
    { label: "Packages", value: String(own.length) },
    { label: "Members", value: String(total) },
  ];
  const lines = [
    `Cell ${code(node.name)}${meta.prefix ? ` at ${code(String(meta.prefix))}` : ""}.`,
    "",
    "### Packages",
    ...own.map(
      (unit) =>
        `- ${code(packageName(unit))}: ${packageType(unit)}, ${memberCount(unit)} member${memberCount(unit) === 1 ? "" : "s"}, ${packageStatus(unit).replace(/_/g, " ")}`
    ),
  ];
  return {
    id: node.id,
    name: node.name,
    fullPath: node.fullPath,
    iconName: "entities/blue-folder",
    tags: node.tags ?? [],
    overview,
    wiki: lines.join("\n"),
    columns: own.map((unit) => ({
      name: packageName(unit),
      type: packageType(unit),
      detail: `${memberCount(unit)} members · ${unit.unit_id}`,
    })),
  };
}

/** Details-panel entity for a type folder: its containers and package counts. */
export function spaceEntity(node: DremioNode): CatalogEntity {
  const containers = node.resources ?? [];
  const packages = containers.reduce((sum, container) => sum + (container.resources?.length ?? 0), 0);
  return {
    id: node.id,
    name: node.name,
    fullPath: node.fullPath,
    iconName: "entities/space",
    tags: node.tags ?? [],
    overview: [
      { label: "Type folder", value: node.name },
      { label: "Cells", value: String(containers.length) },
      { label: "Packages", value: String(packages) },
    ],
    columns: containers.map((container) => ({
      name: container.name,
      type: String(container.meta?.typeLabel ?? "Folder"),
      detail: `${container.resources?.length ?? 0} packages`,
    })),
    wiki:
      node.name === UNPLACED_SPACE
        ? "These packages have no Case Vault home in their declaration yet."
        : `Type folder ${code(`casevault/containers/${node.name}/`)}.`,
  };
}
