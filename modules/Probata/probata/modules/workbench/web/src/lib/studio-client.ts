/** Cell Studio's Unit API as the Workbench reads and writes it (plan D9, phase C3).
 * The Probata Platform API mounts the kit at `/api/studio`, so every kit route `/api/<route>` answers at `/api/studio/api/<route>`,
 * same origin, no token (root AGENTS.md: internal calls trust the tailnet). The routes and shapes are the standalone app's
 * (`modules/Consignatio/ContainerStudio/web/src/api.ts`); only the base path differs. Writes here are detection (scan and the detection workflows):
 * all change Cell Studio's working tables only, never a source file.
 * `packageTree(..., { archives })` (whole ZIP of a record-range package, for proposal review): Claude Code · Opus 5.5 · 2026-11-12.
 */
import type { QueryClient } from "@tanstack/react-query";

/** Where the Platform API mounts the kit's own `/api` routes. */
export const STUDIO_API_BASE = "/api/studio/api";

/** One cell a person created (`cs_container` with `record_kind` "working"). Detector output is never returned as a cell:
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
/** The detector's triage value still carried on a candidate row (the triage screen was removed, Sources plan O3). */
export type StudioSelection = "keep" | "exclude" | "review" | "priority" | "pending";
/** One package inside a cell (`cs_package`). */
export interface StudioPackage {
  unit_id: string;
  container_id: string;
  group_key: string;
  kind?: string;
  selection: StudioSelection;
  representation: string;
  confidence: string;
  member_count: number;
  message_count: number;
  indexed_at: string;
  payload: {
    id?: string;
    members?: Array<{ path: string; role: string; uri?: string; record_pointer?: string | null }>;
    kind?: string;
    package_format?: string;
    identity?: Record<string, unknown>;
    stats?: Record<string, unknown>;
    unresolved?: Array<Record<string, unknown>>;
    [key: string]: unknown;
  };
}
/** One unresolved finding (`cs_finding`): a missing part, an unmatched member or a structural irregularity, always scoped. */
export interface StudioFinding {
  unit_id: string;
  code: string;
  container_id?: string;
  payload: Record<string, unknown>;
}
/** One created cell in the listing contract `container-studio.listing/v1` (`GET /listing/containers`): its name, when it was
 * created, its head revision and the package, file and byte counts of that revision. */
export interface StudioListedContainer {
  container_id: string;
  label: string | null;
  created_at: string | null;
  membership_revision: number;
  counts: { packages: number; files: number; bytes: number; loose_files: number };
}
/** One candidate package in the paged candidate read (`GET /candidates/candidate_packages`): what a detector suggested, never a
 * package until Matt adopts it. `adopted_into` names his cell once he has. Byline: Claude Code · Opus 5.5 · 2026-11-21. */
export interface StudioCandidateSummary {
  candidate_package_id: string;
  candidate_container_id: string | null;
  kind: string | null;
  group_key: string | null;
  title: string | null;
  platform: string | null;
  format: string | null;
  source_uri: string | null;
  members_total: number;
  tags: string[];
  adopted_into: string | null;
}
/** A detection workflow run (SMS propose, candidate rescan): `state` is Temporal's status in lower case (running, completed,
 * failed, ...) or, on a host without Temporal, the in-process job's (running, finished, failed). */
export interface StudioDetectionRun {
  workflow_id?: string;
  id?: string;
  run_id?: string;
  state: string;
  error?: unknown;
  result?: unknown;
  [key: string]: unknown;
}
export type StudioCandidateSort = "name_asc" | "name_desc" | "files_asc" | "files_desc";

export interface StudioCandidateFilters {
  provider?: string;
  name?: string;
  adoption?: "all" | "available" | "adopted";
  sort?: StudioCandidateSort;
  group?: "none" | "type";
}

/** One page of candidate packages; `next_cursor` is null on the last page. */
export interface StudioCandidatePage {
  candidate_packages: StudioCandidateSummary[];
  next_cursor: string | null;
}
/** A cell with its packages and findings (`GET /containers/{id}/view`). `merged_from` names the id that was opened when it was merged here. */
export interface StudioContainerView {
  container: StudioContainer;
  packages: StudioPackage[];
  findings: StudioFinding[];
  merged_from?: string | null;
}
/** An authorized scan root (`GET /scan-roots`). */
export interface StudioScanRoot {
  id: string;
  name: string;
  exists: boolean;
  can_adopt?: boolean;
  start_here?: boolean;
}
/** One folder or file in a root (`GET /tree`). */
export interface StudioTreeEntry {
  name: string;
  path: string;
  kind: "dir" | "file";
  size: number | null;
}
export interface StudioTreeListing {
  root: string;
  path: string;
  entries: StudioTreeEntry[];
  truncated: boolean;
  count: number;
}
/** A finding that belongs to no cell, returned with a scan. */
export interface StudioScopeFinding {
  code: string;
  count?: number;
  paths?: string[];
  [key: string]: unknown;
}
/** What a scan or a reassembly Matt started suggested (`POST /scans`, `POST /reassemble`): candidates only, never
 * containers (owner, 2026-11-11 22:52). Byline: Claude Code · Opus 5.5 · 2026-11-11. */
export interface StudioScanResult {
  candidate_containers: number;
  candidate_packages: number;
  unresolved: number;
  source_label: string;
  candidate_container_ids: string[];
  scope_findings: StudioScopeFinding[];
  stats?: Record<string, unknown>;
}
/** The Detect choices for a mount scan (`POST /scans`). The Superindex listing is gone (dead 2026-11-17, Sources plan step 8). */
export interface StudioScanRequest {
  rootId: string;
  subpath: string;
  provider: string;
  recursive: boolean;
  inspectZip: boolean;
}

/** One person or group across the scanned packages (`GET /roster`). */
export interface StudioRosterEntry {
  group_key: string;
  packages: number;
  containers: number;
  representations: string[];
  message_records_observed: number;
  selection: string[];
}
/** What the preview pane can show for a file. */
export type StudioPreviewKind = "text" | "html" | "image" | "pdf" | "audio" | "video" | "archive" | "other";
/** One file of a package as it sits in its cell; ZIP entries carry `entry` and the path `<archive>/<entry>`. */
export interface StudioPackageFile {
  path: string;
  member: string;
  entry: string;
  kind: StudioPreviewKind;
  size: number | null;
  version: string | null;
  /** The member's stored role (e.g. `sms_backup_xml`) and its own B2 address, on whole members only (2026-11-25). */
  role?: string;
  source_ref?: string;
}
/** A package's member files (`GET /packages/{id}/tree`), with the members that could not be read and why. */
export interface StudioPackageTree {
  entries: StudioPackageFile[];
  truncated: boolean;
  unreadable: Array<{ member: string; detail: string }>;
  archive_pages?: Array<{ member: string; next_offset: number }>;
  unpageable?: boolean;
}
export interface StudioPackageArchivePage {
  entries: StudioPackageFile[];
  next_offset: number | null;
}
/** One page of a file's text preview (`GET /packages/{id}/preview`). */
export interface StudioTextPreview {
  kind: StudioPreviewKind;
  text: string;
  page: number;
  pages: number;
  size: number;
  name?: string;
}

export interface StudioQueueEntry {
  package_id: string;
  container_id: string;
  processing_queue_order: number;
  processing_queued_at: string;
  workflow_id?: string;
}
export interface StudioQueueSchedule {
  exists: boolean;
  enabled: boolean;
  every_minutes?: number;
  running?: string[];
}
export interface StudioQueueList {
  defined: boolean;
  truncated: boolean;
  packages: StudioQueueEntry[];
}

/** A failed Cell Studio call with the server's status and its own detail text. */
export class StudioApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "StudioApiError";
    this.status = status;
  }
}

/** Call one kit route under the mount and return its JSON. Errors carry the kit's own `detail`, which names what to fix. */
export async function studioRequest<T>(
  path: string,
  init: { method?: "GET" | "POST" | "DELETE"; body?: unknown; signal?: AbortSignal } = {}
): Promise<T> {
  const method = init.method ?? "GET";
  const response = await fetch(`${STUDIO_API_BASE}${path}`, {
    method,
    headers:
      method === "POST"
        ? { Accept: "application/json", "Content-Type": "application/json" }
        : { Accept: "application/json" },
    credentials: "same-origin",
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
    signal: init.signal,
  });
  const raw = await response.text();
  let body: unknown = null;
  try {
    body = raw ? JSON.parse(raw) : null;
  } catch {
    body = null;
  }
  if (!response.ok) {
    const detail = body && typeof body === "object" && "detail" in body ? (body as { detail: unknown }).detail : null;
    throw new StudioApiError(
      response.status,
      typeof detail === "string" && detail ? detail : `Cell Studio request failed (${response.status})`
    );
  }
  return body as T;
}

/** The kit's Unit API, one function per route. Every read is a GET; the writes are `scan` and the detection workflow starts. */
export const studioApi = {
  processingQueue: (signal?: AbortSignal) => studioRequest<StudioQueueList>("/processing-queue", { signal }),
  queuePackage: (id: string) =>
    studioRequest<StudioQueueEntry & { schedule?: StudioQueueSchedule | { state: string; error?: string } }>(
      `/packages/${encodeURIComponent(id)}/processing-queue`,
      { method: "POST" }
    ),
  unqueuePackage: (id: string) =>
    studioRequest<{ package_id: string; queued: false }>(`/packages/${encodeURIComponent(id)}/processing-queue`, {
      method: "DELETE",
    }),
  queueSchedule: (signal?: AbortSignal) => studioRequest<StudioQueueSchedule>("/processing-queue/schedule", { signal }),
  switchQueueSchedule: (enabled: boolean) =>
    studioRequest<StudioQueueSchedule>(`/processing-queue/schedule/${enabled ? "enable" : "disable"}`, {
      method: "POST",
    }),
  runQueueNow: () =>
    studioRequest<{ triggered: boolean; schedule: StudioQueueSchedule }>("/processing-queue/run-now", {
      method: "POST",
    }),
  /** List the authorized scan roots. */
  roots: (signal?: AbortSignal) => studioRequest<StudioScanRoot[]>("/scan-roots", { signal }),
  /** List one folder of a root, subfolders first. Read-only, one directory read. */
  fileBrowserRoots: (signal?: AbortSignal) => studioRequest<StudioScanRoot[]>("/file-browser/roots", { signal }),
  fileBrowserOpen: (root: string, path: string) =>
    "/api/studio/api/file-browser/open?" + new URLSearchParams({ root, path }),
  tree: (root: string, path: string, signal?: AbortSignal) =>
    studioRequest<StudioTreeListing>(
      `${root.startsWith("filestash:") ? "/file-browser/tree" : "/tree"}?${new URLSearchParams({ root, path })}`,
      { signal }
    ),
  /** Inspect one authorized vault file or archive without a discovered package. */
  vaultFileTree: (root: string, path: string, signal?: AbortSignal) =>
    studioRequest<StudioPackageTree>(`/vault/tree?${new URLSearchParams({ root, path })}`, { signal }),
  /** Preview an authorized vault file through the existing structured file handlers. */
  vaultPreview: (root: string, path: string, entry: string, page: number, signal?: AbortSignal) =>
    studioRequest<StudioTextPreview>(
      `/vault/preview?${new URLSearchParams({ root, path, entry, page: String(page) })}`,
      { signal }
    ),
  /** Detect on a folder of the vault mount (`POST /scans`). Writes candidate rows only. */
  scan: (request: StudioScanRequest) =>
    studioRequest<StudioScanResult>("/scans", {
      method: "POST",
      body: {
        root_id: request.rootId,
        subpath: request.subpath,
        provider: request.provider,
        inspect_zip: request.inspectZip,
        recursive: request.recursive,
      },
    }),
  /** List every cell a person created (none until one is created). Detector output is not listed. */
  containers: (signal?: AbortSignal) => studioRequest<StudioContainer[]>("/containers", { signal }),
  /** List the created containers with their package and file counts (the listing contract the Go engine reads). */
  containerListing: (signal?: AbortSignal) =>
    studioRequest<{ contract: string; containers: StudioListedContainer[]; next_cursor: string | null }>(
      "/listing/containers?limit=500",
      { signal }
    ),
  /** Read a cell with its packages and findings; 404 when it was removed. */
  containerView: (id: string, signal?: AbortSignal) =>
    studioRequest<StudioContainerView>(`/containers/${encodeURIComponent(id)}/view`, { signal }),
  /** One page of candidate packages (`GET /candidates/candidate_packages`), optionally of one candidate cell. Sources reads
   * candidates only this way, a page at a time and only when they are shown; the whole-table `GET /packages` read was 81 MB live. */
  candidatePackages: (
    options: StudioCandidateFilters & { after?: string; limit?: number; candidateContainerId?: string } = {},
    signal?: AbortSignal
  ) => {
    const query = new URLSearchParams({ limit: String(options.limit ?? 50) });
    if (options.after) query.set("after", options.after);
    if (options.candidateContainerId) query.set("candidate_container_id", options.candidateContainerId);
    if (options.provider) query.set("provider", options.provider);
    if (options.name) query.set("name", options.name);
    if (options.adoption && options.adoption !== "all") query.set("adoption", options.adoption);
    if (options.sort) query.set("sort", options.sort);
    if (options.group && options.group !== "none") query.set("group", options.group);
    return studioRequest<StudioCandidatePage>(`/candidates/candidate_packages?${query}`, { signal });
  },
  /** Start SMS Backup & Restore detection on one folder as a workflow (`POST /sms/sets/propose`). Writes candidate rows only;
   * the same folder gives the same workflow ID. Sources plan step 6, Claude Code · Opus 5.5 · 2026-11-21. */
  smsPropose: (rootId: string, folder: string) =>
    studioRequest<StudioDetectionRun>("/sms/sets/propose", { method: "POST", body: { root_id: rootId, folder } }),
  /** Read one SMS detection run (`GET /sms/sets/jobs/{id}`). */
  smsRun: (id: string, signal?: AbortSignal) =>
    studioRequest<StudioDetectionRun>(`/sms/sets/jobs/${encodeURIComponent(id)}`, { signal }),
  /** Start the candidate rescan workflow (`POST /candidates/rescan`): today's detectors over every stored candidate, replacing
   * candidate rows only (`apply` true). Created containers, adopted packages and source files are never touched. */
  rescan: () => studioRequest<StudioDetectionRun>("/candidates/rescan", { method: "POST", body: { apply: true } }),
  /** Read one rescan run (`GET /candidates/rescan/{workflow_id}`). */
  rescanRun: (id: string, signal?: AbortSignal) =>
    studioRequest<StudioDetectionRun>(`/candidates/rescan/${encodeURIComponent(id)}`, { signal }),
  /** List every unresolved finding. */
  findings: (signal?: AbortSignal) => studioRequest<StudioFinding[]>("/findings", { signal }),
  /** List the people and groups seen across every package. */
  roster: (signal?: AbortSignal) => studioRequest<StudioRosterEntry[]>("/roster", { signal }),
  /** Read one package; 404 when it was removed. */
  package: (id: string, signal?: AbortSignal) =>
    studioRequest<StudioPackage>(`/packages/${encodeURIComponent(id)}`, { signal }),
  /** List a package's member files for the file tree. Read-only. */
  packageTree: (id: string, signal?: AbortSignal, options: { archives?: boolean } = {}) =>
    studioRequest<StudioPackageTree>(
      `/packages/${encodeURIComponent(id)}/tree${options.archives ? "?archives=true" : ""}`,
      { signal }
    ),
  /** Read one page of a member file's text preview. `entry` names the ZIP entry when the file is inside an archive. */
  packagePreview: (id: string, path: string, entry = "", page = 1, signal?: AbortSignal) =>
    studioRequest<StudioTextPreview>(
      `/packages/${encodeURIComponent(id)}/preview?${new URLSearchParams({ path, entry, page: String(page) })}`,
      { signal }
    ),
  /** Fetch a member file's bytes for the preview pane (images, PDF, media). Errors carry the kit's detail (403/404/413). */
  packageRaw: async (id: string, path: string, entry = "", signal?: AbortSignal): Promise<Blob> => {
    const response = await fetch(studioPackageRawUrl(id, path, entry), { credentials: "same-origin", signal });
    if (!response.ok) {
      const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
      throw new StudioApiError(
        response.status,
        typeof body?.detail === "string" && body.detail
          ? body.detail
          : `Cell Studio request failed (${response.status})`
      );
    }
    return response.blob();
  },
};

/** The same-origin URL of a member file's raw bytes, for `<img>`, `<video>` and `<audio>` (range reads). */
export function studioPackageRawUrl(id: string, path: string, entry = ""): string {
  return `${STUDIO_API_BASE}/packages/${encodeURIComponent(id)}/raw?${new URLSearchParams({ path, entry })}`;
}

/** TanStack Query key root for every Cell Studio read; invalidating it refreshes the whole Intake mode. */
export const STUDIO_KEY = ["studio"] as const;
export const studioKeys = {
  processingQueue: () => [...STUDIO_KEY, "processing-queue"] as const,
  queueSchedule: () => [...STUDIO_KEY, "processing-queue", "schedule"] as const,
  roots: () => [...STUDIO_KEY, "roots"] as const,
  tree: (root: string, path: string) => [...STUDIO_KEY, "tree", root, path] as const,
  containers: () => [...STUDIO_KEY, "containers"] as const,
  listing: () => [...STUDIO_KEY, "container-listing"] as const,
  containerView: (id: string) => [...STUDIO_KEY, "container-view", id] as const,
  packages: () => [...STUDIO_KEY, "packages"] as const,
  candidates: (candidateContainerId = "") => [...STUDIO_KEY, "candidates", candidateContainerId] as const,
  findings: () => [...STUDIO_KEY, "findings"] as const,
  roster: () => [...STUDIO_KEY, "roster"] as const,
  package: (id: string) => [...STUDIO_KEY, "package", id] as const,
  packageTree: (id: string) => [...STUDIO_KEY, "package-tree", id] as const,
  packagePreview: (id: string, path: string, entry: string, page: number) =>
    [...STUDIO_KEY, "package-preview", id, path, entry, page] as const,
};

/** Cell Studio working tables whose changes make an open Intake view stale. Occurrences and edges are left out: a scan
 * writes thousands of them, and the cell, package and finding rows written with them already carry the change. */
export const STUDIO_LIVE_TABLES: ReadonlySet<string> = new Set(["cs_container", "cs_package", "cs_finding"]);

/** One change pushed by `/api/live` (plan D10): `{source, table, action, id, record, at}`. */
export interface StudioLiveEvent {
  source?: string;
  table?: string;
  action?: string;
  id?: string;
  record?: Record<string, unknown>;
  [key: string]: unknown;
}

/** Mark Cell Studio reads stale after a pushed change so open views refetch without a reload.
 * Inputs: the shared query client and one live event. Output: whether the event touched Cell Studio. Effects: invalidates the
 * cell list, package list and findings; a cell or package change also invalidates that cell's view. Folder listings
 * are left alone: they are the vault, not the working tables. Choose it as the live channel's Intake handler.
 */
export function applyStudioLiveEvent(client: Pick<QueryClient, "invalidateQueries">, event: StudioLiveEvent): boolean {
  if (!event || typeof event.table !== "string" || !STUDIO_LIVE_TABLES.has(event.table)) return false;
  for (const key of [
    studioKeys.containers(),
    studioKeys.listing(),
    studioKeys.packages(),
    [...STUDIO_KEY, "candidates"],
    studioKeys.findings(),
    studioKeys.roster(),
  ])
    void client.invalidateQueries({ queryKey: key });
  if (event.table === "cs_package") void client.invalidateQueries({ queryKey: [...STUDIO_KEY, "package"] });
  const record = event.record ?? {};
  const containerId =
    typeof record.container_id === "string"
      ? record.container_id
      : event.table === "cs_container" && typeof record.unit_id === "string"
        ? record.unit_id
        : "";
  if (containerId) void client.invalidateQueries({ queryKey: studioKeys.containerView(containerId) });
  else void client.invalidateQueries({ queryKey: [...STUDIO_KEY, "container-view"] });
  return true;
}
