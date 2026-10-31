import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { readIntakeTree, type IntakeRoot } from "@/lib/intake-client";
import { S } from "./intake-strings";
import { entryToNode, rootToNode } from "@/donors/dremio/adapter";
import { mergeResources, type DremioNode } from "@/donors/dremio/resource-tree-utils";
import type { LoadingItem, PageItem } from "@/donors/dremio/tree-node";

interface TreeState {
  expanded: Set<string>;
  children: Record<string, DremioNode[]>;
  cursors: Record<string, string | null>;
  loading: Record<string, LoadingItem>;
  paging: Record<string, PageItem>;
}

/** Own the lazy-loaded browse tree: which nodes are expanded, their loaded children, paging cursors and per-node load status.
 * Inputs: the roots from `/api/intake/roots`. Output: the tree with children attached, an id index, and `toggle`, `loadMore`, `retry`, `refresh`, `expandPath`.
 * Effects: GET `/api/intake/tree` per expanded folder, aborting in-flight reads on unmount. It fills the role of Dremio's `ResourceTreeController` and
 * the `loadingItems` redux state, with a React reducer instead of redux. Choose it once per Source Package card.
 */
export function useIntakeTree(roots: IntakeRoot[] | undefined) {
  const [state, setState] = useState<TreeState>({ expanded: new Set(), children: {}, cursors: {}, loading: {}, paging: {} });
  const rootsById = useMemo(() => new Map((roots ?? []).map((root) => [root.id, root])), [roots]);
  const aborts = useRef(new Map<string, AbortController>());
  const stateRef = useRef(state);
  useEffect(() => { stateRef.current = state; });
  const nodeIndex = useRef(new Map<string, DremioNode>());

  useEffect(() => { const controllers = aborts.current; return () => { for (const controller of controllers.values()) controller.abort(); }; }, []);

  /** Read one page of a node's children and merge it (or replace, on first page) into state. */
  const load = useCallback(async (node: DremioNode, cursor: string | undefined, replace: boolean) => {
    const meta = node.meta ?? {};
    const root = rootsById.get(String(meta.root));
    if (!root) return;
    aborts.current.get(node.id)?.abort();
    const controller = new AbortController();
    aborts.current.set(node.id, controller);
    setState((previous) => ({
      ...previous,
      loading: { ...previous.loading, [node.id]: { isInProgress: true } },
      paging: cursor ? { ...previous.paging, [node.id]: { hasMore: true, loadingMore: true } } : previous.paging,
    }));
    try {
      const page = await readIntakeTree({ root: root.id, prefix: String(meta.path ?? ""), cursor }, controller.signal);
      const incoming = page.entries.map((entry) => entryToNode(entry, root, node, root.kind === "catalog" ? { unselectableReason: S.catalogEntry } : {}));
      setState((previous) => ({
        ...previous,
        children: { ...previous.children, [node.id]: replace ? mergeResources(undefined, incoming) : mergeResources(previous.children[node.id], incoming) },
        cursors: { ...previous.cursors, [node.id]: page.next_cursor },
        loading: { ...previous.loading, [node.id]: { isInProgress: false } },
        paging: { ...previous.paging, [node.id]: { hasMore: !!page.next_cursor, loadingMore: false } },
      }));
    } catch (error) {
      if (controller.signal.aborted) return;
      const message = error instanceof Error ? error.message : "Request failed";
      setState((previous) => ({
        ...previous,
        loading: { ...previous.loading, [node.id]: { isInProgress: false, isFailed: true, error: message } },
        paging: { ...previous.paging, [node.id]: { hasMore: !!previous.cursors[node.id], loadingMore: false } },
      }));
    }
  }, [rootsById]);

  /** Expand or collapse a node. Children load the first time a node opens (lazy load). */
  const toggle = useCallback((node: DremioNode, isExpanded: boolean) => {
    setState((previous) => {
      const expanded = new Set(previous.expanded);
      if (isExpanded) expanded.delete(node.id); else expanded.add(node.id);
      return { ...previous, expanded };
    });
    if (!isExpanded && stateRef.current.children[node.id] === undefined) void load(node, undefined, true);
  }, [load]);

  const loadMore = useCallback((node: DremioNode) => {
    const cursor = stateRef.current.cursors[node.id];
    if (cursor && !stateRef.current.paging[node.id]?.loadingMore) void load(node, cursor, false);
  }, [load]);

  const retry = useCallback((node: DremioNode) => { void load(node, undefined, true); }, [load]);

  /** Re-read the first page of every expanded node so new or removed marks show; expansion is kept and a refresh never drops a mark. */
  const refresh = useCallback(() => {
    for (const id of stateRef.current.expanded) { const node = nodeIndex.current.get(id); if (node) void load(node, undefined, true); }
  }, [load]);

  const tree = useMemo(() => {
    const index = new Map<string, DremioNode>();
    const attach = (node: DremioNode): DremioNode => {
      index.set(node.id, node);
      const kids = state.children[node.id];
      return kids ? { ...node, resources: kids.map(attach) } : node;
    };
    const attached = (roots ?? []).map((root) => attach(rootToNode(root)));
    return { attached, index };
  }, [roots, state.children]);
  useEffect(() => { nodeIndex.current = tree.index; }, [tree.index]);

  return { tree: tree.attached, index: tree.index, expanded: state.expanded, loading: state.loading, paging: state.paging, toggle, loadMore, retry, refresh, children: state.children };
}
