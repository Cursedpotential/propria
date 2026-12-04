/*
 * Copyright (C) 2017-2019 Dremio Corporation
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 *
 * Modified for the Propria Workbench (plain objects instead of Immutable, no redux store). Derived from
 * dremio/dremio-oss dac/ui/src/components/Tree/resourceTreeUtils.ts and dac/ui/src/constants/Constants.js
 * (see UPSTREAM.json).
 */

/** The shape of a resource-tree node the Dremio components consume (`TreeNode` in ResourceTree.types.ts). */
export interface DremioNode {
  id: string;
  name: string;
  type: DremioNodeType;
  fullPath: string[];
  /** Loaded children; undefined until the node is first expanded (lazy load). */
  resources?: DremioNode[];
  /** Label pills shown beside the name (the adapter fills these from container/package marks). */
  tags?: string[];
  /** `good`, `bad` or `degraded`; drives the source status icon. */
  state?: { status: string };
  /** Workbench extensions carried through unchanged by the Dremio components. */
  meta?: Record<string, unknown>;
}

/** Entity types, as in Dremio's `ENTITY_TYPES`/`DATASET_ENTITY_TYPES`. ARCHIVE is a Propria addition for zip/tar.gz entries. */
export type DremioNodeType =
  | "HOME"
  | "SPACE"
  | "SOURCE"
  | "FOLDER"
  | "FILE"
  | "ARCHIVE"
  | "VIRTUAL_DATASET"
  | "PHYSICAL_DATASET"
  | "PHYSICAL_DATASET_SOURCE_FILE"
  | "PHYSICAL_DATASET_SOURCE_FOLDER"
  | "OTHERS";

/** Types whose nodes can be expanded (Dremio `CONTAINER_ENTITY_TYPES`). */
export const CONTAINER_ENTITY_TYPES: ReadonlySet<string> = new Set(["HOME", "FOLDER", "SPACE", "SOURCE"]);
/** Types that are datasets (Dremio `DATASET_ENTITY_TYPES`, reduced to the types the adapter emits). */
export const DATASET_ENTITY_TYPES: ReadonlySet<string> = new Set([
  "PHYSICAL_DATASET",
  "PHYSICAL_DATASET_SOURCE_FILE",
  "VIRTUAL_DATASET",
  "PHYSICAL_DATASET_SOURCE_FOLDER",
  "OTHERS",
]);

export interface SortOption {
  category: string;
  dir: "asc" | "desc";
  compare: (a: { name: string }, b: { name: string }) => number;
}

/** Compare two nodes by lower-cased name in the given direction (Dremio `sortByName`). */
export function sortByName(direction: "asc" | "desc") {
  return (a: { name: string }, b: { name: string }): number => {
    const left = a.name.toLowerCase();
    const right = b.name.toLowerCase();
    if (left < right) return direction === "asc" ? -1 : 1;
    if (left > right) return direction === "asc" ? 1 : -1;
    return 0;
  };
}

/** The sort menu the tree heading offers (Dremio `RESOURCE_LIST_SORT_MENU`: Name desc, then Name asc as the default). */
export const RESOURCE_LIST_SORT_MENU: SortOption[] = [
  { category: "Name", dir: "desc", compare: sortByName("desc") },
  { category: "Name", dir: "asc", compare: sortByName("asc") },
];

/** True when a node can be expanded; the expression is `ResourceTree.isNodeExpandable`.
 * Dremio expands datasets to show their columns; a package's members are shown in its details panel, so the Workbench
 * calls this with `stopAtDatasets = true` (Dremio's own `stopAtDatasets` prop) and datasets stay leaves.
 */
export function isNodeExpandable(node: Pick<DremioNode, "type">, stopAtDatasets = false): boolean {
  return CONTAINER_ENTITY_TYPES.has(node.type) || (DATASET_ENTITY_TYPES.has(node.type) && !stopAtDatasets);
}

/** Merge a newly loaded page of children into the ones already held, unique by id (or name), sorted by name.
 * Inputs: current and incoming children. Output: the merged list. Mirrors `resourceTreeNodeDecorator`, which merges
 * and `uniqBy(entry.id || entry.name)`-sorts so a second page or a refresh never duplicates rows.
 */
export function mergeResources(current: DremioNode[] | undefined, incoming: DremioNode[]): DremioNode[] {
  const byKey = new Map<string, DremioNode>();
  for (const node of [...(current ?? []), ...incoming]) byKey.set(node.id || node.name, node);
  return [...byKey.values()].sort((a, b) => a.name.localeCompare(b.name));
}

/** Put a HOME node first, as the tree does (Dremio sorts HOME to the top before the other roots). */
export function homeFirst<T extends { type: string }>(nodes: T[]): [T | undefined, T[]] {
  const home = nodes[0]?.type === "HOME" ? nodes[0] : undefined;
  return [home, home ? nodes.slice(1) : nodes.slice()];
}

/** Id a node carries when it appears in two places, e.g. under a starred and an all tab (Dremio `getNodeBranchId`). */
export function getNodeBranchId(node: { id: string; branchId?: string | number }): string {
  return `${node.id}-${node.branchId}`;
}

/** Render a node's full path as one copyable string (`root/segment/segment`). */
export function fullPathText(fullPath: string[]): string {
  return fullPath.join("/");
}
