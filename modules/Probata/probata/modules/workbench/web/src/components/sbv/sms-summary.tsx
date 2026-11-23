/** What an SMS backup holds, read by the SBV parser before anything is approved: counts, people and dates, and the first
 * page of messages. Matt, 2026-11-23 07:21 EST: "I need to be able to see like the metadata ... It was supposed to read the
 * file and then show me, let me see the file"; 08:22: SBV should be the preview engine and load one page, not 1.5 GB.
 * Inputs: the package's `sms_summaries` (GET /api/studio/api/packages/{id}). Output: a summary card and the SBV first-page
 * preview. Effects: GET reads and the bounded Go read-preview only. Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useQuery } from "@tanstack/react-query";
import { SourceMessagePreview } from "@/components/sbv/source-message-preview";
import { listProfferSources } from "@/lib/api-client";
import { STUDIO_API_BASE } from "@/lib/studio-client";
import type { PreviewSelection } from "@/lib/source-message-preview-client";

export interface SmsPerson { identity: string; contact_names: string[]; records: number; sent: number; received: number; calls: number }
export interface SmsSummary {
  path: string;
  source: { source_ref: string; provider_version_id: string | null; etag: string; byte_length: number };
  summary: {
    format: string; root: string; backup_date: string | null; declared_count: number | null; records_seen: number; rejected: number;
    kinds: { sms: number; mms: number; call: number }; first_at: string | null; last_at: string | null;
    people: SmsPerson[]; people_total: number; people_overflow: number; untracked_records: number; bytes_read: number; parser_id: string;
  };
}

/** The package's SBV summaries; empty for packages that are not SMS backups. */
export function usePackageSmsSummaries(packageId: string) {
  return useQuery({
    queryKey: ["studio", "package-sms", packageId],
    queryFn: async ({ signal }) => {
      const response = await fetch(`${STUDIO_API_BASE}/packages/${encodeURIComponent(packageId)}`, { headers: { Accept: "application/json" }, credentials: "same-origin", signal });
      if (!response.ok) throw new Error(`Couldn't read the package (${response.status})`);
      const body = await response.json() as { sms_summaries?: SmsSummary[] } | { packages?: Array<{ sms_summaries?: SmsSummary[] }> };
      return ("sms_summaries" in body ? body.sms_summaries : (body as { packages?: Array<{ sms_summaries?: SmsSummary[] }> }).packages?.[0]?.sms_summaries) ?? [];
    },
    enabled: !!packageId, retry: false, staleTime: 60_000,
  });
}

const n = (value: number) => value.toLocaleString();

const month = (value: string | null) => value ? new Date(value).toLocaleDateString(undefined, { year: "numeric", month: "short" }) : "unknown";

/** One plain line: messages, calls, people and the date range; then the names; then whose phone it is (Matt 2026-11-23 17:14). */
export function SmsLine({ item }: { item: SmsSummary }) {
  const s = item.summary;
  const device = (s as SmsSummary["summary"] & { device?: { number?: string | null; holder?: string | null } }).device;
  const names = s.people.map(person => person.contact_names[0] || person.identity);
  const mismatch = s.declared_count !== null && s.declared_count !== s.records_seen;
  return <div className="pk-smsline">
    <p><strong>{n(s.kinds.sms + s.kinds.mms)} messages</strong>{s.kinds.call ? ` · ${n(s.kinds.call)} calls` : ""} · {n(s.people_total)} people · {month(s.first_at)} – {month(s.last_at)}</p>
    {/* STUB: whose phone this is waits on the backend's device field on sms_summaries (asked 2026-11-23 17:14). */}
    <p className="pk-muted">{device?.holder || device?.number ? `From ${device.holder ?? "the phone"}${device.number ? ` (${device.number})` : ""}` : "Whose phone this is isn't worked out yet."}</p>
    <p className="pk-names">{names.join(", ")}{s.people_overflow > 0 ? `, and ${n(s.people_overflow)} more` : ""}</p>
    {mismatch && <p className="pk-bad" role="alert">The file says {n(s.declared_count!)} records; {n(s.records_seen)} were read.</p>}
    {s.rejected > 0 && <p className="pk-bad" role="alert">{n(s.rejected)} records couldn't be read.</p>}
  </div>;
}

/** Resolve the summary's exact B2 version to a read-preview root and key, the same way the Context reader does. */
function usePreviewSelection(source: SmsSummary["source"]) {
  return useQuery({
    queryKey: ["sms-preview-root", source.source_ref, source.etag],
    queryFn: async ({ signal }): Promise<PreviewSelection> => {
      const listing = await listProfferSources({ mode: "LIVE", pageSize: 1, signal });
      const root = listing.available_roots.filter(candidate => source.source_ref.startsWith(candidate.root_ref))
        .sort((a, b) => b.root_ref.length - a.root_ref.length)[0];
      const encoded = root && source.source_ref.slice(root.root_ref.length);
      if (!root || !encoded) throw new Error("This file is outside the readable storage roots.");
      return { root_id: root.root_id, key: decodeURIComponent(encoded), source_ref: source.source_ref, etag: source.etag,
        byte_length: source.byte_length, provider_version_id: source.provider_version_id ?? undefined };
    },
    retry: false, staleTime: 300_000,
  });
}

/** The first page of messages through the SBV read-preview (first page only; it never loads the whole file). */
export function SmsFirstPage({ item }: { item: SmsSummary }) {
  const selection = usePreviewSelection(item.source);
  if (selection.isPending) return <p className="pk-muted" role="status">Opening the first page…</p>;
  if (selection.isError) return <p className="pk-bad" role="alert">Couldn't open the preview: {selection.error.message}</p>;
  return <SourceMessagePreview selection={selection.data} />;
}
