import { useMemo, useState } from "react";
import ResourceTree from "@/donors/dremio/resource-tree";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { memberTree } from "./studio-adapter";

/** A container's or package's members as a browsable tree, drawn by the ported Dremio `ResourceTree`.
 * Inputs: member paths, a heading, an id prefix unique on the page and an optional cap on how many paths are drawn.
 * Output: folders with their file counts, archives and files; when there are three or fewer top-level folders they start open,
 * as in the kit. Effects: local expansion state only. Choose it for the member lists in the Intake mode.
 */
export function StudioMemberTree({ paths, heading, idPrefix, max = 20000 }: { paths: readonly string[]; heading: string; idPrefix: string; max?: number }) {
  const shown = useMemo(() => paths.slice(0, max), [paths, max]);
  const tree = useMemo(() => memberTree(shown, idPrefix), [shown, idPrefix]);
  const [toggled, setToggled] = useState<Set<string>>(() => new Set());
  const openByDefault = useMemo(() => new Set(tree.length <= 3 ? tree.filter((node) => node.type === "FOLDER").map((node) => node.id) : []), [tree]);
  const isExpanded = (node: DremioNode) => openByDefault.has(node.id) !== toggled.has(node.id);
  const toggle = (node: DremioNode) => {
    if (node.type !== "FOLDER") return;
    setToggled((current) => { const next = new Set(current); if (next.has(node.id)) next.delete(node.id); else next.add(node.id); return next; });
  };
  return (
    <div className="studio-member-tree">
      <ResourceTree
        heading={heading}
        resourceTree={tree}
        emptyText="No individually listed members."
        isNodeExpanded={isExpanded}
        isNodeExpandable={(node) => node.type === "FOLDER"}
        formatIdFromNode={(node) => node.id}
        handleSelectedNodeChange={(node) => toggle(node)}
        shouldAllowAdd={false}
        renderExtra={(node) => (node.type === "FOLDER" ? <small className="studio-count">{String(node.meta?.files ?? "")}</small> : null)}
      />
      {paths.length > max && <p className="studio-muted">Showing the first {max.toLocaleString("en-US")} of {paths.length.toLocaleString("en-US")} members.</p>}
    </div>
  );
}
