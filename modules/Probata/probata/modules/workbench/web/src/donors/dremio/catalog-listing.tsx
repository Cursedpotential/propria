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
 * Modified for the Propria Workbench (leantable replaced by a semantic sortable table; react-router links by callbacks;
 * columns Name, Size, Modified, Status, Actions in place of Name, Jobs, Created, Actions; Mousetrap Ctrl+F scoped to the
 * listing). Derived from dremio/dremio-oss dac/ui/src/pages/HomePage/components/CatalogListingView/CatalogListingView.tsx,
 * MainInfo.jsx, MainInfoItemName.jsx, MainInfoItemNameAndTag.jsx, BrowseTable.jsx and
 * dac/ui-common/src/sonar/components/CatalogListingTable/* (see UPSTREAM.json).
 */
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { cx } from "./dremio-util";
import { Icon, IconButton } from "./dremio-ui";
import { PureEntityIcon } from "./entity-icon";
import { CopyPathButton } from "./bread-crumbs";
import { TagList } from "./tag-list";
import { formatMessage } from "./messages";
import { fullPathText, type DremioNode } from "./resource-tree-utils";

export type ListingColumnId = "name" | "type" | "size" | "modified" | "status" | "actions";
/** Dremio's `CATALOG_LISTING_COLUMNS` with Size, Modified and Status in place of Jobs, Datasets and Created. */
export const LISTING_COLUMNS: Array<{ id: ListingColumnId; label: string; sortable: boolean; className: string }> = [
  { id: "name", label: formatMessage("Common.Name"), sortable: true, className: "name-column" },
  { id: "size", label: "Size", sortable: true, className: "size-column" },
  { id: "modified", label: "Uploaded", sortable: true, className: "modified-column" },
  { id: "status", label: "Status", sortable: true, className: "status-column" },
  { id: "actions", label: "", sortable: false, className: "leantable-row-hover-visibility actions-column" },
];
/** The Type column (folder, archive, pdf, image, ...), inserted after Name when the caller passes `typeOf` (owner, 2026-11-04). */
const TYPE_COLUMN = { id: "type" as const, label: "Type", sortable: true, className: "type-column" };

type SortState = { column: ListingColumnId; direction: "asc" | "desc" } | null;

/** The Status cell text for a node: a member's ok/changed/missing or a container's manifest status. */
function statusOf(node: DremioNode): string {
  const meta = node.meta ?? {};
  return String(meta.status ?? meta.manifestStatus ?? "");
}

/** Value used to order rows by a column. */
function sortValue(node: DremioNode, column: ListingColumnId): string | number {
  const meta = node.meta ?? {};
  switch (column) {
    case "name":
      return node.name.toLowerCase();
    case "size":
      return typeof meta.size === "number" ? meta.size : -1;
    case "modified":
      return typeof meta.modified === "string" ? meta.modified : "";
    case "status":
      return statusOf(node);
    case "type":
      return String(node.meta?.typeLabel ?? "").toLowerCase();
    default:
      return "";
  }
}

/** Order rows by the active column; folders and containers stay above files for the Name column as in Dremio's home listing. */
export function sortRows(rows: DremioNode[], sort: SortState): DremioNode[] {
  if (!sort) return rows;
  const direction = sort.direction === "asc" ? 1 : -1;
  return rows.slice().sort((a, b) => {
    const left = sortValue(a, sort.column);
    const right = sortValue(b, sort.column);
    if (left < right) return -direction;
    if (left > right) return direction;
    return 0;
  });
}

/** Local-time text for an upload time, with the ISO 8601 UTC value as the hover title; unparsable values are shown as they came. */
function UploadedCell({ value }: { value: unknown }) {
  if (typeof value !== "string" || !value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? (
    <>{value}</>
  ) : (
    <time dateTime={date.toISOString()} title={date.toISOString()}>
      {date.toLocaleString()}
    </time>
  );
}

/** IEC size with one decimal and the exact byte count (thousands separators) on hover. */
function SizeCell({ value }: { value: unknown }) {
  if (typeof value !== "number") return null;
  const units = ["B", "KiB", "MiB", "GiB", "TiB"];
  let size = value;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  return (
    <span title={`${value.toLocaleString("en-US")} bytes`}>
      {unit === 0 ? `${value} B` : `${size.toFixed(1)} ${units[unit]}`}
    </span>
  );
}

/** Empty state with icon and title (Dremio `EmptyStateContainer`). */
export function EmptyStateContainer({
  icon = "interface/empty-content",
  title,
  children,
}: {
  icon?: string;
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty-state-container">
      <Icon name={icon} size={64} className="empty-state-container__icon" />
      <span className="empty-state-container__title">{title}</span>
      {children}
    </div>
  );
}

export interface ListingSelection {
  isChecked: (node: DremioNode) => boolean;
  isCheckable: (node: DremioNode) => boolean;
  onToggle: (node: DremioNode) => void;
}

/** The folder/space contents view: header (icon, breadcrumbs, filter, buttons), sortable table, loading rows, empty and error states (Dremio `CatalogListingView` + `MainInfo`).
 * Inputs: header `title` node (icon and breadcrumbs), the rows, selection and callbacks (`onOpen`, `onDetails`, `onTagClick`, `onFilter`, `onLoadMore`).
 * Output: the listing. Effects: callbacks only; Ctrl+F inside the listing focuses the filter. Choose it for the center pane of the Source Package card.
 */
export default function CatalogListingView({
  title,
  rows,
  isLoading = false,
  error,
  onRetry,
  onFilter,
  rightHeaderButtons,
  leftHeaderButtons,
  showButtonDivider,
  selectedId,
  onOpen,
  onDetails,
  onTagClick,
  selection,
  emptyTitle = formatMessage("Common.NoResults"),
  hasMore,
  loadingMore,
  onLoadMore,
  renderStatus,
  typeOf,
}: {
  /** Native status cell (icon plus text) supplied by the Workbench; Dremio's listing has no status column. */
  renderStatus?: (node: DremioNode) => ReactNode;
  /** Type cell text; when given, a sortable Type column follows Name and sorts on `meta.typeLabel`. */
  typeOf?: (node: DremioNode) => string;
  title: ReactNode;
  rows: DremioNode[];
  isLoading?: boolean;
  error?: string;
  onRetry?: () => void;
  onFilter?: (filter: string) => void;
  rightHeaderButtons?: ReactNode;
  leftHeaderButtons?: ReactNode;
  showButtonDivider?: boolean;
  selectedId?: string;
  onOpen: (node: DremioNode) => void;
  onDetails?: (node: DremioNode) => void;
  onTagClick?: (tag: string, node: DremioNode) => void;
  selection?: ListingSelection;
  emptyTitle?: string;
  hasMore?: boolean;
  loadingMore?: boolean;
  onLoadMore?: () => void;
}) {
  const [searchExpanded, setSearchExpanded] = useState(false);
  const [filter, setFilter] = useState("");
  const [sort, setSort] = useState<SortState>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const debounce = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(debounce.current), []);
  useEffect(() => {
    if (searchExpanded) searchRef.current?.focus();
  }, [searchExpanded]);

  const sorted = useMemo(() => sortRows(rows, sort), [rows, sort]);
  const columns = useMemo(
    () => (typeOf ? [LISTING_COLUMNS[0], TYPE_COLUMN, ...LISTING_COLUMNS.slice(1)] : LISTING_COLUMNS),
    [typeOf]
  );
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (onFilter && (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "f") {
      event.preventDefault();
      setSearchExpanded(true);
      searchRef.current?.focus();
    }
  };
  const changeFilter = (value: string) => {
    setFilter(value);
    window.clearTimeout(debounce.current);
    debounce.current = window.setTimeout(() => onFilter?.(value), 250);
  };
  const toggleSort = (column: ListingColumnId) =>
    setSort((current) =>
      !current || current.column !== column
        ? { column, direction: "asc" }
        : current.direction === "asc"
          ? { column, direction: "desc" }
          : null
    );

  return (
    <div className="catalog-listing-view" id="main" role="main" onKeyDown={onKeyDown}>
      <div className="catalog-listing-view__header">
        <div className="catalog-listing-view__header-left">{title}</div>
        <div className="catalog-listing-view__header-right">
          {leftHeaderButtons && <div className="flex items-center flex-row">{leftHeaderButtons}</div>}
          {onFilter && !searchExpanded && (
            <IconButton tooltip={formatMessage("Dataset.FilterEllipsis")} onClick={() => setSearchExpanded(true)}>
              <Icon name="interface/search" size={24} />
            </IconButton>
          )}
          {onFilter && searchExpanded && (
            <div className="catalog-listing-view__search-field">
              <input
                ref={searchRef}
                type="search"
                value={filter}
                placeholder={formatMessage("Dataset.FilterEllipsis")}
                aria-label={formatMessage("Dataset.FilterEllipsis")}
                onChange={(event) => changeFilter(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Escape") {
                    changeFilter("");
                    setSearchExpanded(false);
                  }
                }}
              />
              <IconButton
                tooltip={formatMessage("Common.Close")}
                onClick={() => {
                  changeFilter("");
                  setSearchExpanded(false);
                }}
              >
                <Icon name="interface/close-small" size={22} />
              </IconButton>
            </div>
          )}
          {showButtonDivider && <div className="catalog-listing-view__divider" />}
          {rightHeaderButtons && <div className="flex items-center flex-row gp-1">{rightHeaderButtons}</div>}
        </div>
      </div>
      <div className="catalog-listing-view__table">
        {error ? (
          <div role="alert" className="dremio-message dremio-message--error">
            {error}
            {onRetry && (
              <button type="button" className="dremio-link-button" onClick={onRetry}>
                {formatMessage("Common.Retry")}
              </button>
            )}
          </div>
        ) : !isLoading && rows.length === 0 ? (
          <div className="catalog-listing-view__empty">
            <EmptyStateContainer title={emptyTitle} />
          </div>
        ) : (
          <table className="leantable leantable--fixed-header" aria-busy={isLoading}>
            <thead>
              <tr>
                {selection && <th className="select-column" scope="col" />}
                {columns.map((column) => (
                  <th
                    key={column.id}
                    scope="col"
                    className={column.className}
                    aria-sort={
                      sort?.column === column.id ? (sort.direction === "asc" ? "ascending" : "descending") : undefined
                    }
                  >
                    {column.sortable ? (
                      <button type="button" className="sortable-header" onClick={() => toggleSort(column.id)}>
                        {column.label}
                        {sort?.column === column.id && (
                          <Icon
                            name={sort.direction === "asc" ? "interface/sort-up" : "interface/sort-down"}
                            size={16}
                          />
                        )}
                      </button>
                    ) : (
                      column.label
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {isLoading && rows.length === 0
                ? Array.from({ length: 6 }, (_, index) => (
                    <tr key={`skeleton-${index}`} className="leantable__body-row skeleton-row" aria-hidden>
                      {selection && <td />}
                      {columns.map((column) => (
                        <td key={column.id}>
                          <span className="skeleton" style={{ width: column.id === "name" ? "20ch" : "8ch" }} />
                        </td>
                      ))}
                    </tr>
                  ))
                : sorted.map((node) => {
                    const status = statusOf(node);
                    const checkable = selection?.isCheckable(node) ?? false;
                    return (
                      <tr
                        key={node.id}
                        className={cx(
                          "leantable__body-row",
                          node.id === selectedId && "is-selected",
                          selection?.isChecked(node) && "is-checked"
                        )}
                        aria-current={node.id === selectedId ? "true" : undefined}
                      >
                        {selection && (
                          <td className="select-column">
                            <input
                              type="checkbox"
                              aria-label={`Select ${node.name}`}
                              checked={selection.isChecked(node)}
                              disabled={!checkable}
                              onChange={() => selection.onToggle(node)}
                            />
                          </td>
                        )}
                        <td className="name-column">
                          <div className="listing-name">
                            <button
                              type="button"
                              className="listing-name__link"
                              onClick={() => onOpen(node)}
                              title={node.name}
                            >
                              <PureEntityIcon entityType={node.type} style={{ width: 24, height: 24 }} />
                              <span className="TextHighlight last-File">{node.name}</span>
                            </button>
                            <CopyPathButton text={fullPathText(node.fullPath)} />
                            {node.tags && node.tags.length > 0 && (
                              <TagList
                                tags={node.tags}
                                style={{ flex: 1, minWidth: 0, marginLeft: "1%", position: "relative" }}
                                onTagClick={onTagClick ? (tag) => onTagClick(tag, node) : undefined}
                              />
                            )}
                          </div>
                        </td>
                        {typeOf && <td className="type-column">{typeOf(node)}</td>}
                        <td className="size-column">
                          <SizeCell value={node.meta?.size} />
                        </td>
                        <td className="modified-column">
                          <UploadedCell value={node.meta?.modified} />
                        </td>
                        <td className="status-column">
                          {status &&
                            (renderStatus ? (
                              renderStatus(node)
                            ) : (
                              <span className={cx("status-badge", `status-badge--${status}`)}>
                                {status.replace(/_/g, " ")}
                              </span>
                            ))}
                        </td>
                        <td className="actions-column">
                          {onDetails && (
                            <IconButton
                              tooltip={formatMessage("Wiki.OpenDetails")}
                              className="main-settings-btn min-btn catalog-btn"
                              onClick={() => onDetails(node)}
                            >
                              <Icon name="interface/meta" size={24} />
                            </IconButton>
                          )}
                        </td>
                      </tr>
                    );
                  })}
            </tbody>
          </table>
        )}
        {hasMore && (
          <button
            type="button"
            className="resourceTreeNode-loadMore listing-load-more"
            disabled={loadingMore}
            onClick={onLoadMore}
          >
            {loadingMore ? "Loading more…" : "Load more"}
          </button>
        )}
      </div>
    </div>
  );
}
