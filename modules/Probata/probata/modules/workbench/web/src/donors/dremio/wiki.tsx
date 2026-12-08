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
 * Modified for the Propria Workbench (redux and REST fetches replaced by adapter props; markdown editing with easymde is
 * omitted because the intake contract has no wiki write route; read-mode markdown is rendered by `marked` with raw HTML
 * escaped). Derived from dremio/dremio-oss dac/ui/src/pages/ExplorePage/components/Wiki/Wiki.jsx,
 * WikiModal/WikiWrapper.tsx, Collapsible/Collapsible.tsx, DataColumns/DataColumns.tsx, ShrinkableSearch/ShrinkableSearch.tsx,
 * pages/ExplorePage/components/DataColumns/{DataColumn.jsx,HighlightedColumnName.tsx} and components/WikiEmptyState.tsx
 * (see UPSTREAM.json).
 */
import DOMPurify from "dompurify";
import { useCallback, useId, useState, type KeyboardEvent, type ReactNode } from "react";
import { Marked } from "marked";
import { cx } from "./dremio-util";
import { Icon, IconButton } from "./dremio-ui";
import { formatMessage } from "./messages";
import Labels from "./labels";
import { EmptyStateContainer } from "./catalog-listing";
import type { CatalogEntity, DetailColumn, Tone } from "./adapter";

/** One collapsible section with a chevron title, keyboard toggle (Enter/Space) and a toolbar slot (Dremio `Collapsible`).
 * Inputs: title, body, toolbar items. Output: the section; open by default. Effects: local open state only.
 */
export function Collapsible({
  title,
  body,
  toolbar = [],
  className,
  bodyClass,
  flex = true,
}: {
  title: string;
  body: ReactNode;
  toolbar?: Array<{ name: string; component: ReactNode }>;
  className?: string;
  bodyClass?: string;
  flex?: boolean;
}) {
  const [open, setOpen] = useState(true);
  const bodyId = useId();
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      setOpen((value) => !value);
    }
  };
  return (
    <div className={cx("collapsibleContainer", className)} style={flex ? { flex: open ? "1" : "0" } : undefined}>
      <div className="collapsibleTitleRow">
        <div
          className="collapsibleTitleName"
          onClick={() => setOpen((value) => !value)}
          tabIndex={0}
          role="button"
          onKeyDown={onKeyDown}
          aria-label={title}
          aria-expanded={open}
          aria-controls={bodyId}
        >
          <Icon
            name={open ? "interface/down-chevron" : "interface/up-chevron"}
            className="collapsibleChevron"
            size={24}
          />
          <div className="collapsibleTitle">{title}</div>
        </div>
        <div className="collapsibleToolbar">
          {toolbar.map((tool) => (
            <div key={tool.name} onClick={() => setOpen(true)}>
              {tool.component}
            </div>
          ))}
        </div>
      </div>
      {open && (
        <div className={bodyClass ?? "collapsibleBody"} id={bodyId}>
          {body}
        </div>
      )}
    </div>
  );
}

/** Search icon that expands into a field and shrinks back when blurred empty (Dremio `ShrinkableSearch`). */
function ShrinkableSearch({ search, tooltip }: { search: (value: string) => void; tooltip: string }) {
  const [active, setActive] = useState(false);
  return active ? (
    <div className="searchField">
      <input
        autoFocus
        type="search"
        aria-label={formatMessage("Wiki.SearchColumns")}
        placeholder={formatMessage("Wiki.SearchColumns")}
        onChange={(event) => search(event.target.value)}
        onBlur={(event) => {
          if (event.target.value.trim() === "") setActive(false);
        }}
      />
    </div>
  ) : (
    <IconButton tooltip={tooltip} onClick={() => setActive(true)} className="searchButton">
      <Icon name="interface/search" size={24} className="icon-primary" />
    </IconButton>
  );
}

/** Split a name around the search term and mark the match (Dremio `HighlightedColumnName`). */
function HighlightedColumnName({ columnName, searchTerm }: { columnName: string; searchTerm?: string }) {
  const at = searchTerm ? columnName.toLowerCase().indexOf(searchTerm.toLowerCase()) : -1;
  if (!searchTerm || at < 0)
    return (
      <div className="columnNameContent" title={columnName}>
        {columnName}
      </div>
    );
  return (
    <div className="columnNameContent" title={columnName}>
      <span>{columnName.slice(0, at)}</span>
      <span className="columnHighlight">{columnName.slice(at, at + searchTerm.length)}</span>
      <span>{columnName.slice(at + searchTerm.length)}</span>
    </div>
  );
}

/** One row of the Columns list: type icon, highlighted name, extra cells (Dremio `DataColumn`; here a package member). */
function DataColumn({ column, searchTerm, extra }: { column: DetailColumn; searchTerm?: string; extra?: ReactNode }) {
  return (
    <div className="flex items-center h-5 gap-05 columnCls">
      <Icon name="data-types/TypeText" size={20} className="icon-primary" alt="File" />
      <HighlightedColumnName columnName={column.name} searchTerm={searchTerm} />
      {extra}
    </div>
  );
}

/** The Columns list (Dremio `DataColumns`). */
function DataColumns({
  columns,
  searchTerm,
  renderExtra,
}: {
  columns: DetailColumn[];
  searchTerm?: string;
  renderExtra?: (column: DetailColumn) => ReactNode;
}) {
  return (
    <div className="wrapper">
      <div className="columnWrapper">
        {columns.map((column) => (
          <DataColumn key={column.name} column={column} searchTerm={searchTerm} extra={renderExtra?.(column)} />
        ))}
      </div>
    </div>
  );
}

/** Marked instance that never emits raw HTML, links or images from the text, so generated or user text cannot inject markup. */
const markdown = new Marked({
  async: false,
  renderer: {
    html: ({ text }) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"),
    link(token) {
      return this.parser.parseInline(token.tokens);
    },
    image: ({ text }) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"),
  },
});

/** Render wiki markdown read-only (Dremio `MarkdownEditor` in `readMode`). */
function WikiMarkdown({ text }: { text: string }) {
  const mountMarkdown = useCallback(
    (slot: HTMLDivElement | null) => {
      if (!slot) return;
      const fragment = DOMPurify.sanitize(markdown.parse(text, { async: false }), {
        USE_PROFILES: { html: true },
        RETURN_DOM_FRAGMENT: true,
      });
      slot.replaceChildren(fragment);
    },
    [text]
  );
  return <div className="wiki-markdown" ref={mountMarkdown} />;
}

export interface WikiCapabilities {
  wikiWrite: boolean;
  labelsWrite: boolean;
}

/** The dataset page for one entity: Columns, Wiki and Overview with Labels (Dremio `Wiki` + `WikiWrapper`).
 * Inputs: the adapter's `CatalogEntity`, loading/error state, layout (`isPanel` for the compact details panel), write capabilities, label click and an optional
 * per-column renderer for the Workbench status cell. Output: Columns (count, search, rows), Wiki (markdown or the empty state) and Overview (fields and labels).
 * Effects: local search and collapse state only; no edit controls appear unless `capabilities` enables them and handlers are passed.
 */
export default function Wiki({
  entity,
  isLoading,
  error,
  isPanel = false,
  capabilities,
  onTagClick,
  renderColumnExtra,
  columnsFooter,
  className,
}: {
  entity?: CatalogEntity;
  isLoading?: boolean;
  error?: string;
  isPanel?: boolean;
  capabilities: WikiCapabilities;
  onTagClick?: (tag: string) => void;
  renderColumnExtra?: (column: DetailColumn) => ReactNode;
  columnsFooter?: ReactNode;
  className?: string;
}) {
  const [searchTerm, setSearchTerm] = useState("");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  if (isLoading)
    return (
      <div className="wiki-wrapper-viewstate" role="status">
        Loading…
      </div>
    );
  if (error)
    return (
      <div className="dremio-message dremio-message--error" role="alert">
        {error}
      </div>
    );
  if (!entity) return <EmptyStateContainer title={formatMessage("Common.NoResults")} />;

  const columns = searchTerm
    ? entity.columns.filter((column) => column.name.toLowerCase().includes(searchTerm.toLowerCase()))
    : entity.columns;
  const toneClass = (tone?: Tone) => (tone ? `overview-value--${tone}` : "");

  const overview = (
    <div className={isPanel ? "dataset-wrapper-overlay" : "dataset-wrapper"}>
      <dl className="dataset-overview">
        {entity.overview.map((field) => (
          <div key={field.label} className="dataset-overview__row">
            <dt>{field.label}</dt>
            <dd className={toneClass(field.tone)}>{field.value}</dd>
          </div>
        ))}
      </dl>
      <div className="sectionItem">
        <Labels tags={entity.tags} onTagClick={onTagClick} isEditAllowed={capabilities.labelsWrite} />
      </div>
    </div>
  );
  const columnsSection = (
    <Collapsible
      className="collapsible-column-list"
      title={`${formatMessage("Common.Columns")} (${columns.length === entity.columns.length ? entity.columns.length : `${columns.length} of ${entity.columns.length}`})`}
      toolbar={[
        {
          name: "search",
          component: <ShrinkableSearch search={setSearchTerm} tooltip={formatMessage("Common.Search")} />,
        },
      ]}
      body={
        entity.columns.length > 0 ? (
          <>
            <DataColumns columns={columns} searchTerm={searchTerm} renderExtra={renderColumnExtra} />
            {columnsFooter}
          </>
        ) : (
          <div className="noColumns">{formatMessage("Wiki.NoColumn")}</div>
        )
      }
    />
  );
  const wikiSection = (
    <Collapsible
      title={formatMessage("Common.Wiki")}
      body={
        entity.wiki ? (
          <WikiMarkdown text={entity.wiki} />
        ) : (
          <EmptyStateContainer icon="interface/edit-wiki" title={formatMessage("No.Wiki.Content")} />
        )
      }
    />
  );

  if (isPanel) {
    return (
      <div className={cx("wiki-wrapper-viewstate", className)}>
        <Collapsible title={formatMessage("Wiki.DatasetOverview")} body={overview} flex={false} />
        {columnsSection}
        {wikiSection}
      </div>
    );
  }
  return (
    <div className={cx("wikiLayout", className)} data-qa="wikiSection">
      <div
        className={cx("leftColumn sectionsContainer", sidebarCollapsed && "leftColumnCollapsedRightSection")}
        data-qa="wikiWrapper"
      >
        {columnsSection}
        {wikiSection}
      </div>
      {!sidebarCollapsed ? (
        <div className="rightColumn sectionsContainer" data-qa="tagsSection">
          <div className="datasetOverviewContainer">
            <div className="sectionTitle">
              {formatMessage("Wiki.DatasetOverview")}
              <IconButton
                tooltip={formatMessage("Common.Collapse")}
                onClick={() => setSidebarCollapsed(true)}
                className="collapseButton"
              >
                <Icon name="scripts/CollapseRight" size={24} />
              </IconButton>
            </div>
            {overview}
          </div>
        </div>
      ) : (
        <div className="collapsedRightSection">
          <IconButton
            tooltip={formatMessage("Common.Expand")}
            onClick={() => setSidebarCollapsed(false)}
            className="collapseButton"
          >
            <Icon name="scripts/CollapseLeft" size={24} />
          </IconButton>
        </div>
      )}
    </div>
  );
}
