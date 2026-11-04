import type { PackageTree, TextPreview, ContainerUnit, ContainerView, ScanResult, TreeListing, Finding, OutboxItem, PackageUnit, RosterEntry, ScanRoot, Settings } from './types'

import { apiFetch } from './transport'

export class ApiError extends Error {
  constructor(readonly status: number, detail: string) { super(detail); this.name = 'ApiError' }
}
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await apiFetch('/api' + path, { ...options, headers: { 'Content-Type': 'application/json', ...options?.headers } })
  if (!res.ok) {
    const result = await res.json().catch(() => ({})) as { detail?: string }
    throw new ApiError(res.status, result.detail || `Request failed (${res.status})`)
  }
  return await res.json() as T
}
export const api = {
  settings: () => request<Settings>('/settings'),
  containers: () => request<ContainerUnit[]>('/containers'),
  packages: (containerId?: string) => request<PackageUnit[]>('/packages' + (containerId ? `?container_id=${encodeURIComponent(containerId)}` : '')),
  containerView: (id: string) => request<ContainerView>(`/containers/${encodeURIComponent(id)}/view`),
  roster: () => request<RosterEntry[]>('/roster'),
  findings: () => request<Finding[]>('/findings'),
  roots: () => request<ScanRoot[]>('/scan-roots'),
  tree: (root: string, path: string) => request<TreeListing>(`/tree?root=${encodeURIComponent(root)}&path=${encodeURIComponent(path)}`),
  superindex: () => request<{configured: boolean; prefixes: Record<string,string>}>('/superindex'),
  reassemble: (root_id: string, subpath: string, provider: string) => request<ScanResult>('/reassemble', { method: 'POST', body: JSON.stringify({root_id,subpath,provider}) }),
  scan: (root_id: string, subpath: string, provider: string, inspect_zip: boolean, recursive = true) => request<ScanResult>('/scans', { method: 'POST', body: JSON.stringify({root_id,subpath,provider,inspect_zip,recursive}) }),
  triage: (package_ids: string[], action: PackageUnit['selection']) => request<{changed_count: number}>('/triage', { method: 'POST', body: JSON.stringify({package_ids,action,actor:'container-studio-ui'}) }),
  outbox: () => request<OutboxItem[]>('/platform/outbox'),
  stage: (id: string) => request<{outbox_id:string;state:string;idempotent:boolean}>(`/platform/stage/${encodeURIComponent(id)}`, { method:'POST' }),
  bundle: (id: string) => request<Record<string,unknown>>(`/units/${encodeURIComponent(id)}/bundle?kept_only=true`),
  package: (id: string) => request<PackageUnit>(`/packages/${encodeURIComponent(id)}`),
  packageTree: (id: string) => request<PackageTree>(`/packages/${encodeURIComponent(id)}/tree`),
  packagePreview: (id: string, path: string, entry: string, page: number) =>
    request<TextPreview>(`/packages/${encodeURIComponent(id)}/preview?${fileQuery(path, entry)}&page=${page}`),
  /** Fetch a package file's bytes for the preview pane (images, PDF, media); errors carry the API detail (403/404/413). */
  packageRaw: async (id: string, path: string, entry: string): Promise<Blob> => {
    const res = await apiFetch(packageRawUrl(id, path, entry))
    if (!res.ok) {
      const result = await res.json().catch(() => ({})) as { detail?: string }
      throw new ApiError(res.status, result.detail || `Request failed (${res.status})`)
    }
    return await res.blob()
  },
  manifest: (id: string) => request<Record<string,unknown>>(`/packages/${encodeURIComponent(id)}/manifest`)
}

function fileQuery(path: string, entry: string): string {
  return `path=${encodeURIComponent(path)}&entry=${encodeURIComponent(entry)}`
}
/** The HTTP URL of a package file's raw bytes (browser mode can hand it straight to <video>/<audio> for range reads). */
export function packageRawUrl(id: string, path: string, entry: string): string {
  return `/api/packages/${encodeURIComponent(id)}/raw?${fileQuery(path, entry)}`
}
