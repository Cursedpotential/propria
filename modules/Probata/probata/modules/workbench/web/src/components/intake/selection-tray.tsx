import { useEffect, useId, useMemo, useState, type KeyboardEvent } from "react";
import { Icon } from "@/donors/dremio/dremio-ui";
import type { IntakeContainerSummary } from "@/lib/intake-client";
import { archivePair, countsText, itemKey, middleTruncate, validateMarkContainer, validateMarkPackage, type SelectedItem } from "@/lib/intake-selection";
import { MarkContainerDialog, MarkPackageDialog } from "./mark-dialogs";
import { S } from "./intake-strings";

/** What a finished marking reports to the surface. */
export type MarkedResult = { kind: "container"; id: string; workflowId: string; name: string } | { kind: "package"; id: string; workflowId: string; name: string; containerId: string };

type DialogState = { kind: "container"; items: SelectedItem[] } | { kind: "package"; items: SelectedItem[]; container: IntakeContainerSummary } | null;

/** Hold the checked set, validate it against ADR-0101 and offer Mark container or Mark package.
 * Inputs: the selected items, the known containers (for the rules), and `onRemove(key)`, `onClear()`, `onMarked(result)`, `onOpenMarked(result)`.
 * Output: a region labelled "Selection" with a polite live count by kind, the paths (middle-truncated, each with a remove button), Clear, and two Mark buttons. With nothing selected the buttons are hidden, not disabled.
 * An invalid action is disabled with its reason as visible text tied by `aria-describedby`. Overlap with another package is allowed and shown as a chip in the dialog.
 * Effects: opens the dialogs (which POST); after success the selection is cleared by the parent and the tray shows "Marked <name>" with Open for 5 seconds. Esc clears, after one confirmation when more than 10 are selected.
 * There are no move, rename, delete, split or format controls. Choose it as the right pane of the Source Package card.
 */
export function IntakeSelectionTray({ selection, containers, onRemove, onClear, onMarked, onOpenMarked }: {
  selection: SelectedItem[]; containers: IntakeContainerSummary[]; onRemove: (key: string) => void; onClear: () => void; onMarked: (result: MarkedResult) => void; onOpenMarked: (result: MarkedResult) => void;
}) {
  const [dialog, setDialog] = useState<DialogState>(null);
  const [done, setDone] = useState<MarkedResult | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const containerReasonId = useId();
  const packageReasonId = useId();
  const containerCheck = useMemo(() => validateMarkContainer(selection, containers), [selection, containers]);
  const packageCheck = useMemo(() => validateMarkPackage(selection, containers), [selection, containers]);
  const pair = useMemo(() => archivePair(selection), [selection]);

  useEffect(() => {
    if (!done) return;
    const timer = window.setTimeout(() => setDone(null), 5000);
    return () => window.clearTimeout(timer);
  }, [done]);

  const empty = selection.length === 0;
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key !== "Escape" || empty || dialog) return;
    event.stopPropagation();
    if (selection.length > 10 && !confirmClear) { setConfirmClear(true); return; }
    setConfirmClear(false);
    onClear();
  };
  const containerItem = pair?.folder ?? selection[0];
  const containerSibling = pair?.archive;

  return (
    <section className="intake-tray" aria-label="Selection" onKeyDown={onKeyDown}>
      <div className="intake-tray__count" aria-live="polite" role="status">{empty ? S.trayEmpty : countsText(selection)}</div>
      {done && (
        <div className="intake-tray__done" role="status">
          <span>{`Marked ${done.name}`}</span>
          <button type="button" className="intake-btn intake-btn--secondary" onClick={() => { onOpenMarked(done); setDone(null); }}>{S.open}</button>
        </div>
      )}
      {!empty && (
        <>
          <ul className="intake-tray__list">
            {selection.map((item) => {
              const key = itemKey(item.root, item.entry.path);
              return (
                <li key={key}>
                  <Icon name={item.entry.kind === "folder" ? "entities/blue-folder" : item.entry.kind === "archive" ? "entities/dataset-other" : "entities/empty-file"} size={20} alt={item.entry.kind} />
                  <span className="intake-tray__path" title={`${item.root}/${item.entry.path}`}>{middleTruncate(item.root, item.entry.path)}</span>
                  <button type="button" className="intake-icon-btn" aria-label={`Remove ${item.entry.path} from selection`} onClick={() => onRemove(key)}><Icon name="interface/close-small" size={16} /></button>
                </li>
              );
            })}
          </ul>
          {confirmClear && <p role="alert" className="intake-tray__confirm">{`Clear ${selection.length.toLocaleString("en-US")} items? Press Esc again or Clear to confirm.`}</p>}
          <div className="intake-tray__clear"><button type="button" className="intake-btn intake-btn--secondary" onClick={() => { setConfirmClear(false); onClear(); }}>{S.clear}</button></div>
          <div className="intake-tray__actions">
            <div className="intake-tray__action">
              <button type="button" className="intake-btn intake-btn--primary" disabled={!containerCheck.ok} aria-describedby={containerCheck.ok ? undefined : containerReasonId}
                onClick={() => setDialog({ kind: "container", items: selection })}>{S.markContainer}</button>
              {!containerCheck.ok && <p id={containerReasonId} className="intake-tray__reason">{containerCheck.reason}</p>}
            </div>
            <div className="intake-tray__action">
              <button type="button" className="intake-btn intake-btn--primary" disabled={!packageCheck.ok} aria-describedby={packageCheck.ok ? undefined : packageReasonId}
                onClick={() => packageCheck.container && setDialog({ kind: "package", items: selection, container: packageCheck.container })}>{S.markPackage}</button>
              {!packageCheck.ok && <p id={packageReasonId} className="intake-tray__reason">{packageCheck.reason}</p>}
            </div>
          </div>
        </>
      )}
      {dialog?.kind === "container" && containerItem && (
        <MarkContainerDialog open root={containerItem.root} entry={containerItem.entry} sibling={containerSibling?.entry} onClose={() => setDialog(null)}
          onSubmitted={(receipt) => { const result: MarkedResult = { kind: "container", id: receipt.container_id, workflowId: receipt.workflow_id, name: receipt.label }; setDialog(null); setDone(result); onMarked(result); }} />
      )}
      {dialog?.kind === "package" && (
        <MarkPackageDialog open container={dialog.container} members={dialog.items} onClose={() => setDialog(null)}
          onSubmitted={(receipt) => { const result: MarkedResult = { kind: "package", id: receipt.package_id, workflowId: receipt.workflow_id, name: receipt.name, containerId: (dialog as { container: IntakeContainerSummary }).container.container_id }; setDialog(null); setDone(result); onMarked(result); }} />
      )}
    </section>
  );
}
