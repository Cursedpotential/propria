// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
/** The Sources card shell (plan D11, owner mockup 2026-11-04 "Sources, Intake mode"): the compact card on the workspace grid and the
 * expanded Sources module, a header with the Intake | Catalog tabs over one three-pane frame, in the charcoal and blue/slate tokens.
 * Container Studio (Intake) and the platform catalog (Catalog) fill the panes; there is no iframe and no second app.
 * Byline: Claude Code · Opus 5.5 · 2026-11-04; compact counts from Container Studio only, 2026-11-09.
 */
import "./sources.css";
import type { ReactNode } from "react";
import { ChevronLeft, Database, FolderOpen } from "lucide-react";
import { useSourcesCounts } from "./use-sources-counts";

/** The two modes of the Sources card: Intake finds and accepts containers, Catalog shows what was accepted. */
export type SourcesMode = "intake" | "catalog";

const MODES: ReadonlyArray<{ id: SourcesMode; label: string }> = [{ id: "intake", label: "Intake" }, { id: "catalog", label: "Catalog" }];

function countText(value: number | null | undefined): string {
  if (value === undefined) return "…";
  if (value === null) return "unavailable";
  return value.toLocaleString();
}

/** The compact Sources card on the workspace grid: what is waiting in Intake and what has been accepted, with Open for each mode.
 * Inputs: `onOpen(mode)`. Output: the card body. Effects: the two count reads in `useSourcesCounts`. Choose it for the collapsed card;
 * `SourcesHeader` and `SourcesFrame` are the expanded module.
 */
export function SourcesCompactCard({ onOpen }: { onOpen: (mode: SourcesMode) => void }) {
  const counts = useSourcesCounts();
  return (
    <div className="src-compact">
      <dl className="src-compact__stats">
        <div><dt>Containers</dt><dd>{countText(counts.containers)}</dd></div>
        <div><dt>Files</dt><dd>{countText(counts.files)}</dd></div>
      </dl>
      <p>Find files in the archive, see candidate packages, create containers and adopt packages into them.</p>
      <div className="src-compact__actions">
        <button type="button" className="pw-button pw-primary" onClick={() => onOpen("intake")}><FolderOpen size={16} /> Open Intake</button>
        <button type="button" className="pw-button" onClick={() => onOpen("catalog")}><Database size={16} /> Catalog</button>
      </div>
    </div>
  );
}

/** The expanded Sources header: back to the workspace, the title, the Intake | Catalog tabs and the open mode's toolbar.
 * Inputs: the open `mode`, `onMode`, `onBack`, and an optional `toolbar` (mode-specific tabs, counts and actions, right of the tabs).
 * Output: the header row. Effects: none; the caller owns navigation.
 */
export function SourcesHeader({ mode, onMode, onBack, toolbar }: { mode: SourcesMode; onMode: (mode: SourcesMode) => void; onBack: () => void; toolbar?: ReactNode }) {
  return (
    <div className="src-header">
      <button type="button" className="src-back" onClick={onBack}><ChevronLeft size={15} /> Back to all cards</button>
      <h1>Sources</h1>
      <div role="tablist" aria-label="Sources mode" className="src-modes">
        {MODES.map((entry) => (
          <button key={entry.id} type="button" role="tab" aria-selected={mode === entry.id} onClick={() => onMode(entry.id)}>{entry.label}</button>
        ))}
      </div>
      {toolbar && <div className="src-header__toolbar">{toolbar}</div>}
    </div>
  );
}

/** The three-pane frame of the expanded Sources module: a tree on the left, the open item in the centre, a fixed side pane on the right.
 * Inputs: `left`, `centre`, optional `right` (omitted: the centre takes its width), and `labels` for the three regions.
 * Output: the framed grid, filling the remaining height. Effects: none. Both modes use it, so they share one layout.
 */
export function SourcesFrame({ left, centre, right, labels }: { left: ReactNode; centre: ReactNode; right?: ReactNode; labels: { left: string; centre: string; right?: string } }) {
  return (
    <div className={right ? "src-frame" : "src-frame src-frame--two"}>
      <aside className="src-frame__left" aria-label={labels.left}>{left}</aside>
      <section className="src-frame__centre" aria-label={labels.centre}>{centre}</section>
      {right && <aside className="src-frame__right" aria-label={labels.right ?? "Details"}>{right}</aside>}
    </div>
  );
}

/** The expanded Sources module: header plus the open mode's body, filling the main area below the top bar.
 * Inputs: header props and `children` (the mode body: a `SourcesFrame`, or a mode that has not moved into one yet).
 */
export function SourcesModule({ children, ...header }: { mode: SourcesMode; onMode: (mode: SourcesMode) => void; onBack: () => void; toolbar?: ReactNode; children: ReactNode }) {
  return (
    <div className="src-module" data-sources-mode={header.mode}>
      <SourcesHeader {...header} />
      <div className="src-module__body">{children}</div>
    </div>
  );
}
