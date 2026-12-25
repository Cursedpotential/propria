import type { PreviewSelection } from "@/lib/source-message-preview-client";
import {
  nativeChatGPTHref,
  parseNativeChatGPTLocation,
  type NativeChatGPTSelection,
} from "@/lib/native-chatgpt-location";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";

export type WorkspaceNativeLocation = ReturnType<typeof parseNativeChatGPTLocation>;

export type WorkspaceSection =
  | "package"
  | "metadata"
  | "provenance"
  | "viewer"
  | "context"
  | "chat"
  | "chunks"
  | "timeline"
  | "geo"
  | "graph"
  | "claims"
  | "workflow"
  | "media"
  | "document"
  | "endpoints";

const sectionViews: Record<WorkspaceSection, string> = {
  package: "units",
  metadata: "metadata",
  provenance: "provenance",
  viewer: "messages",
  context: "context",
  chat: "chat",
  chunks: "knowledge",
  timeline: "timeline",
  geo: "geo",
  graph: "graph",
  claims: "claims",
  workflow: "process",
  media: "media",
  document: "reader",
  endpoints: "endpoints",
};
const sourcesParams = ["source_mode", "catalog", "studio_view", "studio_container", "studio_root", "studio_path"];

/** These modules read their own system/Analysis datasets, not the current reader. */
export function isSystemSection(section: WorkspaceSection | null): boolean {
  return (
    section === "endpoints" ||
    section === "geo" ||
    section === "graph" ||
    section === "timeline" ||
    section === "claims" ||
    section === "media"
  );
}

function explicitSection(view: string | null): WorkspaceSection | undefined {
  return (Object.entries(sectionViews) as [WorkspaceSection, string][]).find(([, value]) => value === view)?.[0];
}

/** A catalog or raw-message deep link is a reader, not the ordinary Messages module. */
export function messageReaderLinked(params: URLSearchParams): boolean {
  return (
    params.get("view") === "reader" ||
    [
      "context_unit",
      "raw_message_source",
      "occurrence",
      "version",
      "generation",
      "package",
      "preview_handle",
      "resource",
      "unit",
    ].some((key) => params.has(key))
  );
}

/** Resolve explicit workspace navigation before retained Sources query parameters.
 * An invalid source fails closed in a reader, never in an unrelated system module.
 */
export function workspaceSection(params: URLSearchParams, sourceKind?: string): WorkspaceSection | null {
  const view = params.get("view");
  if (view === "overview") return null;
  const explicit = explicitSection(view);
  if (
    explicit &&
    view !== "reader" &&
    (isSystemSection(explicit) ||
      explicit === "viewer" ||
      explicit === "package" ||
      explicit === "workflow" ||
      explicit === "chat")
  )
    return explicit;
  const native = parseNativeChatGPTLocation(params);
  if (native.kind === "invalid") return "context";
  if (native.kind === "selected" && view === "reader") return "context";
  if (view === "reader")
    return sourceKind === "ai_conversation"
      ? "context"
      : sourceKind && sourceKind !== "human_messaging"
        ? "document"
        : "viewer";
  if (explicit) return explicit;
  if (native.kind === "selected") return "context";
  if (params.has("source_selection") || sourcesParams.some((key) => params.has(key))) return "package";
  return params.has("package") || params.has("preview_handle") || params.has("resource") ? "chunks" : null;
}

/** Name one explicit module view without dropping source, workflow or selection pins. */
export function workspaceView(section: WorkspaceSection | null): string {
  return section ? sectionViews[section] : "overview";
}

/** Native pins are an independent identity; explicit invalid pins also suppress every legacy fallback. */
export function workspaceLocation(params: URLSearchParams): {
  native: WorkspaceNativeLocation;
  legacyParams: URLSearchParams;
} {
  const native = parseNativeChatGPTLocation(params);
  const view = params.get("view");
  const section = explicitSection(view);
  // Native AI reader pins must never activate a human-message viewer or package process.
  // Keep exact source deep links in the readers, but suppress unrelated stale pins here.
  if (
    (section && view !== "reader" && isSystemSection(section)) ||
    (native.kind !== "none" && (section === "viewer" || section === "package" || section === "workflow"))
  ) {
    const current = new URLSearchParams([...params].filter(([key]) => key.startsWith("tl_")));
    if (view) current.set("view", view);
    const chat = params.get("chat");
    if (chat) current.set("chat", chat);
    return { native: { kind: "none" }, legacyParams: current };
  }
  return { native, legacyParams: native.kind === "none" ? params : new URLSearchParams() };
}

/** Reader position and mode stay within one native source session; changing its generation starts a new one. */
export function workspaceNativeSessionKey(native: WorkspaceNativeLocation): string | null {
  if (native.kind === "none") return null;
  return native.kind === "selected"
    ? JSON.stringify(["native", native.selection.unitId, native.selection.memberId, native.selection.generationId])
    : "invalid-native-selection";
}

function nativeWorkspaceHref(selection: NativeChatGPTSelection, returnTo: string | undefined, view: string): string {
  const reader = nativeChatGPTHref(selection, returnTo);
  const next = new URLSearchParams(reader.slice(reader.indexOf("?") + 1));
  next.set("view", view);
  return `/workspace?${next}`;
}

/** Open/back keeps exact native pins and the validated return target, excluding conflicting legacy coordinates. */
export function workspaceHref(params: URLSearchParams, section: WorkspaceSection | null): string {
  const native = parseNativeChatGPTLocation(params);
  if (native.kind === "selected") return nativeWorkspaceHref(native.selection, native.returnTo, workspaceView(section));
  if (native.kind === "invalid") {
    const next = new URLSearchParams([...params].filter(([key]) => key.startsWith("native_")));
    next.set("view", workspaceView(section));
    return `/workspace?${next}`;
  }
  return intakeWorkspaceHref(params, { view: workspaceView(section) }, "/workspace");
}

/** Ordinary module navigation starts independent of the reader. Browser Back retains the prior exact URL.
 * Source-local actions use workspaceHref instead; that method deliberately preserves their reader pins.
 */
export function workspaceNavigationHref(params: URLSearchParams, section: WorkspaceSection | null): string {
  if (
    section === "chat" ||
    section === "context" ||
    section === "metadata" ||
    section === "provenance" ||
    section === "document"
  ) {
    const { legacyParams, native } = workspaceLocation(params);
    const href = workspaceHref(native.kind === "none" ? legacyParams : params, section);
    const next = new URLSearchParams(href.slice(href.indexOf("?") + 1));
    const chat = params.get("chat");
    if (chat) next.set("chat", chat);
    return `/workspace?${next}`;
  }
  const next = new URLSearchParams({ view: workspaceView(section) });
  const chat = params.get("chat");
  if (chat) next.set("chat", chat);
  // Sources owns its own browsing state, and a repeat click there must not reset that state.
  if (section === "package" && params.get("view") === "units" && parseNativeChatGPTLocation(params).kind === "none")
    return workspaceHref(params, section);
  if (section === "viewer" && params.get("mw_legacy") === "1") next.set("mw_legacy", "1");
  return `/workspace?${next}`;
}

/** Apply a native reader position without losing the current workspace view or validated source return. */
export function workspaceNativeSelectionHref(params: URLSearchParams, selection: NativeChatGPTSelection): string {
  const native = parseNativeChatGPTLocation(params);
  return nativeWorkspaceHref(
    selection,
    native.kind === "selected" ? native.returnTo : undefined,
    params.get("view") || "context"
  );
}

/** Accept a raw-message source only with the original inspection service's complete version pins.
 * Inputs: URL coordinates. Output: an exact bounded-preview selection or null. Effects: none; never invents a version.
 */
export function rawMessageSelection(params: URLSearchParams): PreviewSelection | null {
  const source_ref = params.get("raw_message_source");
  const root_id = params.get("root");
  const key = params.get("key");
  const etag = params.get("etag");
  const provider_version_id = params.get("source_version");
  const bytes = params.get("bytes");
  const byte_length = bytes !== null && /^\d+$/.test(bytes) ? Number(bytes) : NaN;
  if (
    !source_ref ||
    !root_id ||
    !key ||
    !etag ||
    !provider_version_id ||
    provider_version_id === "null" ||
    !Number.isSafeInteger(byte_length) ||
    byte_length < 0
  )
    return null;
  return { source_ref, root_id, key, etag, provider_version_id, byte_length };
}

/** Read an exact native record ordinal, preserving ordinal zero and rejecting malformed values. */
export function workspaceRecordOrdinal(params: URLSearchParams): number | undefined {
  const raw = params.get("record");
  const value = raw !== null && /^\d+$/.test(raw) ? Number(raw) : NaN;
  return Number.isSafeInteger(value) ? value : undefined;
}
