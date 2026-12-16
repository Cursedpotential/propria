import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import type { LoadingItem } from "@/donors/dremio/tree-node";
import { studioApi, type StudioScanRoot } from "@/lib/studio-client";
import { entryNode, rootNode } from "./studio-adapter";

interface StudioTreeState {
  expanded: Set<string>;
  children: Record<string, DremioNode[]>;
  /** "Showing n of m" notes for listings the kit cut short. */
  truncated: Record<string, string>;
  loading: Record<string, LoadingItem>;
}

/** Own the lazy vault tree for the Intake mode: which folders are open, their loaded children and per-folder load status.
 * Inputs: the scan roots from `/scan-roots`. Output: the root nodes with loaded children attached, `toggle`, `retry`, `isExpanded`,
 * `loading` and `truncated`. Effects: one `GET /api/studio/api/tree` per folder the first time it opens, aborted on unmount.
 * It fills the role of Dremio's `ResourceTreeController`;
 * the kit lists a folder in one response, so there is no paging. Choose it once per Intake mode.
 */
export function useStudioTree(roots: StudioScanRoot[] | undefined, moveRevision = 0) {
  const [state, setState] = useState<StudioTreeState>({
    expanded: new Set(),
    children: {},
    truncated: {},
    loading: {},
  });
  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
  });
  const aborts = useRef(new Map<string, AbortController>());
  useEffect(() => {
    const controllers = aborts.current;
    return () => {
      for (const controller of controllers.values()) controller.abort();
    };
  }, []);

  /** Read one folder's listing and store it as that node's children. */
  const load = useCallback(async (node: DremioNode) => {
    const root = String(node.meta?.root ?? "");
    if (!root) return;
    aborts.current.get(node.id)?.abort();
    const controller = new AbortController();
    aborts.current.set(node.id, controller);
    setState((previous) => ({ ...previous, loading: { ...previous.loading, [node.id]: { isInProgress: true } } }));
    try {
      const listing = await studioApi.tree(root, String(node.meta?.path ?? ""), controller.signal);
      const children = listing.entries.map((entry) => entryNode(entry, root, node));
      setState((previous) => ({
        ...previous,
        children: { ...previous.children, [node.id]: children },
        truncated: listing.truncated
          ? { ...previous.truncated, [node.id]: `Showing ${listing.entries.length} of ${listing.count} entries` }
          : previous.truncated,
        loading: { ...previous.loading, [node.id]: { isInProgress: false } },
      }));
    } catch (error) {
      if (controller.signal.aborted) return;
      const message = error instanceof Error ? error.message : "Request failed";
      setState((previous) => ({
        ...previous,
        loading: { ...previous.loading, [node.id]: { isInProgress: false, isFailed: true, error: message } },
      }));
    } finally {
      if (aborts.current.get(node.id) === controller) aborts.current.delete(node.id);
    }
  }, []);

  /** Open all ancestors of a location reached through a URL or a search result. */
  const reveal = useCallback(
    (root: StudioScanRoot, folder: string) => {
      const ancestors = [rootNode(root)];
      let path = "";
      for (const name of folder.split("/").filter(Boolean)) {
        path = path ? `${path}/${name}` : name;
        ancestors.push(entryNode({ kind: "dir", path, name, size: null }, root.id, ancestors[ancestors.length - 1]));
      }
      setState((previous) => ({
        ...previous,
        expanded: new Set([...previous.expanded, ...ancestors.map((node) => node.id)]),
      }));
      for (const node of ancestors) {
        if (stateRef.current.children[node.id] === undefined && !aborts.current.has(node.id)) void load(node);
      }
    },
    [load]
  );

  /** Open or close a folder; its listing loads the first time it opens. Files are leaves and do nothing. */
  const toggle = useCallback(
    (node: DremioNode, isExpanded: boolean) => {
      if (node.meta?.kind === "file") return;
      setState((previous) => {
        const expanded = new Set(previous.expanded);
        if (isExpanded) expanded.delete(node.id);
        else expanded.add(node.id);
        return { ...previous, expanded };
      });
      if (!isExpanded && stateRef.current.children[node.id] === undefined) void load(node);
    },
    [load]
  );

  /** Read a folder again after a failed listing. */
  const retry = useCallback(
    (node: DremioNode) => {
      void load(node);
    },
    [load]
  );

  const tree = useMemo(() => {
    const attach = (node: DremioNode): DremioNode => {
      const children = state.children[node.id];
      return children ? { ...node, resources: children.map(attach) } : node;
    };
    return (roots ?? []).map((root) => attach(rootNode(root)));
  }, [roots, state.children]);

  // A completed placement changes both the source and the destination listings.
  const lastMove = useRef(moveRevision);
  useEffect(() => {
    if (lastMove.current === moveRevision) return;
    lastMove.current = moveRevision;
    const refresh = (node: DremioNode) => {
      if (!node.resources || !stateRef.current.children[node.id]) return;
      void load(node);
      node.resources.forEach(refresh);
    };
    tree.forEach(refresh);
  }, [load, moveRevision, tree]);

  const isExpanded = useCallback((node: DremioNode) => state.expanded.has(node.id), [state.expanded]);
  return { tree, toggle, reveal, retry, isExpanded, loading: state.loading, truncated: state.truncated };
}
