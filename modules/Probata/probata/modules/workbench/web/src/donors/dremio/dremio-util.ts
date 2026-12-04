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
 * Modified for the Propria Workbench: small helpers that dac/ui took from clsx, dremio-ui-lib and
 * @mantine/hooks (class joining, icon lookup, click-outside), reimplemented locally for React 19.
 * Icons are the real dac/ui-lib/icons/dremio-dark SVGs from dremio/dremio-oss (see UPSTREAM.json).
 */
import { useEffect, useRef } from "react";

const icons = import.meta.glob("./icons/*.svg", { query: "?raw", import: "default", eager: true }) as Record<
  string,
  string
>;

/** Join class names, skipping falsy values (the role `clsx` plays in dac/ui). */
export function cx(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}

/** Return the raw SVG for a Dremio icon name such as `interface/right-chevron`, or null when it was not transplanted. */
export function iconSvg(name: string): string | null {
  return icons[`./icons/${name.replace("/", "__")}.svg`] ?? null;
}

/** Call `handler` when a pointer press lands outside the returned ref's element (replaces @mantine/hooks `useClickOutside`). */
export function useClickOutside<T extends HTMLElement>(handler: () => void) {
  const ref = useRef<T>(null);
  const latest = useRef(handler);
  useEffect(() => {
    latest.current = handler;
  });
  useEffect(() => {
    const listener = (event: MouseEvent | TouchEvent) => {
      if (ref.current && event.target instanceof Node && !ref.current.contains(event.target)) latest.current();
    };
    document.addEventListener("mousedown", listener);
    document.addEventListener("touchstart", listener);
    return () => {
      document.removeEventListener("mousedown", listener);
      document.removeEventListener("touchstart", listener);
    };
  }, []);
  return ref;
}
