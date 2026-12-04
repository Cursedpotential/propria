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
 * Modified for the Propria Workbench (Immutable tags replaced by arrays, @mantine useClickOutside by a local hook, the
 * `AdditionalLabelControls` injection point dropped). The key handling, uniqueness check and edit flow are Dremio's.
 * Derived from dremio/dremio-oss dac/ui/src/pages/ExplorePage/components/Wiki/Labels/Labels.tsx and Labels.module.less
 * (see UPSTREAM.json).
 */
import { useRef, useState, type ChangeEvent, type KeyboardEvent } from "react";
import { cx, useClickOutside } from "./dremio-util";
import { Icon, IconButton, Spinner } from "./dremio-ui";
import { Tag, TagList } from "./tag-list";
import { formatMessage } from "./messages";

interface LabelsProps {
  tagsSaving?: boolean;
  tags: string[];
  className?: string;
  /** If not provided, the input for new labels is not shown. */
  onAddTag?: (tagName: string) => void;
  /** If not provided, the x button on labels is not shown. */
  onRemoveTag?: (tagName: string) => Promise<unknown>;
  onTagClick?: (tagName: string) => void;
  /** Called when a label is added or removed. */
  onChange?: () => void;
  isEditAllowed?: boolean;
}

/** Show a node's labels, and edit them when allowed (Dremio `Labels`/`TagsView`).
 * Inputs: the labels, add/remove handlers (their presence enables editing), a click handler and `isEditAllowed`.
 * Output: label pills with an Edit icon; in edit mode an input where Enter or Tab adds, the x or Backspace/Delete removes, arrows/Home/End move between
 * pills, Escape closes, labels are unique case-insensitively and capped at 128 characters; "No Label" when empty.
 * Effects: calls the handlers only. Choose it in the details panel overview; until the BFF has a label write route no handler is passed and it is read-only.
 */
export default function Labels({
  tags,
  className,
  onAddTag,
  onRemoveTag,
  onTagClick,
  onChange,
  isEditAllowed,
  tagsSaving,
}: LabelsProps) {
  const [value, setValue] = useState("");
  const [selectedTagIndex, setSelectedTagIndex] = useState(-1);
  const [hasError, setHasError] = useState(false);
  const [editEnabled, setEditEnabled] = useState(false);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const tagsContainerRef = useRef<HTMLDivElement | null>(null);
  const ref = useClickOutside<HTMLDivElement>(() => {
    setEditEnabled(false);
    setHasError(false);
  });

  const showInputField = () => !!onAddTag;
  const areTagsFocused = () => selectedTagIndex >= 0;
  const notifyChange = () => onChange?.();

  const addTag = (newTag: string) => {
    if (!newTag.trim()) return;
    const isDuplicateTag = tags.find((tag) => tag.toLowerCase() === newTag.toLowerCase());
    if (!isDuplicateTag) {
      onAddTag?.(newTag);
      notifyChange();
    }
    setValue("");
    setHasError(Boolean(isDuplicateTag));
    setEditEnabled(false);
  };

  const setInputPosition = (position: number) => {
    if (!showInputField() || !inputRef.current) return;
    inputRef.current.focus();
    inputRef.current.selectionStart = inputRef.current.selectionEnd = position;
  };

  /** Move the cursor inside the pill row; past the last pill it lands in the input (Dremio `moveCursorToTags`). */
  const moveCursorToTags = (positionOrOffset: number, { isRelative = false } = {}) => {
    const count = tags.length;
    const cursorPosition = isRelative ? selectedTagIndex + positionOrOffset : positionOrOffset;
    const focusInput = showInputField() && (count === 0 || count <= cursorPosition);
    setSelectedTagIndex(focusInput ? -1 : Math.min(Math.max(cursorPosition, 0), count - 1));
    if (focusInput) {
      // Dremio defers this: set synchronously the cursor lands in position two.
      window.setTimeout(() => setInputPosition(0), 0);
    } else {
      if (showInputField()) inputRef.current?.blur();
      tagsContainerRef.current?.focus();
    }
  };

  const removeTag = async (index: number, selectNext?: boolean) => {
    if (onRemoveTag) await onRemoveTag(tags[index]);
    moveCursorToTags(selectNext ? index : index - 1);
    setHasError(false);
    notifyChange();
  };

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const tagsFocused = areTagsFocused();
    let preventDefault = false;
    switch (event.key) {
      case "Escape":
        setEditEnabled(false);
        setHasError(false);
        break;
      case "Enter":
        addTag(value);
        break;
      case "Tab":
        if (value) {
          preventDefault = true;
          addTag(value);
        }
        break;
      case "Home":
      case "ArrowUp":
        moveCursorToTags(0);
        break;
      case "End":
      case "ArrowDown":
        if (showInputField()) setInputPosition(inputRef.current?.value.length ?? 0);
        else moveCursorToTags(tags.length - 1);
        break;
      case "ArrowLeft":
        if (tagsFocused) moveCursorToTags(-1, { isRelative: true });
        else if (showInputField() && inputRef.current?.selectionStart === 0) moveCursorToTags(tags.length - 1);
        break;
      case "ArrowRight":
        if (tagsFocused) moveCursorToTags(1, { isRelative: true });
        break;
      case "Backspace":
        if (tagsFocused) void removeTag(selectedTagIndex);
        else if (showInputField() && inputRef.current?.selectionStart === 0 && inputRef.current?.selectionEnd === 0)
          moveCursorToTags(tags.length - 1);
        break;
      case "Delete":
        if (tagsFocused) void removeTag(selectedTagIndex, true);
        break;
      default:
        break;
    }
    if (preventDefault) event.preventDefault();
  };

  const onEditClick = () => {
    setEditEnabled(true);
    window.setTimeout(() => inputRef.current?.focus(), 300);
  };

  return (
    <div aria-label="Dataset labels" className={!editEnabled && tags.length === 0 ? "flex --alignCenter" : ""}>
      {(!isEditAllowed || !editEnabled) && tags.length > 0 ? (
        <TagList tags={tags} className="tagSearch" onTagClick={onTagClick} />
      ) : (
        !editEnabled && <div className="noTags">{formatMessage("Wiki.NoLabel")}</div>
      )}
      <div
        className={cx(editEnabled && "labels-container", className)}
        tabIndex={showInputField() && editEnabled ? 0 : -1}
        onKeyDown={onKeyDown}
        ref={tagsContainerRef}
        data-qa="tagsContainer"
      >
        <div ref={ref} className="color-faded">
          {isEditAllowed &&
            editEnabled &&
            tags.map((tag, index) => (
              <span key={`w_${index}`} className="tagWrapper">
                <Tag
                  key={`tag_${index}`}
                  className={cx("tagElement", selectedTagIndex === index && "tagElementFocused")}
                  text={tag}
                  daqa={`tag-pill-${tag}`}
                  deleteHandler={
                    onRemoveTag && editEnabled
                      ? () => {
                          void removeTag(index);
                        }
                      : null
                  }
                  onClick={() => onTagClick?.(tag)}
                />
              </span>
            ))}
          {isEditAllowed && !editEnabled && (
            <div className="flex">
              {!tagsSaving ? (
                <IconButton
                  tooltip={formatMessage("Common.Edit")}
                  onClick={onEditClick}
                  className="gutter-left editTag"
                  data-qa="edit-labels"
                >
                  <Icon name="interface/edit" className="editTagsIcon" size={24} />
                </IconButton>
              ) : (
                <div className="h-full flex items-center">
                  <Spinner style={{ width: 26, height: 26 }} />
                </div>
              )}
            </div>
          )}
          {showInputField() && editEnabled && (
            <input
              disabled={tagsSaving}
              type="text"
              tabIndex={0}
              ref={inputRef}
              className="labels-input"
              aria-label="New label"
              value={value}
              maxLength={128}
              onChange={(event: ChangeEvent<HTMLInputElement>) => {
                event.stopPropagation();
                setValue(event.target.value);
              }}
              onFocus={() => setSelectedTagIndex(-1)}
            />
          )}
        </div>
      </div>
      {showInputField() && hasError && (
        <p className="uniqueTagsError" role="alert">
          {formatMessage("Catalog.Tags.UniqueTags")}
        </p>
      )}
    </div>
  );
}
