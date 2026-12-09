import { createCollection, localOnlyCollectionOptions } from "@tanstack/react-db";
import type { Entry, Relationship } from "./model";

// These collections mirror the active graph returned by the owner-scoped MCP tools.
// Think remains the write authority, and the browser keeps no persistent copy.
export const entries = createCollection(localOnlyCollectionOptions<Entry>({ getKey: (entry) => entry.id }));
export const relationships = createCollection(localOnlyCollectionOptions<Relationship>({ getKey: (edge) => edge.id }));

export function replaceGraph(rows: Entry[], edges: Relationship[]) {
  const entryKeys = Array.from(entries.keys());
  const edgeKeys = Array.from(relationships.keys());
  if (edgeKeys.length) relationships.delete(edgeKeys);
  if (entryKeys.length) entries.delete(entryKeys);
  if (rows.length) entries.insert(rows);
  if (edges.length) relationships.insert(edges);
}

export function attachEntry(entry: Entry, edges: Relationship[]) {
  if (!entries.has(entry.id)) entries.insert(entry);
  const newEdges = edges.filter((edge) => !relationships.has(edge.id));
  if (newEdges.length) relationships.insert(newEdges);
}

export function mergeGraphPage(rows: Entry[], edges: Relationship[]) {
  const newEntries = rows.filter((entry) => !entries.has(entry.id));
  const newEdges = edges.filter((edge) => !relationships.has(edge.id));
  if (newEntries.length) entries.insert(newEntries);
  if (newEdges.length) relationships.insert(newEdges);
}
