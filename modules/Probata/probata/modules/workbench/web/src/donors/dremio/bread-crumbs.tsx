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
 * Modified for the Propria Workbench (react-router Link replaced by a navigate callback, MUI Menu by a native menu,
 * "." SQL separator by "/" for B2 paths). Derived from dremio/dremio-oss dac/ui/src/components/BreadCrumbs.tsx
 * and BreadCrumbs.less (see UPSTREAM.json).
 */
import { useEffect, useState, type ReactNode } from "react";
import { cx, useClickOutside } from "./dremio-util";
import { Icon, IconButton } from "./dremio-ui";
import { formatMessage } from "./messages";

/** True when more than this many crumbs are shown, the middle ones fold into a menu (Dremio threshold). */
export const CRUMB_MENU_THRESHOLD = 3;

interface CrumbProps {
  longCrumbs: boolean;
  title: string;
  children: ReactNode;
}

/** One crumb with Dremio's `crumb`/`long-crumb` classes and a title tooltip. */
function BreadCrumbItem({ longCrumbs, title, children }: CrumbProps) {
  const minWidth = title.length < 15 ? " addMinWidth" : "";
  return (
    <div className={`${longCrumbs ? "long-crumb" : "crumb"}${minWidth}`} title={title}>
      {children}
    </div>
  );
}

/** Copy text to the clipboard and report failure instead of hiding it. */
function useCopy() {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  useEffect(() => {
    if (state === "idle") return;
    const timer = window.setTimeout(() => setState("idle"), 2000);
    return () => window.clearTimeout(timer);
  }, [state]);
  const copy = (text: string) => {
    if (!navigator.clipboard) {
      setState("failed");
      return;
    }
    navigator.clipboard.writeText(text).then(
      () => setState("copied"),
      () => setState("failed")
    );
  };
  return { state, copy };
}

/** Copy-path button (Dremio `CopyButton`), shown on row/header hover; title reports copied or failed. */
export function CopyPathButton({ text, className, tabIndex }: { text: string; className?: string; tabIndex?: number }) {
  const { state, copy } = useCopy();
  const title =
    state === "copied"
      ? "Copied"
      : state === "failed"
        ? "Copy failed: clipboard unavailable"
        : formatMessage("Path.Copy");
  return (
    <IconButton
      tooltip={title}
      tabIndex={tabIndex}
      className={cx("copy-button", className)}
      onClick={(event) => {
        event.stopPropagation();
        copy(text);
      }}
    >
      <Icon name="interface/copy" size={20} />
    </IconButton>
  );
}

/** Show a path as clickable crumbs; with more than three crumbs the middle ones fold into a "..." menu.
 * Inputs: `fullPath` segments, `onNavigate(index)` called with the index of the clicked crumb (the last crumb is plain text),
 * optional `showCopyButton`/`copyText`, `hideLastItem`, `longCrumbs` and `extraContent`. Output: the crumb row.
 * Effects: none beyond callbacks and clipboard write. Choose it for the listing header and the details panel title.
 */
export default function BreadCrumbs({
  longCrumbs = true,
  fullPath,
  onNavigate,
  hideLastItem = false,
  showCopyButton = false,
  copyText,
  extraContent,
}: {
  longCrumbs?: boolean;
  fullPath: string[];
  onNavigate?: (index: number) => void;
  hideLastItem?: boolean;
  showCopyButton?: boolean;
  copyText?: string;
  extraContent?: ReactNode;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useClickOutside<HTMLDivElement>(() => setMenuOpen(false));
  const lastIndex = fullPath.length - 1;
  const crumbs = fullPath.map((segment, index) =>
    index === lastIndex ? (
      <span key={`${segment}${index}`} aria-current="page">
        {segment}
      </span>
    ) : (
      <button type="button" className="crumb-link" key={`${segment}${index}`} onClick={() => onNavigate?.(index)}>
        {segment}
      </button>
    )
  );
  const shown = hideLastItem ? crumbs.slice(0, -1) : crumbs;
  const names = hideLastItem ? fullPath.slice(0, -1) : fullPath;
  const containerClasses = longCrumbs ? "Breadcrumbs" : "Breadcrumbs shortMaxWidth";

  const renderPath = () => {
    if (shown.length > CRUMB_MENU_THRESHOLD) {
      const hidden = shown.slice(1, -2);
      return (
        <>
          <BreadCrumbItem longCrumbs={longCrumbs} title={names[0]}>
            {shown[0]}
          </BreadCrumbItem>
          {longCrumbs ? (
            <div className="icon-container" ref={menuRef}>
              <span className="spacing">/</span>
              <IconButton
                aria-label="Nested folders"
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((open) => !open)}
                className="icon-container-breadcrumb-more"
              >
                <Icon name="interface/more" size={20} />
              </IconButton>
              <span className="spacing">/</span>
              {menuOpen && (
                <div className="paper" id="crumb-menu" role="menu">
                  {hidden.map((item, index) => (
                    <div
                      key={index}
                      role="menuitem"
                      className="menu-crumb"
                      title={names[index + 1]}
                      onClick={() => setMenuOpen(false)}
                    >
                      {item}
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div>
              {" "}
              /
              <button type="button" className="crumb-link" onClick={() => setMenuOpen((open) => !open)}>
                {" "}
                ...{" "}
              </button>
              /
            </div>
          )}
          <BreadCrumbItem longCrumbs={longCrumbs} title={names[names.length - 2]}>
            {shown[shown.length - 2]}
          </BreadCrumbItem>
          <span className={longCrumbs ? "spacing" : ""}>/</span>
          <BreadCrumbItem longCrumbs={longCrumbs} title={names[names.length - 1]}>
            {shown[shown.length - 1]}
          </BreadCrumbItem>
        </>
      );
    }
    return (
      <>
        {shown.map((item, index) => (
          <span key={index} className="crumb-fragment">
            <BreadCrumbItem longCrumbs={longCrumbs} title={names[index]}>
              {item}
            </BreadCrumbItem>
            {index < shown.length - 1 && <span>/</span>}
          </span>
        ))}
      </>
    );
  };

  return (
    <div className="BreadcrumbsWrapper">
      <nav aria-label="Path" className={containerClasses}>
        {renderPath()}
      </nav>
      {extraContent && <div className="margin-left">{extraContent}</div>}
      {fullPath.length > 0 && showCopyButton && <CopyPathButton text={copyText ?? fullPath.join("/")} />}
    </div>
  );
}
