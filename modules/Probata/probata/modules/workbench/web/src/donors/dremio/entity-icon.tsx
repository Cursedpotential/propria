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
 * Modified for the Propria Workbench (no redux, no source-type icon table; ARCHIVE added). Derived from
 * dremio/dremio-oss dac/ui/src/pages/HomePage/components/EntityIcon.jsx and dac/ui/src/utils/iconUtils.js
 * (see UPSTREAM.json).
 */
import type { CSSProperties } from "react";
import { Icon } from "./dremio-ui";

/** Icon name for an entity type, with the same switch as Dremio's `getIconByEntityType` (ARCHIVE is a Propria addition). */
export function getIconByEntityType(type: string | undefined, isSpaceLocked = false): string {
  switch (type && type.toUpperCase()) {
    case "DATASET":
    case "VIRTUAL":
    case "VIRTUAL_DATASET":
      return "entities/dataset-view";
    case "PHYSICALDATASET":
    case "PHYSICAL_DATASET":
    case "PHYSICAL":
    case "TABLE":
      return "entities/dataset-table";
    case "SPACE":
      return isSpaceLocked ? "entities/space-locked" : "entities/space";
    case "HOME":
      return "entities/home";
    case "FILE":
      return "entities/empty-file";
    case "PHYSICAL_DATASET_SOURCE_FILE":
    case "PHYSICAL_DATASET_HOME_FILE":
      return "entities/dataset-table";
    case "PHYSICAL_DATASET_SOURCE_FOLDER":
      return "entities/purple-folder";
    case "FOLDER":
      return "entities/blue-folder";
    case "ARCHIVE":
    case "OTHERS":
      return "entities/dataset-other";
    default:
      return "entities/empty-file";
  }
}

/** Source icon for a status: good, bad or degraded (Dremio `STATUSES_ICON_POSTFIX`). */
export function getSourceStatusIcon(status: string | null | undefined): string {
  return `entities/datalake-source${status === "bad" ? "-bad" : status === "degraded" ? "-degraded" : ""}`;
}

/** Alt text for an entity type (Dremio `getIconAltTextByEntityType`, reduced to the types the adapter emits). */
export function iconAltText(type: string | undefined): string {
  switch (type && type.toUpperCase()) {
    case "SOURCE":
      return "Source";
    case "SPACE":
      return "Container";
    case "HOME":
      return "Home";
    case "FOLDER":
      return "Folder";
    case "VIRTUAL_DATASET":
      return "Package";
    case "ARCHIVE":
      return "Archive";
    case "FILE":
      return "File";
    default:
      return "";
  }
}

/** Draw the icon for a tree or listing row (Dremio `PureEntityIcon`).
 * Inputs: entity type, optional source status and size style. Output: the transplanted Dremio dark-theme icon.
 * Effects: none. Choose it wherever a row names an entity.
 */
export function PureEntityIcon({
  entityType,
  sourceStatus,
  style,
  locked = false,
}: {
  entityType: string;
  sourceStatus?: string | null;
  style?: CSSProperties & { width?: number; height?: number };
  locked?: boolean;
}) {
  const isSource = entityType.toLowerCase() === "source";
  const name = isSource ? getSourceStatusIcon(sourceStatus) : getIconByEntityType(entityType, locked);
  return (
    <div className="dremio-icon-label mr-05">
      <Icon name={name} size={style?.width ?? 24} alt={iconAltText(entityType)} />
    </div>
  );
}
