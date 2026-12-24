/** Pure message workspace identity and presentation helpers. No network or source mutation. */
import { addDays, easternMidnightUtc } from "./geo/geo-scope";
import type { Message } from "@/lib/message-workspace-data";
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
  mode: "standard" | "fuzzy";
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
  contact: "",
  platform: "",
  device: "",
  direction: "",
};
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
export function selectedGroups(selected: Selection) {
  const groups = new Map<string, string[]>();
  for (const { table, id } of selected.values()) {
    const group = groups.get(table) ?? [];
    group.push(id); // Selection identity already guarantees uniqueness.
    groups.set(table, group);
  }
  return [...groups].map(([table, ids]) => ({ table, ids }));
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
        (value): value is string =>
          typeof value === "string" && !!value && !/^(person|identifier|thread|message):/.test(value)
      )
    ),
  ].join(", ");
}
export function easternDateBoundary(day: string, exclusiveEnd = false): string | undefined {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !Number.isFinite(Date.parse(day + "T00:00:00Z"))) return;
  return easternMidnightUtc(exclusiveEnd ? addDays(day, 1) : day);
}
export function pageOffset(page: number, total: number | undefined, size = WINDOW_SIZE) {
  const maxPage = total === undefined ? Number.MAX_SAFE_INTEGER : Math.max(0, Math.ceil(total / size) - 1);
  return Math.min(Math.max(0, Math.trunc(page)), maxPage) * size;
}
