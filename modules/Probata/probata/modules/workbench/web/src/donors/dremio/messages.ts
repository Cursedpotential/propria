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
 * Modified for the Propria Workbench: the message ids the ported components use, with values taken verbatim
 * from dremio/dremio-oss dac/ui/src/locales/en.json (see UPSTREAM.json). react-intl is replaced by `formatMessage`.
 */
import messages from "./messages.en.json";

export type DremioMessageId = keyof typeof messages;

/** Look up a Dremio message by its upstream id and fill `{name}` placeholders (the `intl.formatMessage` contract used in dac/ui).
 * Inputs: an id from `locales/en.json` and optional values. Output: the verbatim upstream text. Effects: none.
 */
export function formatMessage(id: DremioMessageId, values: Record<string, string | number> = {}): string {
  return messages[id].replace(/\{(\w+)\}/g, (match, name: string) => (name in values ? String(values[name]) : match));
}
