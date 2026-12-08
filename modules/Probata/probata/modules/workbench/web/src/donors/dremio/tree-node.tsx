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
 * Modified for the Propria Workbench (redux connect, Immutable, Nessie branch pickers, starring and SQL-editor drag
 * omitted; node state arrives as props from the adapter; a selection checkbox, paged "load more" row and the WAI-ARIA
 * tree-pattern patches recorded in UPSTREAM.json "patches" added). Derived from dremio/dremio-oss
 * dac/ui/src/components/Tree/TreeNode.jsx, TreeNode.less and ResourceTree.less (see UPSTREAM.json).
 */
import { memo, useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { cx } from "./dremio-util";
import { Icon, IconButton, Spinner } from "./dremio-ui";
import { PureEntityIcon } from "./entity-icon";
import { CopyPathButton } from "./bread-crumbs";
import { Tag } from "./tag-list";
import { formatMessage } from "./messages";
import { DATASET_ENTITY_TYPES, fullPathText, type DremioNode } from "./resource-tree-utils";

/** Per-node load status, the role of Dremio's `loadingItems` map. */
export interface LoadingItem {
  isInProgress: boolean;
  isFailed?: boolean;
  error?: string;
}
/** Paging state for a node's children (Propria addition; Dremio loads a folder in one response). */
export interface PageItem {
  hasMore: boolean;
  loadingMore: boolean;
}
export type CheckState = "true" | "false" | "mixed";

export interface TreeSelection {
  /** true, false or mixed (some descendants checked). */
  checkState: (node: DremioNode) => CheckState;
  onToggle: (node: DremioNode) => void;
  /** Hidden checkbox (not greyed) when false, e.g. root nodes. */
  isCheckable: (node: DremioNode) => boolean;
  isDisabled?: (node: DremioNode) => boolean;
}

export interface TreeNodeProps {
  node: DremioNode;
  level?: number;
  setSize?: number;
  posInSet?: number;
  isNodeExpanded: (node: DremioNode, nodeError?: boolean) => boolean;
  isNodeExpandable: (node: DremioNode) => boolean;
  formatIdFromNode: (node: DremioNode) => string;
  selectedNodeId?: string;
  /** The row that holds the roving tabindex. */
  focusId?: string;
  onFocusNode?: (id: string) => void;
  handleSelectedNodeChange: (node: DremioNode, isNodeExpanded: boolean) => void;
  onToggleExpanded?: (node: DremioNode, isNodeExpanded: boolean) => void;
  loadingItems?: Record<string, LoadingItem>;
  pageItems?: Record<string, PageItem>;
  onLoadMore?: (node: DremioNode) => void;
  onRetryLoad?: (node: DremioNode) => void;
  shouldAllowAdd?: boolean;
  openDatasetDetails?: (node: DremioNode) => void;
  hideDatasets?: boolean;
  hideSpaces?: boolean;
  hideSources?: boolean;
  hideHomes?: boolean;
  /** Selection checkboxes (Workbench addition, rendered in the Dremio row). */
  selection?: TreeSelection;
  /** Extra content after the name. */
  renderExtra?: (node: DremioNode) => ReactNode;
}

/** How long a load must take before the spinner shows (Dremio waits 200 ms so fast loads do not flicker). */
export const SPINNER_DELAY_MS = 200;

/** Show a spinner only after the load has run for SPINNER_DELAY_MS, and clear it when the load ends (Dremio `handleLoadingState`). */
function useDelayedSpinner(isInProgress: boolean): boolean {
  const [shown, setShown] = useState(false);
  useEffect(() => {
    if (!isInProgress) return;
    const timer = window.setTimeout(() => setShown(true), SPINNER_DELAY_MS);
    return () => {
      window.clearTimeout(timer);
      setShown(false);
    };
  }, [isInProgress]);
  return isInProgress && shown;
}

/** Load the next page when the "Load more" row scrolls into view, as the spec's virtualised list does; the button stays for keyboard and no-IntersectionObserver use. */
function LoadMoreRow({ level, loading, onLoad }: { level: number; loading: boolean; onLoad: () => void }) {
  const ref = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const element = ref.current;
    if (!element || loading || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) onLoad();
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [loading, onLoad]);
  return (
    <div className="treeNode treeNode--isLeafNode" role="none" aria-level={level}>
      <button type="button" ref={ref} className="resourceTreeNode-loadMore" disabled={loading} onClick={onLoad}>
        {loading ? "Loading more…" : "Load more"}
      </button>
    </div>
  );
}

/** Render one tree row and, when expanded, its children (Dremio `TreeNode`).
 * Inputs: the node, expansion/selection callbacks, roving-focus state and per-node load status. Output: a `treeitem` row with chevron,
 * optional checkbox, icon, name, mark pills and a hover icon block (details, copy path), then the child rows, an inline load error with Retry, or a "Load more" row.
 * Effects: calls handleSelectedNodeChange on click or Enter, onToggle on Space; loading is owned by the controller. Choose it inside `ResourceTree`.
 */
export const TreeNode = memo(function TreeNode(props: TreeNodeProps) {
  const {
    node,
    level = 0,
    setSize,
    posInSet,
    isNodeExpanded,
    isNodeExpandable,
    formatIdFromNode,
    selectedNodeId,
    focusId,
    onFocusNode,
    handleSelectedNodeChange,
    onToggleExpanded,
    loadingItems,
    pageItems,
    onLoadMore,
    onRetryLoad,
    shouldAllowAdd = true,
    openDatasetDetails,
    hideDatasets,
    hideSpaces,
    hideSources,
    hideHomes,
    selection,
    renderExtra,
  } = props;
  const [hovered, setHovered] = useState(false);
  const loading = loadingItems?.[node.id];
  const nodeIsInProgress = useDelayedSpinner(!!loading?.isInProgress);
  const nodeError = !!loading?.isFailed && !!loading.error;
  const expanded = isNodeExpanded(node, nodeError);
  const expandable = isNodeExpandable(node);
  const isDataset = DATASET_ENTITY_TYPES.has(node.type);
  const isBaseNode = node.fullPath.length === 1;
  const nodeId = formatIdFromNode(node);

  const hiddenType = (type: string) =>
    (hideDatasets && DATASET_ENTITY_TYPES.has(type)) ||
    (hideSpaces && type === "SPACE") ||
    (hideHomes && type === "HOME") ||
    (hideSources && type === "SOURCE");
  if (hiddenType(node.type)) return null;

  const checkable = selection?.isCheckable(node) ?? false;
  const checkDisabled = selection?.isDisabled?.(node) ?? false;
  const checkState = selection && checkable ? selection.checkState(node) : undefined;
  const toggle = () => handleSelectedNodeChange(node, expanded);
  const toggleExpanded = () => (onToggleExpanded ?? handleSelectedNodeChange)(node, expanded);
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.target !== event.currentTarget) return;
    if (event.key === "Enter") {
      event.preventDefault();
      toggle();
    } else if (event.key === " " && !event.shiftKey) {
      event.preventDefault();
      if (checkable) {
        if (!checkDisabled) selection?.onToggle(node);
      } else if (expandable) toggleExpanded();
    } else if (event.key === "ArrowRight" && expandable && !expanded) {
      event.preventDefault();
      event.stopPropagation();
      toggleExpanded();
    } else if (event.key === "ArrowLeft" && expandable && expanded) {
      event.preventDefault();
      event.stopPropagation();
      toggleExpanded();
    }
  };

  const tags = node.tags ?? [];
  const marks = (node.meta?.marks as Array<{ kind: string }> | undefined) ?? [];
  const markWords = [...new Set(marks.map((mark) => mark.kind))].join(", ");
  const label = markWords ? `${node.name}, ${markWords}` : node.name;
  const arrowName = expanded ? "interface/down-chevron" : "interface/right-chevron";
  const arrowAlt = formatMessage(expanded ? "Common.Undisclosed" : "Common.Disclosed");
  const tagClass = (tag: string) =>
    cx(
      "tag",
      "resourceTreeNode-tag",
      tag.startsWith("Container:") && "tag--container",
      tag.startsWith("Package:") && "tag--package"
    );

  const children = expanded ? (
    nodeError ? (
      <div
        className="dremio-message dremio-message--error resourceTreeNode-error"
        role="alert"
        style={{ marginLeft: 12 + level * 12 }}
      >
        {`Couldn't list ${String(node.meta?.path ?? node.name) || node.name}: ${loading?.error}`}
        {onRetryLoad && (
          <button type="button" className="dremio-link-button" onClick={() => onRetryLoad(node)}>
            {formatMessage("Common.Retry")}
          </button>
        )}
      </div>
    ) : (
      <>
        {(node.resources ?? []).map((resource, index, all) => (
          <TreeNode
            key={resource.id}
            {...props}
            node={resource}
            level={level + 1}
            setSize={all.length}
            posInSet={index + 1}
          />
        ))}
        {node.resources && node.resources.length === 0 && !loading?.isInProgress && (
          <div className="treeNode treeNode--isLeafNode treeNode--empty" role="none">
            <span className="resourceTreeNode-empty">{`No objects under ${String(node.meta?.path ?? "") || node.name}`}</span>
          </div>
        )}
        {pageItems?.[node.id]?.hasMore && (
          <LoadMoreRow level={level + 2} loading={pageItems[node.id].loadingMore} onLoad={() => onLoadMore?.(node)} />
        )}
      </>
    )
  ) : null;

  return (
    <>
      <div
        role="none"
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        className={cx(
          "treeNode",
          isDataset && "treeNode--hasResources",
          isBaseNode && "treeNode--isBaseNode",
          !isBaseNode && "treeNode--isLeafNode"
        )}
      >
        <div
          role="treeitem"
          data-node-id={nodeId}
          data-name={node.name}
          data-qa={node.name}
          aria-label={label}
          aria-level={level + 1}
          aria-setsize={setSize}
          aria-posinset={posInSet}
          aria-expanded={expandable ? expanded : undefined}
          aria-selected={selectedNodeId === nodeId}
          aria-checked={checkState}
          aria-busy={loading?.isInProgress ? true : undefined}
          tabIndex={focusId === nodeId ? 0 : -1}
          onFocus={(event) => {
            if (event.target === event.currentTarget) onFocusNode?.(nodeId);
          }}
          onKeyDown={onKeyDown}
          className={cx(
            "resourceTreeNodeWrap",
            selectedNodeId === nodeId && "active-node",
            checkState === "true" && "is-checked"
          )}
        >
          {nodeIsInProgress && <Spinner style={{ position: "relative", width: 12, height: 12 }} />}
          {expandable && !nodeIsInProgress && (
            <IconButton
              aria-label={onToggleExpanded && expanded ? "Collapse Node" : "Expand Node"}
              tabIndex={-1}
              onClick={(event) => {
                event.preventDefault();
                toggleExpanded();
              }}
              className="TreeNode TreeNode__arrowIcon"
            >
              <Icon name={arrowName} alt={arrowAlt} size={24} />
            </IconButton>
          )}
          {!expandable && !nodeIsInProgress && <span className="TreeNode__arrowSpacer" />}
          {selection && checkable && (
            <input
              type="checkbox"
              className="resourceTreeNode__check"
              tabIndex={-1}
              aria-label={`Select ${node.name}`}
              checked={checkState === "true"}
              disabled={checkDisabled}
              ref={(element) => {
                if (element) element.indeterminate = checkState === "mixed";
              }}
              onClick={(event) => event.stopPropagation()}
              onChange={() => selection.onToggle(node)}
            />
          )}
          <div className="resourceTreeNode node" onClick={toggle}>
            <div className="resourceTreeNode-nameWrapper">
              <PureEntityIcon
                entityType={node.type}
                sourceStatus={node.state?.status}
                locked={node.meta?.manifestStatus === "credential_missing"}
                style={{ width: 24, height: 24 }}
              />
              <span className="EllipsedText node-text ml-05" title={String(node.meta?.path || node.name)}>
                {node.name}
              </span>
            </div>
            {tags.slice(0, 2).map((tag) => (
              <Tag key={tag} text={tag} className={tagClass(tag)} readonly />
            ))}
            {tags.length > 2 && (
              <Tag
                text={`+${tags.length - 2}`}
                title={tags.slice(2).join(", ")}
                className="tag resourceTreeNode-tag tag--package"
                readonly
              />
            )}
            {renderExtra?.(node)}
          </div>
          <div
            className={cx(
              "resourceTreeNode__iconBlock",
              hovered && shouldAllowAdd && "resourceTreeNode__iconBlock--visible"
            )}
          >
            {openDatasetDetails && (
              <IconButton
                tooltip={formatMessage("Open.Details")}
                tabIndex={-1}
                onClick={(event) => {
                  event.stopPropagation();
                  openDatasetDetails(node);
                }}
                className="resourceTreeNode__add"
              >
                <Icon name="interface/meta" size={24} />
              </IconButton>
            )}
            <CopyPathButton text={fullPathText(node.fullPath)} tabIndex={-1} className="resourceTreeNode__add" />
          </div>
        </div>
      </div>
      {children}
    </>
  );
});
