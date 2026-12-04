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
 * Modified for the Propria Workbench. Derived from dremio/dremio-oss dac/ui/src/pages/HomePage/components/TagList.jsx,
 * pages/ExplorePage/components/TagsEditor/Tag.jsx, pages/HomePage/components/modals/TagsModal/TagsModal.jsx and
 * dac/ui-lib/components/utilities/{useOverflowIndex,findOverflowIndex}.ts (see UPSTREAM.json).
 */
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type MouseEvent,
  type Ref,
} from "react";
import { cx } from "./dremio-util";
import { Icon } from "./dremio-ui";

export interface TagProps {
  text: string;
  readonly?: boolean;
  className?: string;
  isSelected?: boolean;
  daqa?: string;
  /** true: use the text as the title; false: no title; string: that title. */
  title?: boolean | string;
  onClick?: (() => void) | null;
  deleteHandler?: ((event: MouseEvent) => void) | null;
  onRef?: Ref<HTMLDivElement>;
  style?: CSSProperties;
}

/** Render one label pill, optionally clickable and deletable (Dremio `Tag`).
 * Inputs: the text and optional click/delete handlers. Output: a pill; the delete icon shows only when a delete handler is given and the pill is not readonly.
 * Effects: none beyond the handlers. Choose it for any label shown next to a name.
 */
export function Tag({
  text,
  readonly,
  className,
  isSelected,
  daqa,
  title = true,
  onClick,
  deleteHandler,
  onRef,
  style,
}: TagProps) {
  const isDeletable = !readonly && !!deleteHandler;
  const resolvedTitle = title ? (title === true ? text : title) : undefined;
  return (
    <div
      className={cx("tag", isDeletable && "deletable", isSelected && "selected", onClick && "clickable", className)}
      onClick={onClick ?? undefined}
      data-qa={daqa}
      title={resolvedTitle}
      ref={onRef}
      style={style}
    >
      <span className="text-wrapper tag__textWrapper">
        <span className="text">{text}</span>
      </span>
      {isDeletable && (
        <span
          className="delete-button"
          role="button"
          aria-label="Delete"
          tabIndex={-1}
          onClick={(event) => {
            event.stopPropagation();
            deleteHandler?.(event);
          }}
        >
          <Icon name="interface/close-big" size={14} />
        </span>
      )}
    </div>
  );
}

/** Index of the first child whose right edge passes the parent's right edge, or undefined (Dremio `findOverflowIndex`). */
function findOverflowIndex(parent: Element): number | undefined {
  const parentRight = Math.ceil(parent.getBoundingClientRect().right);
  const children = parent.children;
  for (let i = 0; i < parent.childElementCount; i++) {
    const child = children.item(i);
    if (child && Math.floor(child.getBoundingClientRect().right) > parentRight) return i;
  }
  return undefined;
}

/** Track the first overflowing child of a container (Dremio `useOverflowIndex`): recalculated when the container resizes or its children change. */
function useOverflowIndex(
  ref: React.RefObject<HTMLElement | null>,
  dependency: unknown
): [number | undefined, HTMLElement | null] {
  const [state, setState] = useState<{ index: number | undefined; element: HTMLElement | null }>({
    index: undefined,
    element: null,
  });
  const recalc = useCallback(() => {
    const parent = ref.current;
    if (!parent) return;
    const index = findOverflowIndex(parent);
    const element = index ? (parent.children.item(index) as HTMLElement | null) : null;
    setState((previous) =>
      previous.index === (index || undefined) && previous.element === element
        ? previous
        : { index: index || undefined, element }
    );
  }, [ref]);
  useLayoutEffect(() => {
    recalc();
  }, [recalc, dependency]);
  useEffect(() => {
    const parent = ref.current;
    if (!parent || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => recalc());
    observer.observe(parent);
    return () => observer.disconnect();
  }, [ref, recalc]);
  return [state.index, state.element];
}

/** Show label pills in one row; pills that do not fit are hidden and a "..." pill opens a list of the rest (Dremio `TagList` + `TagsModal`).
 * Inputs: the tag strings, an optional click handler (Dremio starts a search with the tag) and style. Output: the row.
 * Effects: measures its own width; opens a local popover. Choose it in the contents table and anywhere labels are listed.
 */
export function TagList({
  className,
  style,
  tags,
  onTagClick,
}: {
  className?: string;
  style?: CSSProperties;
  tags: string[];
  onTagClick?: (tag: string) => void;
}) {
  const parentRef = useRef<HTMLDivElement>(null);
  const [overflowIndex, overflowedElement] = useOverflowIndex(parentRef, tags.join("\u0000"));
  const [open, setOpen] = useState(false);
  const rest = overflowIndex ? tags.slice(overflowIndex) : [];
  return (
    <div className={cx(className, "tag-list")} style={style} ref={parentRef}>
      {tags.map((tag, i) => (
        <Tag
          key={tag}
          onClick={onTagClick ? () => onTagClick(tag) : null}
          className="tag tag-list__tag"
          text={tag}
          title
          style={overflowIndex !== undefined && i >= overflowIndex ? { visibility: "hidden" } : undefined}
        />
      ))}
      {overflowIndex !== undefined && overflowedElement && (
        <span style={{ position: "absolute", left: overflowedElement.offsetLeft }}>
          <Tag
            key="moreTags"
            text="..."
            title={rest.join(", ")}
            className="tag"
            onClick={() => setOpen((value) => !value)}
          />
          {open && (
            <div className="tag-overflow-popover" data-qa="tagOverflowPopover" role="menu">
              {rest.map((tag) => (
                <div key={tag} role="menuitem">
                  <Tag
                    text={tag}
                    className="tag"
                    onClick={
                      onTagClick
                        ? () => {
                            setOpen(false);
                            onTagClick(tag);
                          }
                        : null
                    }
                  />
                </div>
              ))}
            </div>
          )}
        </span>
      )}
    </div>
  );
}
