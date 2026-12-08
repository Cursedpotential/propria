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
 * Modified for the Propria Workbench (redux, Immutable, SQL-editor tabs and starring omitted; search reads through a
 * callback). Derived from dremio/dremio-oss dac/ui/src/components/Tree/ResourceTree.jsx, Tree.jsx, TreeBrowser.jsx,
 * TreeBrowser.less, treeConfigContext.tsx, components/DatasetList/SearchDatasetsPopover.jsx and components/SortDropDownMenu.tsx
 * (see UPSTREAM.json).
 */
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { cx, useClickOutside } from "./dremio-util";
import { Icon, IconButton } from "./dremio-ui";
import { PureEntityIcon } from "./entity-icon";
import { formatMessage } from "./messages";
import { homeFirst, RESOURCE_LIST_SORT_MENU, type DremioNode, type SortOption } from "./resource-tree-utils";
import { TreeNode, type TreeNodeProps } from "./tree-node";

/** Dremio waits one second after typing before it searches (`DELAY_SEARCH`); the Workbench waits 400 ms because every keystroke here is a cheap catalog read. */
export const SEARCH_DELAY_MS = 400;

/** Accessible name and placeholder of the tree search. Patched from Dremio's "Search Datasets" because nothing here is a Dremio dataset (UPSTREAM.json patches). */
export const SEARCH_LABEL = "Search intake catalog";

/** Sort menu button: current category with an up/down arrow that opens the list of sort options (Dremio `SortDropDownMenu`). */
function SortDropDownMenu({
  menuList,
  sortValue,
  setSortValue,
}: {
  menuList: SortOption[];
  sortValue: SortOption;
  setSortValue: (value: SortOption) => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useClickOutside<HTMLDivElement>(() => setOpen(false));
  return (
    <div className="sortDropDownMenu__sortMenu" ref={ref}>
      <button
        type="button"
        className="sortDropDownMenu__trigger"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <span>{sortValue.category}</span>
        <Icon name="interface/sort-up" alt="Sort Arrow" size={20} className={`--sortArrow --${sortValue.dir}`} />
      </button>
      {open && (
        <ul role="menu" className="sortDropDownMenu__sortMenu__dropdown">
          {menuList.map((option) => (
            <li
              role="menuitem"
              key={`${option.category}-${option.dir}`}
              className={option === sortValue ? "--selected" : ""}
              onClick={() => {
                setSortValue(option);
                setOpen(false);
              }}
            >
              {option.category}
              <Icon name="interface/sort-up" alt="Sort Arrow" size={20} className={`--sortArrow --${option.dir}`} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** One page of search results. `next`, when present, reads the following page; its absence means the results are complete. */
export interface SearchResultsPage {
  results: DremioNode[];
  next?: (signal: AbortSignal) => Promise<SearchResultsPage>;
}
/** What a `search` callback may return: every result, or a page that says more remain. */
export type SearchResults = DremioNode[] | SearchResultsPage;
const asPage = (value: SearchResults): SearchResultsPage => (Array.isArray(value) ? { results: value } : value);

/** Search box with a results popover: debounced input, clear button, rows showing each result with its parent path (Dremio `SearchDatasetsPopover`).
 * Inputs: `search(text, signal)` returning matching nodes, or a page with `next` when more remain, and `onSelect(node)`. Output: the box and popover.
 * Effects: calls `search` after the delay, aborting the previous call; a "More matches" button reads the next page and appends it, so a long result
 * list is never shown as complete when it is not. Shows an explicit error if a read fails. Choose it in the tree heading.
 */
export function SearchDatasetsPopover({
  search,
  onSelect,
}: {
  search: (text: string, signal: AbortSignal) => Promise<SearchResults>;
  onSelect: (node: DremioNode) => void;
}) {
  const [filter, setFilter] = useState("");
  const [state, setState] = useState<{
    status: "idle" | "loading" | "more" | "done" | "error";
    results: DremioNode[];
    next?: SearchResultsPage["next"];
    error?: string;
  }>({ status: "idle", results: [] });
  const [visible, setVisible] = useState(false);
  const ref = useClickOutside<HTMLDivElement>(() => setVisible(false));
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    const text = filter.trim();
    abort.current?.abort();
    if (!text) return;
    const timer = window.setTimeout(() => {
      const controller = new AbortController();
      abort.current = controller;
      setState((previous) => ({ ...previous, status: "loading", error: undefined }));
      setVisible(true);
      search(text, controller.signal).then(
        (value) => {
          if (!controller.signal.aborted) {
            const page = asPage(value);
            setState({ status: "done", results: page.results, next: page.next });
          }
        },
        (error: unknown) => {
          if (!controller.signal.aborted)
            setState({ status: "error", results: [], error: error instanceof Error ? error.message : "Search failed" });
        }
      );
    }, SEARCH_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [filter, search]);
  useEffect(() => () => abort.current?.abort(), []);
  const loadMore = () => {
    const next = state.next;
    if (!next) return;
    const controller = new AbortController();
    abort.current = controller;
    setState((previous) => ({ ...previous, status: "more", error: undefined }));
    next(controller.signal).then(
      (page) => {
        if (!controller.signal.aborted)
          setState((previous) => ({
            status: "done",
            results: [...previous.results, ...page.results],
            next: page.next,
          }));
      },
      (error: unknown) => {
        if (!controller.signal.aborted)
          setState((previous) => ({
            ...previous,
            status: "done",
            error: error instanceof Error ? error.message : "Search failed",
          }));
      }
    );
  };

  return (
    <div className="resource-tree" ref={ref} role="search">
      <div className="searchDatasetsPopover">
        <Icon name="interface/search" size={24} className="searchDatasetsPopover__icon" />
        <input
          type="search"
          data-intake-search
          className="searchDatasetsPopover__input"
          aria-label={SEARCH_LABEL}
          placeholder={SEARCH_LABEL}
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
          onFocus={() => state.status !== "idle" && setVisible(true)}
        />
        {filter && (
          <IconButton
            tooltip="Clear"
            onClick={() => {
              setFilter("");
              setVisible(false);
            }}
          >
            <Icon name="interface/close-small" size={22} />
          </IconButton>
        )}
      </div>
      {visible && filter.trim() && (
        <div className="search_draggable-row" role="listbox" aria-label="Search results">
          {state.status === "loading" && (
            <p role="status" className="search-status">
              Searching…
            </p>
          )}
          {state.status === "error" && (
            <p role="alert" className="search-status search-status--error">
              {state.error}
            </p>
          )}
          {state.status === "done" && state.results.length === 0 && (
            <p className="search-status">{formatMessage("Common.NoResults")}</p>
          )}
          {state.results.map((node) => (
            <button
              type="button"
              role="option"
              aria-selected={false}
              key={node.id}
              className="datasetItemLabel-item"
              onClick={() => {
                setVisible(false);
                onSelect(node);
              }}
            >
              <PureEntityIcon entityType={node.type} style={{ width: 24, height: 24 }} />
              <span className="datasetItemLabel-item__content">
                <span className="datasetItemLabel-name">{node.name}</span>
                <span className="datasetItemLabel-path">{node.fullPath.slice(0, -1).join(" / ")}</span>
              </span>
            </button>
          ))}
          {state.status === "done" && state.error && state.results.length > 0 && (
            <p role="alert" className="search-status search-status--error">
              {state.error}
            </p>
          )}
          {(state.status === "more" || (state.status === "done" && state.next)) && (
            <button
              type="button"
              className="datasetItemLabel-item search-more"
              disabled={state.status === "more"}
              onClick={loadMore}
            >
              {state.status === "more" ? "Loading more matches…" : "More matches"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export interface ResourceTreeProps extends Omit<
  TreeNodeProps,
  "node" | "level" | "focusId" | "onFocusNode" | "setSize" | "posInSet"
> {
  /** Shift+Space: toggle every row between the anchor and the focused row; ids are `formatIdFromNode` values in visible order. */
  onRangeSelect?: (ids: string[]) => void;
  resourceTree: DremioNode[];
  /** Search callback; when absent the search box is not shown. */
  search?: (text: string, signal: AbortSignal) => Promise<SearchResults>;
  onSearchSelect?: (node: DremioNode) => void;
  isLoading?: boolean;
  loadError?: string;
  onRetry?: () => void;
  emptyText?: string;
  isCollapsable?: boolean;
  sidebarCollapsed?: boolean;
  handleSidebarCollapse?: () => void;
  /** Heading text; Dremio shows the "Data" tab. */
  heading?: string;
  compact?: boolean;
}

/** The browsable tree (Dremio `ResourceTree` + `TreeBrowser`): "Data" heading, sort menu, search, then the home node first and the other roots sorted.
 * Inputs: the root nodes with their loaded children, expansion/selection/loading callbacks and optional search, collapse and selection props.
 * Output: the tree. Effects: none itself; node clicks call back into the controller that loads children. Choose it for the left tree in the Source Package card.
 */
export default function ResourceTree(props: ResourceTreeProps) {
  const {
    resourceTree,
    search,
    onSearchSelect,
    isLoading,
    loadError,
    onRetry,
    emptyText = "No roots available.",
    isCollapsable,
    sidebarCollapsed,
    handleSidebarCollapse,
    heading = formatMessage("Dataset.Data"),
    compact = false,
    onRangeSelect,
    ...nodeProps
  } = props;
  const [sort, setSort] = useState<SortOption>(RESOURCE_LIST_SORT_MENU[1]);
  const [home, sorted] = useMemo(() => {
    const [homeNode, others] = homeFirst(resourceTree);
    return [homeNode, others.sort(sort.compare)] as const;
  }, [resourceTree, sort]);
  const collapseText = formatMessage(sidebarCollapsed ? "Common.Expand" : "Common.Collapse");
  const [focusId, setFocusId] = useState<string | undefined>(undefined);
  const anchorId = useRef<string | undefined>(undefined);
  const typeahead = useRef<{ text: string; at: number }>({ text: "", at: 0 });
  const firstId = home
    ? nodeProps.formatIdFromNode(home)
    : sorted[0]
      ? nodeProps.formatIdFromNode(sorted[0])
      : undefined;
  const rovingId = focusId ?? firstId;

  /** WAI-ARIA tree keys on top of Dremio's click behavior: arrows, Home/End, type-ahead and Shift+Space ranges (patch recorded in UPSTREAM.json). */
  const onTreeKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const target = event.target as HTMLElement;
    if (target.getAttribute("role") !== "treeitem") return;
    const items = [...event.currentTarget.querySelectorAll<HTMLElement>('[role="treeitem"]')];
    const index = items.indexOf(target);
    if (index < 0) return;
    const move = (to: HTMLElement | undefined) => {
      if (to) {
        event.preventDefault();
        to.focus();
      }
    };
    const level = Number(target.getAttribute("aria-level"));
    switch (event.key) {
      case "ArrowDown":
        move(items[index + 1]);
        break;
      case "ArrowUp":
        move(items[index - 1]);
        break;
      case "Home":
        move(items[0]);
        break;
      case "End":
        move(items[items.length - 1]);
        break;
      case "ArrowRight":
        if (target.getAttribute("aria-expanded") === "true")
          move(Number(items[index + 1]?.getAttribute("aria-level")) > level ? items[index + 1] : undefined);
        break;
      case "ArrowLeft":
        move(
          items
            .slice(0, index)
            .reverse()
            .find((item) => Number(item.getAttribute("aria-level")) < level)
        );
        break;
      case " ":
        if (event.shiftKey && onRangeSelect) {
          event.preventDefault();
          const anchorIndex = items.findIndex((item) => item.dataset.nodeId === anchorId.current);
          const [from, to] =
            anchorIndex < 0 ? [index, index] : [Math.min(anchorIndex, index), Math.max(anchorIndex, index)];
          onRangeSelect(items.slice(from, to + 1).map((item) => item.dataset.nodeId as string));
        } else anchorId.current = target.dataset.nodeId;
        break;
      default:
        if (event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
          const now = Date.now();
          const text =
            now - typeahead.current.at > 600
              ? event.key.toLowerCase()
              : typeahead.current.text + event.key.toLowerCase();
          typeahead.current = { text, at: now };
          const ordered = [...items.slice(index + (text.length > 1 ? 0 : 1)), ...items.slice(0, index + 1)];
          move(ordered.find((item) => (item.dataset.name ?? "").toLowerCase().startsWith(text)));
        }
    }
  };

  return (
    <div className="resourceTree">
      <div className="TreeBrowser">
        {!compact && (
          <div className={cx("TreeBrowser-heading", "--dataset", sidebarCollapsed && "--collapsed")}>
            {!sidebarCollapsed && <div className="TreeBrowser-tab">{heading}</div>}
            {isCollapsable && (
              <IconButton tooltip={collapseText} onClick={handleSidebarCollapse} className="collapseButton">
                <Icon
                  name={sidebarCollapsed ? "scripts/CollapseRight" : "scripts/CollapseLeft"}
                  size={24}
                  alt={collapseText}
                />
              </IconButton>
            )}
          </div>
        )}
        {!sidebarCollapsed && (
          <>
            {!compact && (
              <div className="TreeBrowser__subHeading">
                <SortDropDownMenu menuList={RESOURCE_LIST_SORT_MENU} sortValue={sort} setSortValue={setSort} />
              </div>
            )}
            {search && onSearchSelect && <SearchDatasetsPopover search={search} onSelect={onSearchSelect} />}
            <div
              className="resourceTreeContainer global-tree"
              role="tree"
              aria-label="Storage tree"
              aria-multiselectable={nodeProps.selection ? true : undefined}
              style={{ width: "100%" }}
              onKeyDown={onTreeKeyDown}
            >
              {isLoading && (
                <p role="status" className="TreeBrowser--empty">
                  Loading…
                </p>
              )}
              {loadError && (
                <div role="alert" className="dremio-message dremio-message--error">
                  {loadError}
                  {onRetry && (
                    <button type="button" className="dremio-link-button" onClick={onRetry}>
                      {formatMessage("Common.Retry")}
                    </button>
                  )}
                </div>
              )}
              {!isLoading && !loadError && home === undefined && sorted.length === 0 && (
                <span className="TreeBrowser--empty">{emptyText}</span>
              )}
              {home && (
                <TreeNode
                  node={home}
                  {...nodeProps}
                  focusId={rovingId}
                  onFocusNode={setFocusId}
                  setSize={sorted.length + 1}
                  posInSet={1}
                />
              )}
              {sorted.map((node, index) => (
                <TreeNode
                  key={node.id}
                  node={node}
                  {...nodeProps}
                  focusId={rovingId}
                  onFocusNode={setFocusId}
                  setSize={sorted.length + (home ? 1 : 0)}
                  posInSet={index + 1 + (home ? 1 : 0)}
                />
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
