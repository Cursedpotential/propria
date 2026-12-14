import { useState } from "react";
import { Icon } from "@/donors/dremio/dremio-ui";
import { cx } from "@/donors/dremio/dremio-util";
import type { IntakeManifest, MemberStatus, ProcessRoute } from "@/lib/intake-client";
import { shortId } from "@/lib/intake-selection";
import { S, manifestText, noRouteText } from "./intake-strings";

/** Copy a value to the clipboard and say so. A failure is shown, not swallowed. */
export function CopyValue({ value, label }: { value: string; label: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const copy = () => {
    if (!navigator.clipboard) {
      setState("failed");
      return;
    }
    navigator.clipboard.writeText(value).then(
      () => setState("copied"),
      () => setState("failed")
    );
    window.setTimeout(() => setState("idle"), 2000);
  };
  return (
    <button
      type="button"
      className="intake-copy"
      onClick={copy}
      aria-label={`Copy ${label}`}
      title={state === "failed" ? "Copy failed: clipboard unavailable" : `Copy ${label}`}
    >
      <Icon name="interface/copy" size={16} />
      {state === "copied" ? <span>copied</span> : null}
    </button>
  );
}

/** Show an identifier as its first eight characters with a copy-full button (B2 version, workflow id, package id).
 * Inputs: the full id and what it is. Output: `abcd1234` plus copy. Effects: clipboard write on click. Choose it wherever the surface names an id.
 */
export function ShortId({ id, label }: { id: string | undefined; label: string }) {
  if (!id) return null;
  return (
    <span className="intake-shortid">
      <code title={id}>{shortId(id)}</code>
      <CopyValue value={id} label={label} />
    </span>
  );
}

/** Inline slashed-circle icon for "missing"; Dremio's icon set has no equivalent. */
function SlashedCircle() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <circle cx="8" cy="8" r="6" stroke="currentColor" strokeWidth="1.5" />
      <path d="M3.8 12.2 12.2 3.8" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

/** Show a member's ok/changed/missing status as icon plus text, never colour alone.
 * Inputs: the status, its recorded B2 version and, for "changed", the current version. Output: ok = muted slate + check; changed = primary + delta;
 * missing = destructive + slashed circle (no green, no amber). Effects: none; the new version is in the title and text for hover and focus.
 * Choose it in every member table.
 */
export function MemberStatusCell({
  status,
  b2Version,
  currentVersion,
}: {
  status: MemberStatus;
  b2Version?: string;
  currentVersion?: string;
}) {
  const text = status === "ok" ? S.memberOk : status === "changed" ? S.memberChanged : S.memberMissing;
  const detail =
    status === "changed"
      ? `Recorded ${shortId(b2Version)}${currentVersion ? `, now ${shortId(currentVersion)}` : ""}`
      : status === "missing"
        ? `Recorded ${shortId(b2Version)}`
        : undefined;
  return (
    <span className={cx("member-status", `member-status--${status}`)} title={detail} tabIndex={detail ? 0 : undefined}>
      {status === "ok" ? (
        <Icon name="interface/check" size={16} />
      ) : status === "changed" ? (
        <span className="member-status__delta" aria-hidden="true">
          Δ
        </span>
      ) : (
        <SlashedCircle />
      )}
      <span>{text}</span>
    </span>
  );
}

/** Show the manifest status of a cell with its recovery.
 * Inputs: the manifest, an optional failure reason and `onRetryWrite`. Output: pending = muted + spinner; written = "Manifest rev n" in a primary outline with the path;
 * credential_missing = the exact spec text in a destructive outline with Retry write; failed = destructive with the reason and Retry write; mismatches expand to a table.
 * Effects: `onRetryWrite` only; mismatches are shown, never auto-fixed. Choose it at the top of a cell page.
 */
export function ManifestStatusBadge({
  manifest,
  reason,
  onRetryWrite,
  retrying,
}: {
  manifest: IntakeManifest;
  reason?: string;
  onRetryWrite?: () => void;
  retrying?: boolean;
}) {
  const bad = manifest.status === "credential_missing" || manifest.status === "failed";
  return (
    <div className={cx("manifest-badge", `manifest-badge--${manifest.status}`)} role={bad ? "alert" : "status"}>
      <div className="manifest-badge__line">
        {manifest.status === "pending" && <Icon name="interface/spinner" size={16} className="intake-spin" />}
        <span>{manifestText(manifest.status, manifest.revision, reason)}</span>
        {manifest.status === "written" && manifest.path && (
          <>
            <code title={manifest.path}>{manifest.path}</code>
          </>
        )}
        {bad && onRetryWrite && (
          <button type="button" className="intake-btn intake-btn--secondary" disabled={retrying} onClick={onRetryWrite}>
            {retrying ? "Retrying…" : S.retryWrite}
          </button>
        )}
      </div>
      {manifest.mismatches.length > 0 && (
        <details className="manifest-badge__mismatches">
          <summary className="manifest-badge__mismatch-summary">{`${manifest.mismatches.length.toLocaleString("en-US")} archive mismatch${manifest.mismatches.length === 1 ? "" : "es"}`}</summary>
          <table>
            <thead>
              <tr>
                <th scope="col">Entry</th>
                <th scope="col">Archive size / CRC</th>
                <th scope="col">Extracted size / version</th>
                <th scope="col">Kind</th>
              </tr>
            </thead>
            <tbody>
              {manifest.mismatches.map((mismatch, index) => {
                const m = (
                  typeof mismatch === "object" && mismatch !== null ? mismatch : { detail: String(mismatch) }
                ) as Record<string, unknown>;
                const cell = (...keys: string[]) =>
                  keys
                    .map((key) => (m[key] === undefined ? "" : String(m[key])))
                    .filter(Boolean)
                    .join(" / ");
                return (
                  <tr key={index}>
                    <td>{cell("entry", "path", "detail")}</td>
                    <td>{cell("archive_size", "archive_crc", "crc")}</td>
                    <td>{cell("extracted_size", "extracted_version", "b2_version")}</td>
                    <td>{cell("kind", "type")}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </details>
      )}
    </div>
  );
}

/** Show the orchestrator's routing decision for a member as a chip.
 * Inputs: the route, and the detected format and template when known. Output: sbv "SBV stream", duckdb "DuckDB · template", deferred "Embedded material: separate Activity",
 * needs_parser "No route for <format>" in destructive text. Effects: none. There is no picker: the orchestrator picks; a source with no route stays in context.
 */
export function RouteChip({
  route,
  template,
  detectedFormat,
}: {
  route: ProcessRoute;
  template?: string;
  detectedFormat?: string;
}) {
  switch (route) {
    case "sbv":
      return <span className="route-chip route-chip--slate">SBV stream</span>;
    case "duckdb":
      return <span className="route-chip route-chip--slate">{template ? `DuckDB · ${template}` : "DuckDB"}</span>;
    case "photo_metadata":
      return <span className="route-chip route-chip--slate">Photo metadata</span>;
    case "deferred_embedded_material":
      return <span className="route-chip route-chip--muted">Embedded material: separate Activity</span>;
    case "needs_parser":
      return <span className="route-chip route-chip--destructive">{noRouteText(detectedFormat ?? "")}</span>;
  }
}
