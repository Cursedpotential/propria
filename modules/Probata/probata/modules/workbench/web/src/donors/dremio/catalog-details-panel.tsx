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
 * Modified for the Propria Workbench (the Wiki panel is mounted over adapter data instead of a redux-loaded dataset).
 * Derived from dremio/dremio-oss dac/ui/src/pages/HomePage/components/CatalogDetailsPanel/CatalogDetailsPanel.tsx and
 * CatalogDetailsPanel.module.less (see UPSTREAM.json).
 */
import { useEffect, useRef, type ReactNode } from "react";
import { Icon, IconButton } from "./dremio-ui";
import Wiki, { type WikiCapabilities } from "./wiki";
import type { CatalogEntity, DetailColumn } from "./adapter";

/** The right-hand details panel: header with icon, name and a Close button that takes focus on open, then the Wiki (Dremio `CatalogDetailsPanel`).
 * Inputs: the entity (or loading/error state), close callback, capabilities and optional per-column renderer. Output: an `aside` landmark labelled with the entity name.
 * Effects: focuses Close when `focusOnOpen`. Choose it for the details of a container or package in the Source Package card.
 */
export default function CatalogDetailsPanel({
  entity,
  title,
  iconName,
  isLoading,
  error,
  onClose,
  focusOnOpen,
  capabilities,
  onTagClick,
  renderColumnExtra,
  columnsFooter,
  children,
}: {
  entity?: CatalogEntity;
  title: string;
  iconName: string;
  isLoading?: boolean;
  error?: string;
  onClose: () => void;
  focusOnOpen?: boolean;
  capabilities: WikiCapabilities;
  onTagClick?: (tag: string) => void;
  renderColumnExtra?: (column: DetailColumn) => ReactNode;
  columnsFooter?: ReactNode;
  children?: ReactNode;
}) {
  const closeRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (focusOnOpen) closeRef.current?.querySelector("button")?.focus();
  }, [title, focusOnOpen]);
  return (
    <aside
      aria-label={`Dataset details panel: ${title}`}
      className="catalog-details-panel flex flex-col full-height shrink-0"
    >
      <div className="catalog-details-panel__header">
        <span className="mr-05">
          <Icon name={iconName} size={24} />
        </span>
        <div className="catalog-details-panel__header-content">
          <div className="text-ellipsis pr-1 flex items-center">
            <div className="text-ellipsis" title={title}>
              {title}
            </div>
          </div>
          <div ref={closeRef}>
            <IconButton tooltip="Close details panel" onClick={onClose} className="catalog-details-panel__action-icon">
              <Icon name="interface/close-big" alt="close" size={24} />
            </IconButton>
          </div>
        </div>
      </div>
      {children}
      <div className="catalog-details-panel__content full-height flex-1 overflow-hidden">
        <Wiki
          entity={entity}
          isLoading={isLoading}
          error={error}
          isPanel
          capabilities={capabilities}
          onTagClick={onTagClick}
          renderColumnExtra={renderColumnExtra}
          columnsFooter={columnsFooter}
          className="bottomContent"
        />
      </div>
    </aside>
  );
}
