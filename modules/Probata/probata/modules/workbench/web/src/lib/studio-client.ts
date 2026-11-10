/** Container Studio's Unit API as the Workbench reads and writes it (plan D9, phase C3).
 * The Probata Platform API mounts the kit at `/api/studio`, so every kit route `/api/<route>` answers at `/api/studio/api/<route>`,
 * same origin, no token (root AGENTS.md: internal calls trust the tailnet). The routes and shapes are the standalone app's
 * (`modules/Consignatio/ContainerStudio/web/src/api.ts`); only the base path differs. Writes here are scan, reassemble and triage:
 * all change Container Studio's working tables only, never a source file.
 */
import type { QueryClient } from "@tanstack/react-query";

/** Where the Platform API mounts the kit's own `/api` routes. */
export const STUDIO_API_BASE = "/api/studio/api";

/** One container a person created (`cs_container` with `record_kind` "working"). Detector output is never returned as a container:
 * it is a candidate. The fields from `provider` to `source_label` belong to that candidate shape and are absent on a created row. */
export interface StudioContainer {
  unit_id: string;
  container_id: string;
  record_kind?: "working";
  label?: string;
  membership_revision?: number;
  provider?: string;
  export_key?: string;
  account_id?: string | null;
  confidence?: string;
  member_count?: number;
  indexed_at?: string;
  source_label?: string;
  payload: {
    archives?: string[];
    members?: string[];
    extracted_roots?: string[];
    completeness?: string;
    evidence?: Array<Record<string, unknown>>;
    identity_basis?: string;
    [key: string]: unknown;
  };
}
/** The triage choice on a package; `pending` until the owner decides. */
export type StudioSelection = "keep" | "exclude" | "review" | "priority" | "pending";
/** The choices the triage buttons offer, in button order. */
export const TRIAGE_ACTIONS: ReadonlyArray<Exclude<StudioSelection, "pending">> = ["keep", "priority", "review", "exclude"];
/** One package inside a container (`cs_package`). */
export interface StudioPackage {
  unit_id: string;
  container_id: string;
  group_key: string;
  kind: string;
  selection: StudioSelection;
  representation: string;
  confidence: string;
  member_count: number;
  message_count: number;
  indexed_at: string;
  payload: {
    id?: string;
    members?: Array<{ path: string; role: string; uri?: string; record_pointer?: string | null }>;
    identity?: Record<string, unknown>;
    stats?: Record<string, unknown>;
    unresolved?: Array<Record<string, unknown>>;
    [key: string]: unknown;
  };
}
/** One unresolved finding (`cs_finding`): a missing part, an unmatched member or a structural irregularity, always scoped. */
export interface StudioFinding { unit_id: string; code: string; container_id?: string; payload: Record<string, unknown> }
/** One created container in the listing contract `container-studio.listing/v1` (`GET /listing/containers`): its name, when it was
 * created, its head revision and the package, file and byte counts of that revision. */
export interface StudioListedContainer {
  container_id: string;
  label: string | null;
  created_at: string | null;
  membership_revision: number;
  counts: { packages: number; files: number; bytes: number; loose_files: number };
}
/** A container with its packages and findings (`GET /containers/{id}/view`). `merged_from` names the id that was opened when it was merged here. */
export interface StudioContainerView { container: StudioContainer; packages: StudioPackage[]; findings: StudioFinding[]; merged_from?: string | null }
/** An authorized scan root (`GET /scan-roots`). */
export interface StudioScanRoot { id: string; name: string; exists: boolean }
/** One folder or file in a root (`GET /tree`). */
export interface StudioTreeEntry { name: string; path: string; kind: "dir" | "file"; size: number | null }
export interface StudioTreeListing { root: string; path: string; entries: StudioTreeEntry[]; truncated: boolean; count: number }
/** Whether catalog-first discovery (the Superindex, with reassembly) is configured. */
export interface StudioSuperindexStatus { configured: boolean; prefixes: Record<string, string> }
/** A finding that belongs to no container, returned with a scan. */
export interface StudioScopeFinding { code: string; count?: number; paths?: string[]; [key: string]: unknown }
/** What a scan or a reassembly found (`POST /scans`, `POST /reassemble`). */
export interface StudioScanResult {
  containers: number; packages: number; unresolved: number; source_label: string;
  container_ids: string[]; scope_findings: StudioScopeFinding[];
  stats?: Record<string, unknown>;
}
/** How a folder is listed for a scan: from the Superindex catalog with reassembly, or from the read-only vault mount. */
export type StudioListing = "si" | "mount";
/** The scan form's choices. `recursive` and `inspectZip` apply to mount scans only (the kit's reassembly reads the whole folder). */
export interface StudioScanRequest { rootId: string; subpath: string; provider: string; listing: StudioListing; recursive: boolean; inspectZip: boolean }

/** One person or group across the scanned packages (`GET /roster`). */
export interface StudioRosterEntry { group_key: string; packages: number; containers: number; representations: string[]; message_records_observed: number; selection: string[] }
/** What the preview pane can show for a file. */
export type StudioPreviewKind = "text" | "html" | "image" | "pdf" | "audio" | "video" | "archive" | "other";
/** One file of a package as it sits in its container; ZIP entries carry `entry` and the path `<archive>/<entry>`. */
export interface StudioPackageFile { path: string; member: string; entry: string; kind: StudioPreviewKind; size: number | null; version: string | null }
/** A package's member files (`GET /packages/{id}/tree`), with the members that could not be read and why. */
export interface StudioPackageTree { entries: StudioPackageFile[]; truncated: boolean; unreadable: Array<{ member: string; detail: string }> }
/** One page of a file's text preview (`GET /packages/{id}/preview`). */
export interface StudioTextPreview { kind: StudioPreviewKind; text: string; page: number; pages: number; size: number; name?: string }
/** One staged bundle waiting for or acknowledged by the platform (`GET /platform/outbox`, `cs_outbox`). */
export interface StudioOutboxItem { outbox_id: string; container_id: string; state: string; created_at: string; contract: string; bundle_hash: string }
/** The result of staging a container's kept packages (`POST /platform/stage/{id}`); idempotent per bundle hash. */
export interface StudioStageResult { outbox_id: string; state: string; idempotent: boolean }
/** The result of Accept (`POST /platform/accept/{id}`): the stage result plus the platform's answer. */
export interface StudioAcceptResult { staged: StudioStageResult; state: "accepted" | "submitted" | string; receipt?: unknown; idempotent?: boolean; [key: string]: unknown }
/** Durable Accept status for one Studio outbox item. */
export interface StudioAcceptStatus {
  state: "staged" | "submitted" | "failed" | "accepted";
  outbox_id: string;
  workflow_id?: string;
  detail?: string;
  receipt?: { destination?: string; si_marked?: number; member_count?: number; catalog_revision?: number; transfer_version?: string };
}

/** A failed Container Studio call with the server's status and its own detail text. */
export class StudioApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) { super(message); this.name = "StudioApiError"; this.status = status; }
}

/** Call one kit route under the mount and return its JSON. Errors carry the kit's own `detail`, which names what to fix. */
async function studioRequest<T>(path: string, init: { method?: "GET" | "POST"; body?: unknown; signal?: AbortSignal } = {}): Promise<T> {
  const method = init.method ?? "GET";
  const response = await fetch(`${STUDIO_API_BASE}${path}`, {
    method,
    headers: method === "POST" ? { Accept: "application/json", "Content-Type": "application/json" } : { Accept: "application/json" },
    credentials: "same-origin",
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
    signal: init.signal,
  });
  const raw = await response.text();
  let body: unknown = null;
  try { body = raw ? JSON.parse(raw) : null; } catch { body = null; }
  if (!response.ok) {
    const detail = body && typeof body === "object" && "detail" in body ? (body as { detail: unknown }).detail : null;
    throw new StudioApiError(response.status, typeof detail === "string" && detail ? detail : `Container Studio request failed (${response.status})`);
  }
  return body as T;
}

/** The kit's Unit API, one function per route. Every read is a GET; `scan`, `reassemble` and `triage` are the only writes. */
export const studioApi = {
  /** List the authorized scan roots. */
  roots: (signal?: AbortSignal) => studioRequest<StudioScanRoot[]>("/scan-roots", { signal }),
  /** List one folder of a root, subfolders first. Read-only, one directory read. */
  tree: (root: string, path: string, signal?: AbortSignal) =>
    studioRequest<StudioTreeListing>(`/tree?${new URLSearchParams({ root, path })}`, { signal }),
  /** Inspect one authorized vault file or archive without a discovered package. */
  vaultFileTree: (root: string, path: string, signal?: AbortSignal) =>
    studioRequest<StudioPackageTree>(`/vault/tree?${new URLSearchParams({ root, path })}`, { signal }),
  /** Preview an authorized vault file through the existing structured file handlers. */
  vaultPreview: (root: string, path: string, entry: string, page: number, signal?: AbortSignal) =>
    studioRequest<StudioTextPreview>(`/vault/preview?${new URLSearchParams({ root, path, entry, page: String(page) })}`, { signal }),
  /** Say whether catalog-first discovery is configured. */
  superindex: (signal?: AbortSignal) => studioRequest<StudioSuperindexStatus>("/superindex", { signal }),
  /** Scan a folder: from the Superindex with reassembly (`POST /reassemble`) or from the mount (`POST /scans`). Writes cs_* rows only. */
  scan: (request: StudioScanRequest) => request.listing === "si"
    ? studioRequest<StudioScanResult>("/reassemble", { method: "POST", body: { root_id: request.rootId, subpath: request.subpath, provider: request.provider } })
    : studioRequest<StudioScanResult>("/scans", { method: "POST", body: { root_id: request.rootId, subpath: request.subpath, provider: request.provider, inspect_zip: request.inspectZip, recursive: request.recursive } }),
  /** List every container a person created (none until one is created). Detector output is not listed. */
  containers: (signal?: AbortSignal) => studioRequest<StudioContainer[]>("/containers", { signal }),
  /** List the created containers with their package and file counts (the listing contract the Go engine reads). */
  containerListing: (signal?: AbortSignal) =>
    studioRequest<{ contract: string; containers: StudioListedContainer[]; next_cursor: string | null }>("/listing/containers?limit=500", { signal }),
  /** Read a container with its packages and findings; 404 when it was removed. */
  containerView: (id: string, signal?: AbortSignal) => studioRequest<StudioContainerView>(`/containers/${encodeURIComponent(id)}/view`, { signal }),
  /** List packages, optionally of one container. */
  packages: (containerId?: string, signal?: AbortSignal) =>
    studioRequest<StudioPackage[]>(`/packages${containerId ? `?${new URLSearchParams({ container_id: containerId })}` : ""}`, { signal }),
  /** List every unresolved finding. */
  findings: (signal?: AbortSignal) => studioRequest<StudioFinding[]>("/findings", { signal }),
  /** Set the triage choice on packages. Reversible; never touches a source. */
  triage: (packageIds: string[], action: StudioSelection) =>
    studioRequest<{ changed_count: number }>("/triage", { method: "POST", body: { package_ids: packageIds, action, actor: "workbench-sources" } }),
  /** List the people and groups seen across every package. */
  roster: (signal?: AbortSignal) => studioRequest<StudioRosterEntry[]>("/roster", { signal }),
  /** Read one package; 404 when it was removed. */
  package: (id: string, signal?: AbortSignal) => studioRequest<StudioPackage>(`/packages/${encodeURIComponent(id)}`, { signal }),
  /** List a package's member files for the file tree. Read-only. */
  packageTree: (id: string, signal?: AbortSignal) => studioRequest<StudioPackageTree>(`/packages/${encodeURIComponent(id)}/tree`, { signal }),
  /** Read one page of a member file's text preview. `entry` names the ZIP entry when the file is inside an archive. */
  packagePreview: (id: string, path: string, entry = "", page = 1, signal?: AbortSignal) =>
    studioRequest<StudioTextPreview>(`/packages/${encodeURIComponent(id)}/preview?${new URLSearchParams({ path, entry, page: String(page) })}`, { signal }),
  /** Fetch a member file's bytes for the preview pane (images, PDF, media). Errors carry the kit's detail (403/404/413). */
  packageRaw: async (id: string, path: string, entry = "", signal?: AbortSignal): Promise<Blob> => {
    const response = await fetch(studioPackageRawUrl(id, path, entry), { credentials: "same-origin", signal });
    if (!response.ok) {
      const body = await response.json().catch(() => null) as { detail?: unknown } | null;
      throw new StudioApiError(response.status, typeof body?.detail === "string" && body.detail ? body.detail : `Container Studio request failed (${response.status})`);
    }
    return response.blob();
  },
  /** List staged bundles and their platform state (the Accept tray). */
  outbox: (signal?: AbortSignal) => studioRequest<StudioOutboxItem[]>("/platform/outbox", { signal }),
  acceptStatus: (id: string, signal?: AbortSignal) => studioRequest<StudioAcceptStatus>(`/platform/outbox/${encodeURIComponent(id)}`, { signal }),
  /** Stage a container's kept packages as one bundle. Writes one cs_outbox row; idempotent per bundle hash. */
  stage: (containerId: string) => studioRequest<StudioStageResult>(`/platform/stage/${encodeURIComponent(containerId)}`, { method: "POST" }),
  /** Accept a container into the platform: stage it, then hand the bundle to the platform. Idempotent once acknowledged.
   * 501 when the build has no platform Accept wired; the kit's detail names the fix. */
  accept: (containerId: string) => studioRequest<StudioAcceptResult>(`/platform/accept/${encodeURIComponent(containerId)}`, { method: "POST" }),
};

/** The same-origin URL of a member file's raw bytes, for `<img>`, `<video>` and `<audio>` (range reads). */
export function studioPackageRawUrl(id: string, path: string, entry = ""): string {
  return `${STUDIO_API_BASE}/packages/${encodeURIComponent(id)}/raw?${new URLSearchParams({ path, entry })}`;
}

/** TanStack Query key root for every Container Studio read; invalidating it refreshes the whole Intake mode. */
export const STUDIO_KEY = ["studio"] as const;
export const studioKeys = {
  roots: () => [...STUDIO_KEY, "roots"] as const,
  superindex: () => [...STUDIO_KEY, "superindex"] as const,
  tree: (root: string, path: string) => [...STUDIO_KEY, "tree", root, path] as const,
  containers: () => [...STUDIO_KEY, "containers"] as const,
  listing: () => [...STUDIO_KEY, "container-listing"] as const,
  containerView: (id: string) => [...STUDIO_KEY, "container-view", id] as const,
  packages: () => [...STUDIO_KEY, "packages"] as const,
  findings: () => [...STUDIO_KEY, "findings"] as const,
  roster: () => [...STUDIO_KEY, "roster"] as const,
  package: (id: string) => [...STUDIO_KEY, "package", id] as const,
  packageTree: (id: string) => [...STUDIO_KEY, "package-tree", id] as const,
  packagePreview: (id: string, path: string, entry: string, page: number) => [...STUDIO_KEY, "package-preview", id, path, entry, page] as const,
  outbox: () => [...STUDIO_KEY, "outbox"] as const,
};

/** Container Studio working tables whose changes make an open Intake view stale. Occurrences and edges are left out: a scan
 * writes thousands of them, and the container, package and finding rows written with them already carry the change. */
export const STUDIO_LIVE_TABLES: ReadonlySet<string> = new Set(["cs_container", "cs_package", "cs_finding", "cs_outbox"]);

/** One change pushed by `/api/live` (plan D10): `{source, table, action, id, record, at}`. */
export interface StudioLiveEvent { source?: string; table?: string; action?: string; id?: string; record?: Record<string, unknown>; [key: string]: unknown }

/** Mark Container Studio reads stale after a pushed change so open views refetch without a reload.
 * Inputs: the shared query client and one live event. Output: whether the event touched Container Studio. Effects: invalidates the
 * container list, package list and findings; a container or package change also invalidates that container's view. Folder listings
 * are left alone: they are the vault, not the working tables. Choose it as the live channel's Intake handler.
 */
export function applyStudioLiveEvent(client: Pick<QueryClient, "invalidateQueries">, event: StudioLiveEvent): boolean {
  if (!event || typeof event.table !== "string" || !STUDIO_LIVE_TABLES.has(event.table)) return false;
  for (const key of [studioKeys.containers(), studioKeys.listing(), studioKeys.packages(), studioKeys.findings(), studioKeys.roster()]) void client.invalidateQueries({ queryKey: key });
  if (event.table === "cs_outbox") void client.invalidateQueries({ queryKey: studioKeys.outbox() });
  if (event.table === "cs_package") void client.invalidateQueries({ queryKey: [...STUDIO_KEY, "package"] });
  const record = event.record ?? {};
  const containerId = typeof record.container_id === "string" ? record.container_id : event.table === "cs_container" && typeof record.unit_id === "string" ? record.unit_id : "";
  if (containerId) void client.invalidateQueries({ queryKey: studioKeys.containerView(containerId) });
  else void client.invalidateQueries({ queryKey: [...STUDIO_KEY, "container-view"] });
  return true;
}
