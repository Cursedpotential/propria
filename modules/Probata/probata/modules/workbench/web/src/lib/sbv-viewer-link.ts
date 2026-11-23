/** Deep link into the real SBV viewer (the human-messaging viewer, tool-runtime port 8085)
 * on one stored Intake generation. Matt 18:00, 2026-11-22: the SBV fork reads the stored
 * records and the Workbench opens that same viewer, not its own copied components.
 * Inputs: the exact reader selection (all four pins) and optionally one record ordinal, whose
 * conversation the viewer opens. Output: the URL, or null without an exact generation.
 * Effects: none. The viewer origin is VITE_SBV_WEB_ORIGIN, an origin only.
 * Byline: Claude Code · Opus 5.5 · 2026-11-22 (task sbvreader).
 */
import type { ContextSelection } from "./context-reader-client";

/** The tailnet address the viewer is served on today (ovh-app, tool-runtime). */
export const DEFAULT_SBV_WEB_ORIGIN = "http://100.72.169.40:8085";

export function buildSbvViewerUrl(selection: ContextSelection, recordOrdinal?: number, configuredOrigin?: string): string | null {
  if (!selection.generation_id) return null;
  let destination: URL;
  try {
    destination = new URL(configuredOrigin?.trim() || DEFAULT_SBV_WEB_ORIGIN);
  } catch {
    return null;
  }
  // The setting is an origin only: no credentials, path, query or fragment.
  if (!["http:", "https:"].includes(destination.protocol) || destination.username || destination.password
    || destination.pathname !== "/" || destination.search || destination.hash) return null;
  const params = new URLSearchParams({
    unit_id: selection.unit_id,
    occurrence_id: selection.occurrence_id,
    version_id: selection.version_id,
    generation_id: selection.generation_id,
  });
  if (recordOrdinal !== undefined && Number.isSafeInteger(recordOrdinal) && recordOrdinal > 0) params.set("record", String(recordOrdinal));
  return `${destination.origin}/?${params}`;
}
