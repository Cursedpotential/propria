import type { ImportedMessage } from "@/lib/imported-client";

/** Query pages belong to one thread; retain the original API record and its attribution.
 * Older pages precede newer pages. Duplicate IDs retain the most recent page's record.
 */
export function mergeMessagePages(pages: readonly { items: ImportedMessage[] }[]): ImportedMessage[] {
  const records = new Map<string, ImportedMessage>();
  for (const page of [...pages].reverse()) {
    for (const message of page.items) records.set(message.id, message);
  }
  return [...records.values()];
}

/** Only complete table-qualified identities can enter the platform export API.
 * Imported PG UUIDs do not prove a corresponding raw-table identity.
 */
export function groupExportIds(ids: readonly string[]): { table: string; ids: string[] }[] {
  const groups = new Map<string, string[]>();
  for (const id of ids) {
    const separator = id.indexOf(":");
    if (separator <= 0 || separator === id.length - 1) {
      throw new Error("This imported record does not expose a raw message-table ID. Select the original row in Message tables to export it.");
    }
    const table = id.slice(0, separator);
    const group = groups.get(table) ?? [];
    if (!group.includes(id)) group.push(id);
    groups.set(table, group);
  }
  return [...groups].map(([table, ids]) => ({ table, ids }));
}
