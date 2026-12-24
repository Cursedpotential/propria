/** Pure message workspace identity and presentation helpers. No network or source mutation. */
import { addDays, easternMidnightUtc } from "./geo/geo-scope";
import type { Message, MessageSearchBackend, MessageSearchMode } from "@/lib/message-workspace-data";
import { formatContactDisplay, phonePlatform, usPhoneDisplay } from "@/lib/message-phone-display";
export { formatContactDisplay, phonePlatform, usPhoneDisplay } from "@/lib/message-phone-display";
export type {
  Message,
  MessageTable,
  MessageAttachment as Attachment,
  MessageConversation as Conversation,
} from "@/lib/message-workspace-data";
export type Filter = {
  q: string;
  from: string;
  to: string;
  mode: MessageSearchMode;
  order: "chronological" | "relevance";
  contact: string;
  platform: string;
  device: string;
  direction: string;
};
export const EMPTY_FILTER: Filter = {
  q: "",
  from: "",
  to: "",
  mode: "standard",
  order: "chronological",
  contact: "",
  platform: "",
  device: "",
  direction: "",
};
export function parseSearchMode(value: string | null | undefined): MessageSearchMode {
  return value === "literal" || value === "fuzzy" ? value : "standard";
}
export function wantsRelevance(filter: Pick<Filter, "q" | "mode" | "order">): boolean {
  return !!filter.q.trim() && filter.mode === "standard" && filter.order === "relevance";
}
export function messageSearchSort(
  filter: Pick<Filter, "q" | "mode" | "order">,
  backend: MessageSearchBackend | undefined,
  chronological: "asc" | "desc"
): "asc" | "desc" | "relevance" {
  return wantsRelevance(filter) && backend === "bm25" ? "relevance" : chronological;
}
export function messageSearchLabel(backend: MessageSearchBackend | undefined, ranked: boolean): string {
  switch (backend) {
    case "bm25":
      return ranked ? "BM25 relevance" : "BM25 chronological";
    case "literal_fallback":
      return "Literal fallback (full-text index not ready)";
    case "literal":
      return "Literal text match";
    case "fuzzy":
      return "Typo-tolerant text (native scan)";
    case "fuzzy_indexed":
      return "Typo-tolerant text (indexed match)";
    default:
      return "";
  }
}
export const WINDOW_SIZE = 200;
export type Selection = ReadonlyMap<string, { table: string; id: string }>;
export function rowKey(table: string, id: string) {
  return JSON.stringify([table, id]);
}
export function selectRows(previous: Selection, table: string, ids: readonly string[], checked: boolean): Selection {
  const next = new Map(previous);
  for (const id of ids) {
    const key = rowKey(table, id);
    if (checked) next.set(key, { table, id });
    else next.delete(key);
  }
  return next;
}
export function loadedSelectionState(
  selected: Selection,
  table: string,
  ids: readonly string[]
): boolean | "indeterminate" {
  const count = ids.filter((id) => selected.has(rowKey(table, id))).length;
  return count === 0 ? false : count === ids.length ? true : "indeterminate";
}
export function selectedGroups(selected: Selection) {
  const groups = new Map<string, string[]>();
  for (const { table, id } of selected.values()) {
    const group = groups.get(table) ?? [];
    group.push(id); // Selection identity already guarantees uniqueness.
    groups.set(table, group);
  }
  return [...groups].map(([table, ids]) => ({ table, ids }));
}
// IDs remain part of row identity and source provenance, never an on-screen contact label.
export function contactLabel(...candidates: (string | null | undefined)[]): string {
  return (
    candidates.find((value) => typeof value === "string" && value.trim() && !isInternalIdentifier(value))?.trim() || ""
  );
}
function isInternalIdentifier(value: string) {
  return (
    /^(?:person|identifier|thread|message):/i.test(value.trim()) ||
    /^(?:urn:uuid:)?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value.trim())
  );
}
export function contactNumbers(row: Message): string {
  // A canonical graph reference is not the source's phone number/handle.
  const sourceValues = [
    row.sender_number,
    row.counterpart,
    ...(row.addresses ?? []).map((value) => (typeof value === "string" ? value : value.normalized_value)),
  ];
  return [
    ...new Set(
      sourceValues.filter(
        (value): value is string => typeof value === "string" && !!value && !isInternalIdentifier(value)
      )
    ),
  ].join(", ");
}
export function displayContactNumbers(row: Message): string {
  const context = phonePlatform(row.platform, row.kind, row.table);
  const canonical = (row.addresses ?? []).map((value) =>
    formatContactDisplay(typeof value === "string" ? value : (value.normalized_value ?? ""), context)
  );
  // Explicit source-proven dial aliases keep the raw original in provenance, and display the canonical peer.
  const sourceValues =
    row.original_address && canonical.some(Boolean)
      ? canonical
      : [
          row.sender_number ? usPhoneDisplay(row.sender_number, context) : "",
          row.counterpart ? formatContactDisplay(row.counterpart, context) : "",
          ...canonical,
        ];
  return [...new Set(sourceValues.filter((value) => !!value && !isInternalIdentifier(value)))].join(", ");
}
export function messageContactLabel(row: Message): string {
  return formatContactDisplay(
    contactLabel(
      row.annotation?.display_name,
      row.annotation?.contact_name,
      row.contact_name,
      row.original_address ? undefined : row.sender,
      displayContactNumbers(row)
    ) || "Unknown contact",
    phonePlatform(row.platform, row.kind, row.table)
  );
}
export function messageDirection(direction?: string | null): "incoming" | "outgoing" | "unknown" {
  switch (direction?.toLowerCase()) {
    case "received":
    case "incoming":
    case "in":
      return "incoming";
    case "sent":
    case "outgoing":
    case "out":
      return "outgoing";
    default:
      return "unknown";
  }
}
export function easternDateBoundary(day: string, exclusiveEnd = false): string | undefined {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !Number.isFinite(Date.parse(day + "T00:00:00Z"))) return;
  return easternMidnightUtc(exclusiveEnd ? addDays(day, 1) : day);
}
export function pageOffset(page: number, total: number | undefined, size = WINDOW_SIZE) {
  const maxPage = total === undefined ? Number.MAX_SAFE_INTEGER : Math.max(0, Math.ceil(total / size) - 1);
  return Math.min(Math.max(0, Math.trunc(page)), maxPage) * size;
}

/** Only the visible and immediately adjacent bounded windows stay active. */
export function windowOffsets(start: number, end: number, total: number, size = WINDOW_SIZE): number[] {
  if (total <= 0) return [];
  const first = Math.floor(Math.min(total - 1, Math.max(0, start)) / size) * size;
  const last = Math.floor(Math.min(total - 1, Math.max(start, end, 0)) / size) * size;
  const offsets: number[] = [];
  for (let offset = Math.max(0, first - size); offset <= Math.min(total - 1, last + size); offset += size)
    offsets.push(offset);
  return offsets;
}

/** Convert an entered Eastern calendar date/time to its UTC query boundary. */
export function easternDateTime(day: string, clock: string): string | undefined {
  if (!easternDateBoundary(day) || !/^\d{2}:\d{2}$/.test(clock)) return;
  const nominal = Date.parse(`${day}T${clock}:00Z`);
  if (!Number.isFinite(nominal)) return;
  const format = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", timeZoneName: "shortOffset" });
  let instant = nominal + 5 * 3600_000;
  for (let attempt = 0; attempt < 2; attempt++) {
    const label = format.formatToParts(instant).find((part) => part.type === "timeZoneName")?.value;
    const hours = Number(label?.replace("GMT", ""));
    if (!Number.isFinite(hours)) return;
    instant = nominal - hours * 3600_000;
  }
  return new Date(instant).toISOString();
}

/** Retain server response ordinal, independent of reactive collection iteration order. */
export function indexMessageWindows(windows: readonly { offset: number; items: readonly Message[] | undefined }[]) {
  const positions = new Map<string, number>();
  const rows: Message[] = [];
  for (const { offset, items } of windows) {
    items?.forEach((row, index) => {
      if (!positions.has(row.id)) {
        positions.set(row.id, offset + index);
        rows.push(row);
      }
    });
  }
  return { rows, positions };
}
export function reindexRows<T>(rows: readonly T[], positions: ReadonlyMap<string, number>, key: (row: T) => string) {
  const result = new Map<number, T>();
  for (const row of rows) {
    const index = positions.get(key(row));
    if (index !== undefined) result.set(index, row);
  }
  return result;
}
