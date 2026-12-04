// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
export interface WorkspaceDb {
  mode: "embedded" | "hosted";
  engine: string;
  persistence: string;
  namespace: string;
  database: string;
  endpoint: string;
  tls: boolean;
  switching: string;
  source_files_writable: boolean;
  unit_contract: string;
}
export interface Settings {
  database: WorkspaceDb;
  available: boolean;
  security: Record<string, unknown>;
}
export interface ContainerUnit {
  unit_id: string;
  container_id: string;
  provider: string;
  export_key: string;
  account_id: string | null;
  confidence: string;
  member_count: number;
  indexed_at: string;
  source_label: string;
  payload: {
    archives: string[];
    members: string[];
    extracted_roots: string[];
    completeness: string;
    evidence: Array<Record<string, unknown>>;
    [key: string]: unknown;
  };
}
export interface PackageUnit {
  unit_id: string;
  container_id: string;
  group_key: string;
  kind: string;
  selection: "keep" | "exclude" | "review" | "priority" | "pending";
  representation: string;
  confidence: string;
  member_count: number;
  message_count: number;
  indexed_at: string;
  payload: {
    id: string;
    members: Array<{ path: string; role: string; uri: string; record_pointer?: string | null }>;
    identity: Record<string, unknown>;
    stats: Record<string, unknown>;
    unresolved: Array<Record<string, unknown>>;
    [key: string]: unknown;
  };
}
export interface RosterEntry {
  group_key: string;
  packages: number;
  containers: number;
  representations: string[];
  message_records_observed: number;
  selection: string[];
}
export interface Finding {
  unit_id: string;
  code: string;
  container_id?: string;
  payload: Record<string, unknown>;
}
export interface ScanRoot {
  id: string;
  name: string;
  exists: boolean;
}
export interface ContainerView {
  container: ContainerUnit;
  packages: PackageUnit[];
  findings: Finding[];
  merged_from?: string | null;
}
export interface ScanFinding {
  code: string;
  count?: number;
  paths?: string[];
  [key: string]: unknown;
}
/** What a scan Matt started suggested: candidates only, never containers (owner, 2026-11-11). */
export interface ScanResult {
  candidate_containers: number;
  candidate_packages: number;
  unresolved: number;
  source_label: string;
  candidate_container_ids: string[];
  scope_findings: ScanFinding[];
  stats?: Record<string, unknown>;
}
export interface TreeEntry {
  name: string;
  path: string;
  kind: "dir" | "file";
  size: number | null;
}
export interface TreeListing {
  root: string;
  path: string;
  entries: TreeEntry[];
  truncated: boolean;
  count: number;
}
export type PreviewKind = "text" | "html" | "image" | "pdf" | "audio" | "video" | "archive" | "other";
/** One file of a package as it sits in its cell; ZIP entries carry ``entry`` and path '<archive>/<entry>'. */
export interface PackageFile {
  path: string;
  member: string;
  entry: string;
  kind: PreviewKind;
  size: number | null;
  version: string | null;
}
export interface PackageTree {
  entries: PackageFile[];
  truncated: boolean;
  unreadable: Array<{ member: string; detail: string }>;
}
export interface TextPreview {
  kind: PreviewKind;
  text: string;
  page: number;
  pages: number;
  size: number;
  name?: string;
}
