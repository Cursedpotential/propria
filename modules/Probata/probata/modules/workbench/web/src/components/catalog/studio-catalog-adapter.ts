/** Read and present Cell Studio's created-cell documents in the existing Dremio Catalog panes.
 * Membership, recorded home and processing remain separate. No writes, placement claims or legacy unit registration.
 */
import type { CatalogEntity } from "@/donors/dremio/adapter";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { STUDIO_API_BASE, StudioApiError, studioKeys } from "@/lib/studio-client";
import type { StudioAdoptedPackage, StudioCreatedContainer } from "@/lib/studio-membership-client";
import { fileType, NOT_RECORDED } from "./catalog-adapter";

/** Fields returned by Studio's native cell summary/document routes, including its recorded B2 home. */
export interface CatalogStudioContainer extends Omit<StudioCreatedContainer["container"], "package_count"> {
  record_kind: "working";
  package_count?: number;
  where_it_is?: { volume?: string | null; bucket?: string | null; prefix?: string | null } | null;
}
/** An adopted package summary; members are read separately by Studio when an operator opens the package. */
export interface CatalogStudioPackage extends Pick<
  StudioAdoptedPackage,
  | "package_id"
  | "container_id"
  | "title"
  | "platform"
  | "format"
  | "source_uri"
  | "record_pointer"
  | "members_total"
  | "tags"
> {
  owner_container_id: string;
  adopted: boolean;
  processable: boolean;
  processing?: { extract_scope?: string | null; brain_processed_at?: string | null; brain_document_ids?: string[] };
}
export interface CatalogStudioDocument {
  container: CatalogStudioContainer;
  packages: CatalogStudioPackage[];
  packages_truncated: boolean;
}
interface ContainerPage {
  containers: CatalogStudioContainer[];
  next_cursor: string | null;
}

/** Share Studio's cache invalidation prefixes so its live membership events refresh Catalog too. */
export const studioCatalogKeys = {
  containers: () => [...studioKeys.containers(), "documents"] as const,
  container: (id: string) => [...studioKeys.containerView(id), "documents"] as const,
};

/** Read one native Studio document route, retaining its typed error message. Inputs: route and abort signal.
 * Output: JSON document. Side effects: one same-origin GET. Use for Catalog's document reads only.
 */
async function readDocument<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${STUDIO_API_BASE}/documents/${path}`, {
    method: "GET",
    credentials: "same-origin",
    headers: { Accept: "application/json" },
    signal,
  });
  const body = await response.json();
  if (!response.ok)
    throw new StudioApiError(
      response.status,
      body?.error?.message ?? body?.detail ?? `Cell Studio request failed (${response.status})`
    );
  return body as T;
}

/** Read all created-cell summary pages without reading any package lists. No processing or consolidation filter.
 * Inputs: abort signal. Output: native Studio summaries. Side effects: paged GETs, with repeated cursors refused.
 */
export async function listStudioCatalogContainers(signal?: AbortSignal): Promise<CatalogStudioContainer[]> {
  const containers: CatalogStudioContainer[] = [],
    seen = new Set<string>();
  let after: string | null = "";
  while (after !== null) {
    const params = new URLSearchParams({ limit: "500", ...(after ? { after } : {}) });
    const page: ContainerPage = await readDocument(`containers?${params}`, signal);
    if (!Array.isArray(page.containers)) throw new Error("Cell Studio did not return a cell list.");
    containers.push(...page.containers);
    after = page.next_cursor;
    if (after !== null && (typeof after !== "string" || !after || seen.has(after)))
      throw new Error("Cell Studio's cell cursor repeated or is missing; the list is incomplete.");
    if (after !== null) seen.add(after);
  }
  return containers;
}

/** Read adopted packages nested through the selected created cell. Inputs: exact cell ID and abort signal.
 * Output: one bounded native document (truncation stays visible). Side effects: one GET, only on selection.
 */
export function readStudioCatalogContainer(id: string, signal?: AbortSignal): Promise<CatalogStudioDocument> {
  return readDocument(`containers/${encodeURIComponent(id)}?package_limit=5000`, signal);
}

/** The stable Catalog tree coordinate for an existing Studio cell ID. */
export function studioContainerNodeId(id: string): string {
  return `container::${id}`;
}
/** Extract a selected Studio ID from its tree coordinate; legacy unit coordinates remain separate. */
export function studioContainerId(nodeId?: string): string {
  return nodeId?.startsWith("container::") ? nodeId.slice("container::".length) : "";
}
/** Recorded cell home, never evidence that package bytes have already consolidated there. */
export function studioContainerHome(container: CatalogStudioContainer): string {
  const home = container.where_it_is;
  return home?.prefix ? (home.bucket ? `b2://${home.bucket}/${home.prefix}` : home.prefix) : NOT_RECORDED;
}
/** Processing text reflects only the native processing fields, independently of adoption. */
export function studioPackageProcessing(pkg: CatalogStudioPackage): string {
  return pkg.processing?.brain_processed_at
    ? `Brain processed ${pkg.processing.brain_processed_at}`
    : "No Brain processing recorded";
}

/** Build cell folders directly from Studio identities, with packages only for the selected document.
 * Inputs: summary list and optional selected document. Output: sorted Dremio nodes. No I/O or inferred placement.
 */
export function buildStudioCatalogTree(
  containers: CatalogStudioContainer[],
  document?: CatalogStudioDocument
): DremioNode[] {
  return containers
    .map((summary): DremioNode => {
      const loaded = document?.container.container_id === summary.container_id ? document : undefined;
      const container = loaded?.container ?? summary;
      const name = container.label || container.container_id;
      const count = container.package_count;
      return {
        id: studioContainerNodeId(container.container_id),
        name,
        type: "FOLDER",
        fullPath: [name],
        tags: container.tags,
        resources: loaded?.packages
          .map((pkg): DremioNode => ({
            id: `package::${pkg.package_id}`,
            name: pkg.title || pkg.package_id,
            type: "VIRTUAL_DATASET",
            fullPath: [name, pkg.title || pkg.package_id],
            tags: pkg.tags,
            meta: {
              kind: "package",
              packageId: pkg.package_id,
              containerId: container.container_id,
              typeLabel: pkg.format || fileType(pkg.source_uri || pkg.title || ""),
              status: "adopted",
            },
          }))
          .sort((a, b) => a.name.localeCompare(b.name)),
        meta: { kind: "container", containerId: container.container_id, typeLabel: "Cell", packageCount: count },
      };
    })
    .sort((a, b) => a.name.localeCompare(b.name));
}

/** Details for a native cell or adopted package, retaining exact IDs and source locators.
 * Inputs: selected node, summary list, optional selected document. Output: Dremio entity. No network or writes.
 */
export function studioCatalogEntity(
  node: DremioNode,
  containers: CatalogStudioContainer[],
  document?: CatalogStudioDocument
): CatalogEntity | undefined {
  const container =
    document && document.container.container_id === node.meta?.containerId
      ? document.container
      : containers.find((entry) => entry.container_id === node.meta?.containerId);
  if (!container) return undefined;
  const base = { id: node.id, name: node.name, fullPath: node.fullPath, tags: node.tags ?? [] };
  if (node.meta?.kind === "package") {
    const pkg = document?.packages.find((entry) => entry.package_id === node.meta?.packageId);
    if (!pkg) return undefined;
    return {
      ...base,
      iconName: "entities/dataset-view",
      overview: [
        { label: "Package", value: pkg.package_id },
        { label: "Cell", value: container.label || container.container_id },
        { label: "Cell ID", value: pkg.container_id },
        { label: "Membership", value: "Adopted" },
        { label: "Source locator", value: pkg.source_uri || NOT_RECORDED },
        { label: "Record pointer", value: pkg.record_pointer || NOT_RECORDED },
        { label: "Cell home", value: studioContainerHome(container) },
        { label: "Members", value: String(pkg.members_total) },
        { label: "Platform", value: pkg.platform || NOT_RECORDED },
        { label: "Format", value: pkg.format || NOT_RECORDED },
        { label: "Processing", value: studioPackageProcessing(pkg) },
      ],
      columns: [],
      wiki: "This package is adopted into the cell. Its source locator records where Studio reads it; the cell home is separate from completed physical consolidation.",
    };
  }
  const loaded = document?.container.container_id === container.container_id ? document : undefined;
  return {
    ...base,
    iconName: "entities/blue-folder",
    overview: [
      { label: "Cell", value: container.container_id },
      { label: "Membership", value: "Created" },
      {
        label: "Membership revision",
        value:
          container.membership_revision === null || container.membership_revision === undefined
            ? NOT_RECORDED
            : String(container.membership_revision),
      },
      { label: "Cell home", value: studioContainerHome(container) },
      {
        label: "Adopted packages",
        value: loaded ? String(loaded.container.package_count ?? loaded.packages.length) : "Open cell to read packages",
      },
    ],
    columns:
      loaded?.packages.map((pkg) => ({
        name: pkg.title || pkg.package_id,
        type: pkg.format || "Package",
        detail: `${pkg.package_id} · Adopted · ${studioPackageProcessing(pkg)}`,
      })) ?? [],
    wiki: "A cell Matt created in Cell Studio. Adopted packages are available before processing or consolidation. The recorded cell home does not establish that every member file has moved.",
  };
}
