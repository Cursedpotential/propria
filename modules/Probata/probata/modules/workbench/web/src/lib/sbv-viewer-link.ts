/** Deep link into the real SBV viewer (the human-messaging viewer, tool-runtime port 8085)
 * on one stored Intake generation. Matt 18:00, 2026-11-22: the SBV fork reads the stored
 * records and the Workbench opens that same viewer, not its own copied components.
 * Inputs: the exact reader selection (all four pins) and optionally one record ordinal, whose
 * conversation the viewer opens. Output: the URL, or null without an exact generation.
 * Effects: none. The viewer origin is VITE_SBV_WEB_ORIGIN, an origin only.
 * Byline: Claude Code · Opus 5.5 · 2026-11-22 (task sbvreader).
 */
import type { ContextSelection } from "./context-reader-client";

/** Open the same-origin table reader without a backup, run or review selection. */
export function messageTablesHref(container?: string, table?: string | null): string {
  const query = new URLSearchParams();
  if (container) query.set("container", container);
  if (table) query.set("table", table);
  return query.size ? "/sbv/?" + query : "/sbv/";
}

/** The tailnet address the viewer is served on today (ovh-app, tool-runtime). */
export const DEFAULT_SBV_WEB_ORIGIN = "http://100.72.169.40:8085";

export function buildSbvViewerUrl(
  selection: ContextSelection,
  recordOrdinal?: number,
  configuredOrigin?: string
): string | null {
  if (!selection.generation_id) return null;
  let destination: URL;
  try {
    destination = new URL(configuredOrigin?.trim() || DEFAULT_SBV_WEB_ORIGIN);
  } catch {
    return null;
  }
  // The setting is an origin only: no credentials, path, query or fragment.
  if (
    !["http:", "https:"].includes(destination.protocol) ||
    destination.username ||
    destination.password ||
    destination.pathname !== "/" ||
    destination.search ||
    destination.hash
  )
    return null;
  const params = new URLSearchParams({
    unit_id: selection.unit_id,
    occurrence_id: selection.occurrence_id,
    version_id: selection.version_id,
    generation_id: selection.generation_id,
  });
  if (recordOrdinal !== undefined && Number.isSafeInteger(recordOrdinal) && recordOrdinal > 0)
    params.set("record", String(recordOrdinal));
  return `${destination.origin}/?${params}`;
}

/** Keep the owner's Workbench session on this origin when the SBV tab submits a selection. */
export function openSbvForReview(url: string, selection: ContextSelection, workflowId: string): boolean {
  const target = new URL(url);
  const popup = window.open("about:blank", "_blank");
  if (!popup) return false;
  popup.opener = null;
  const nonce = crypto.randomUUID();
  target.hash = new URLSearchParams({ review_nonce: nonce, review_origin: window.location.origin }).toString();

  const reply = (requestId: string, body: object) =>
    popup.postMessage({ type: "propria.sbv.selection-reply", nonce, requestId, ...body }, target.origin);

  async function receive(event: MessageEvent) {
    if (event.source !== popup || event.origin !== target.origin || event.data?.nonce !== nonce) return;
    const action =
      event.data.type === "propria.sbv.select"
        ? "sbv-selection"
        : event.data.type === "propria.sbv.analysis-thread"
          ? "sbv-analysis"
          : null;
    if (!action || typeof event.data.requestId !== "string") return;
    try {
      const response = await fetch(`/api/review/runs/${encodeURIComponent(workflowId)}/${action}`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          package_id: selection.unit_id,
          occurrence_id: selection.occurrence_id,
          version_id: selection.version_id,
          generation_id: selection.generation_id,
          matter_id: event.data.matter_id,
          ...(action === "sbv-selection"
            ? {
                request_key: event.data.requestId,
                conversation_key_rule: event.data.conversation_key_rule,
                own_lines: event.data.own_lines,
                conversations: event.data.conversations,
              }
            : {
                conversation_key: event.data.conversation_key,
                conversation_key_rule: event.data.conversation_key_rule,
                offset: event.data.offset,
                page_request_key: event.data.page_request_key,
              }),
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Selection was refused");
      if (Array.isArray(result.records)) {
        for (const record of result.records) {
          if (
            typeof record.original_url === "string" &&
            record.original_url.startsWith("/api/context-reader/records/")
          ) {
            record.original_url = new URL(record.original_url, window.location.origin).href;
          }
        }
      }
      reply(event.data.requestId, { ok: true, result });
    } catch (error) {
      reply(event.data.requestId, {
        ok: false,
        error: error instanceof Error ? error.message : "Selection request failed",
      });
    }
  }
  window.addEventListener("message", receive);
  const interval = window.setInterval(() => {
    if (popup.closed) {
      window.removeEventListener("message", receive);
      window.clearInterval(interval);
    } else {
      popup.postMessage({ type: "propria.sbv.review", nonce }, target.origin);
    }
  }, 1000);
  popup.location.replace(target.href);
  return true;
}
