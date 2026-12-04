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
 * Modified for the Propria Workbench (react-router Link and Immutable lists replaced by callbacks and arrays; the
 * right-click space/source menus are omitted because marking moves nothing). Derived from dremio/dremio-oss
 * dac/ui/src/components/FinderNav.jsx, FinderNavSection.jsx, FinderNavItem.jsx and their .less files (see UPSTREAM.json).
 */
import type { ReactNode } from "react";
import { cx } from "./dremio-util";
import { Icon, IconButton } from "./dremio-ui";
import { PureEntityIcon } from "./entity-icon";

export interface FinderNavEntry {
  id: string;
  name: string;
  entityType: string;
  count?: number;
  sourceStatus?: string | null;
  locked?: boolean;
}

const MAX_TO_SHOW = Infinity;

/** One navigation row: entity icon, ellipsed name and a count (Dremio `FinderNavItem`).
 * Inputs: the entry, whether it is active and the select callback. Output: a list item; the active item is bold with the selected fill.
 * Effects: calls onSelect. Choose it inside `FinderNav`.
 */
function FinderNavItem({
  item,
  active,
  onSelect,
}: {
  item: FinderNavEntry;
  active: boolean;
  onSelect: (item: FinderNavEntry) => void;
}) {
  return (
    <li className="finder-nav-item">
      <button
        type="button"
        className={cx("finder-nav-item-link", active && "active")}
        aria-current={active ? "true" : undefined}
        onClick={() => onSelect(item)}
      >
        <PureEntityIcon
          entityType={item.entityType}
          sourceStatus={item.sourceStatus}
          locked={item.locked}
          style={{ width: 24, height: 24 }}
        />
        <span className="nav-item-ellipsed-text" title={item.name}>
          <span>{item.name}</span>
        </span>
        {item.count !== undefined && <span className="count">{item.count}</span>}
      </button>
    </li>
  );
}

/** A titled, optionally collapsible navigation section listing entities with a count, plus "Show All" when truncated (Dremio `FinderNav` + `FinderNavSection`).
 * Inputs: title, items, selection, collapse state and callbacks (`onToggle`, `onSelect`, `onTitleClick` for the "view all" link, `onAdd`).
 * Output: the section. Effects: callbacks only. Choose it for the Roots and Containers lists on the left of the workspace.
 */
export default function FinderNav({
  title,
  navItems,
  selectedId,
  isInProgress = false,
  isCollapsible = false,
  isCollapsed = false,
  onToggle,
  onSelect,
  onTitleClick,
  addTooltip,
  onAdd,
  children,
  noMarginTop,
  showCount = true,
  maxItemsCount = MAX_TO_SHOW,
  onShowAll,
  emptyText,
}: {
  title: string;
  navItems: FinderNavEntry[];
  selectedId?: string;
  isInProgress?: boolean;
  isCollapsible?: boolean;
  isCollapsed?: boolean;
  onToggle?: () => void;
  onSelect: (item: FinderNavEntry) => void;
  onTitleClick?: () => void;
  addTooltip?: string;
  onAdd?: () => void;
  children?: ReactNode;
  noMarginTop?: boolean;
  showCount?: boolean;
  maxItemsCount?: number;
  onShowAll?: () => void;
  emptyText?: string;
}) {
  const wrapClass = cx(
    "finder-nav",
    `${title.toLowerCase()}-wrap`,
    isCollapsible && "finder-nav--collapsible",
    isCollapsible && isCollapsed && "finder-nav--collapsed"
  );
  const label = (
    <span>
      {title} {showCount && `(${navItems.length})`}
    </span>
  );
  const collapseButton = isCollapsible && (
    <IconButton
      className={onTitleClick ? "icon-container" : "none-link-collapsible"}
      aria-label={`${isCollapsed ? "Expand" : "Collapse"} ${title}`}
      onClick={(event) => {
        event.stopPropagation();
        onToggle?.();
      }}
    >
      <Icon
        name={isCollapsed ? "interface/right-chevron" : "interface/down-chevron"}
        className="finder-nav__collapse-control"
        size={24}
      />
      {!onTitleClick && label}
    </IconButton>
  );
  const titleContent = onTitleClick ? (
    <div
      role="link"
      tabIndex={0}
      className="pointer title-link"
      aria-label={`View all ${title}`}
      onClick={onTitleClick}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onTitleClick();
        }
      }}
    >
      {collapseButton}
      {label}
      {onAdd && (
        <IconButton
          tooltip={addTooltip}
          className="pull-right"
          onClick={(event) => {
            event.stopPropagation();
            onAdd();
          }}
        >
          <Icon name="interface/add-small" className="add-space-icon" size={24} />
        </IconButton>
      )}
    </div>
  ) : (
    <div className="w-full h-full flex --alignCenter">{isCollapsible ? collapseButton : label}</div>
  );
  const visible = navItems.slice(0, maxItemsCount);
  const hasMore = navItems.length > maxItemsCount;
  return (
    <div className={wrapClass}>
      <h4
        className={cx("finder-nav-title", noMarginTop && "no-margin-top", isCollapsible && "no-padding-left")}
        data-qa={title}
      >
        {titleContent}
      </h4>
      <div className="nav-list">
        {!isInProgress && navItems.length > 0 && (
          <div className="holder" style={{ position: "relative", minHeight: "2rem" }}>
            <ul className="visible-items">
              {visible.map((item) => (
                <FinderNavItem key={item.id} item={item} active={item.id === selectedId} onSelect={onSelect} />
              ))}
            </ul>
            {hasMore && (
              <button
                type="button"
                className="show-more-btn"
                onClick={onShowAll}
              >{`Show All (${navItems.length}) »`}</button>
            )}
          </div>
        )}
        {!isInProgress && navItems.length === 0 && emptyText && <p className="finder-nav-empty">{emptyText}</p>}
        {isInProgress && (
          <div className="loader" role="status">
            Loading…
          </div>
        )}
        {!isInProgress && children}
      </div>
    </div>
  );
}
