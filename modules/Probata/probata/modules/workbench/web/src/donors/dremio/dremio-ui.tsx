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
 * Modified for the Propria Workbench: stands in for the dremio-ui-lib primitives (<dremio-icon>, IconButton,
 * Spinner) that dac/ui components import. Icons are the real dac/ui-lib/icons/dremio-dark SVGs from
 * dremio/dremio-oss (see UPSTREAM.json); the buttons are minimal local equivalents.
 */
import DOMPurify from "dompurify";
import { useCallback, type ButtonHTMLAttributes, type CSSProperties, type ReactNode } from "react";
import { cx, iconSvg } from "./dremio-util";

const iconFragments = new Map<string, DocumentFragment>();

/** Render a transplanted Dremio dark-theme icon by its upstream name (the `<dremio-icon name>` contract).
 * Inputs: `name` like `entities/space`, optional size in px and `alt` for assistive text. Output: an inline SVG that
 * inherits `currentColor` for the monochrome interface icons. Effects: none. Choose it wherever dac/ui used `<dremio-icon>`.
 */
export function Icon({
  name,
  size = 24,
  alt,
  className,
  style,
}: {
  name: string;
  size?: number;
  alt?: string;
  className?: string;
  style?: CSSProperties;
}) {
  const svg = iconSvg(name);
  const mountIcon = useCallback(
    (slot: HTMLSpanElement | null) => {
      if (!slot) return;
      if (!svg) {
        slot.replaceChildren();
        return;
      }
      let fragment = iconFragments.get(svg);
      if (!fragment) {
        fragment = DOMPurify.sanitize(svg, {
          USE_PROFILES: { svg: true, svgFilters: true },
          RETURN_DOM_FRAGMENT: true,
        });
        iconFragments.set(svg, fragment);
      }
      slot.replaceChildren(fragment.cloneNode(true));
    },
    [svg]
  );
  return (
    <span
      ref={mountIcon}
      className={cx("dremio-icon", className)}
      role={alt ? "img" : undefined}
      aria-label={alt}
      aria-hidden={alt ? undefined : true}
      style={{ inlineSize: size, blockSize: size, ...style }}
      data-icon={name}
    />
  );
}

/** Icon-only button with a title tooltip (the dremio-ui-lib `IconButton` contract: `tooltip`, `onClick`, `className`).
 * Inputs: a tooltip string, which is also the accessible name, and the icon as children. Effects: none beyond onClick.
 */
export function IconButton({
  tooltip,
  className,
  children,
  ...rest
}: { tooltip?: string; className?: string; children: ReactNode } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      title={tooltip}
      aria-label={rest["aria-label"] ?? tooltip}
      className={cx("dremio-icon-button", className)}
      {...rest}
    >
      {children}
    </button>
  );
}

/** Loading spinner using the transplanted `interface/spinner` icon. */
export function Spinner({ style }: { style?: CSSProperties }) {
  return (
    <span className="dremio-spinner" role="status" aria-label="Loading" style={style}>
      <Icon name="interface/spinner" size={24} />
    </span>
  );
}
