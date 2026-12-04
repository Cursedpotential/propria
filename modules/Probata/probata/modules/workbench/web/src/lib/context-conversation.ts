/** Select a native conversation without changing retained rows, roles or source coordinates. */
import type { ContextRecord, NativeFields } from "./context-reader-client";

export function matchesContextConversation(record: ContextRecord, conversationId?: string): boolean {
  if (!conversationId) return true;
  const fields = record.native.fields;
  const metadata = record.locator.native_metadata;
  const id = fields && typeof fields === "object" ? (fields as NativeFields).conversation_id : undefined;
  const fallback = metadata && typeof metadata === "object" ? (metadata as NativeFields).conversation_id : undefined;
  return (id ?? fallback) === conversationId;
}

/** Read native parent/children order while retaining envelopes, orphan nodes, cycles and duplicate observations. */
export function orderedContextConversation(records: ContextRecord[], conversationId?: string): ContextRecord[] {
  if (!conversationId) return records;
  const metadata = (row: ContextRecord) => (row.locator.native_metadata ?? {}) as NativeFields;
  const first = records.find((row) => matchesContextConversation(row, conversationId));
  const index = first ? metadata(first).conversation_index : undefined;
  const selected = records.filter(
    (row) =>
      matchesContextConversation(row, conversationId) ||
      (index !== undefined && metadata(row).conversation_index === index)
  );
  const nodes = new Map<string, { row: ContextRecord; parent?: string; children: string[] }>();
  for (const row of selected) {
    const meta = metadata(row),
      native = (meta.source_row ?? {}) as NativeFields;
    const key = meta.mapping_key;
    if (typeof key !== "string" || nodes.has(key)) continue;
    nodes.set(key, {
      row,
      parent: typeof native.parent === "string" ? native.parent : undefined,
      children: Array.isArray(native.children)
        ? native.children.filter((child): child is string => typeof child === "string")
        : [],
    });
  }
  const fallback = new Map<string, string[]>();
  for (const [key, node] of nodes)
    if (node.parent) fallback.set(node.parent, [...(fallback.get(node.parent) ?? []), key]);
  const result: ContextRecord[] = [],
    rows = new Set<ContextRecord>(),
    visited = new Set<string>();
  const add = (row: ContextRecord) => {
    if (!rows.has(row)) {
      rows.add(row);
      result.push(row);
    }
  };
  for (const row of selected) if (typeof metadata(row).mapping_key !== "string") add(row);
  const walk = (root: string) => {
    const pending = [root];
    while (pending.length) {
      const key = pending.pop()!;
      if (visited.has(key)) continue;
      visited.add(key);
      const node = nodes.get(key);
      if (!node) continue;
      add(node.row);
      const children = [
        ...node.children,
        ...(fallback.get(key) ?? []).filter((child) => !node.children.includes(child)),
      ];
      for (let i = children.length - 1; i >= 0; i--) if (nodes.has(children[i])) pending.push(children[i]);
    }
  };
  for (const [key, node] of nodes) if (!node.parent || !nodes.has(node.parent)) walk(key);
  for (const key of nodes.keys()) walk(key);
  for (const row of selected) add(row);
  return result;
}
