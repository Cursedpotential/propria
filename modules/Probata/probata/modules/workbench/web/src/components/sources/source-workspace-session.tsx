// Byline: Codex · GPT-6 · 2026-10-28.
import { useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { ArrowLeft, Expand } from "lucide-react";
import { Button } from "@/components/ui/button";

export type SourceWorkspacePanelId = "original" | "metadata" | "workflow";
export interface SourceWorkspacePanel {
  id: SourceWorkspacePanelId;
  title: string;
  icon: ReactNode;
  summary: ReactNode;
  content: ReactNode;
}

type Position = { focus: HTMLElement | null; scroll: Array<{ element: HTMLElement; top: number; left: number }> };

/** Capture mounted descendants and ancestor scroll owners, including the shell main viewport.
 * Input: retained panel root and optional focused element. Output: in-memory return point.
 * Effects: DOM reads only. Use for compact/full transitions, not durable source navigation.
 */
export function captureWorkspacePosition(root: HTMLElement, focus: HTMLElement | null): Position {
  const elements = new Set<HTMLElement>([root, ...root.querySelectorAll<HTMLElement>("*")]);
  for (let parent = root.parentElement; parent; parent = parent.parentElement) elements.add(parent);
  return { focus, scroll: [...elements].filter(element => element.scrollHeight > element.clientHeight
    || element.scrollWidth > element.clientWidth || element.scrollTop || element.scrollLeft)
    .map(element => ({ element, top: element.scrollTop, left: element.scrollLeft })) };
}

/** Restore a captured mounted view without scrolling the focus target into a new position.
 * Input: return point. Output: none. Effects: focus and scroll only; disconnected nodes are ignored.
 */
export function restoreWorkspacePosition(position: Position | null) {
  if (position?.focus?.isConnected) position.focus.focus({ preventScroll: true });
  for (const { element, top, left } of position?.scroll ?? []) {
    if (element.isConnected) { element.scrollTop = top; element.scrollLeft = left; }
  }
}

/** Render compact cards and their continuously mounted full panels for one source version.
 * Inputs: real summaries and existing panels. Output: cards with native modal expansion.
 * Effects: local visibility, focus and scroll only. The host keys this session by source/version.
 * Choose for selected-source composition; it does not create routes, receipts or source IDs.
 */
export function SourceWorkspaceSession({ panels }: { panels: readonly SourceWorkspacePanel[] }) {
  const [expanded, setExpanded] = useState<SourceWorkspacePanelId | null>(null);
  return <div className="grid min-w-0 gap-3 p-3" data-source-workspace>
    {panels.map(panel => <WorkspaceCard key={panel.id} panel={panel} expanded={expanded === panel.id}
      onExpand={() => setExpanded(panel.id)} onReturn={() => setExpanded(null)} />)}
  </div>;
}

/** Keep one full panel in the same dialog DOM through open, Escape, return and reopen.
 * Input: panel plus controlled visibility. Output: compact card and retained full content.
 * Effects: native modal focus, scoped scroll restoration. Reader state remains owned by its reader.
 */
function WorkspaceCard({ panel, expanded, onExpand, onReturn }: {
  panel: SourceWorkspacePanel; expanded: boolean; onExpand: () => void; onReturn: () => void;
}) {
  const titleId = useId();
  const descriptionId = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const card = useRef<HTMLElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const returnButton = useRef<HTMLButtonElement>(null);
  const compactPosition = useRef<Position | null>(null);
  const readerPosition = useRef<Position | null>(null);
  const readerFocus = useRef<HTMLElement | null>(null);

  useLayoutEffect(() => {
    const modal = dialog.current;
    if (!modal) return;
    if (expanded && !modal.open) {
      modal.showModal();
      // Restore only this dialog's descendants; compact ancestors belong to the return path.
      restoreWorkspacePosition(readerPosition.current);
      if (!readerPosition.current?.focus?.isConnected) returnButton.current?.focus({ preventScroll: true });
    } else if (!expanded && modal.open) {
      if (content.current) {
        const saved = captureWorkspacePosition(content.current, readerFocus.current);
        readerPosition.current = { ...saved, scroll: saved.scroll.filter(item => modal.contains(item.element) || item.element === modal) };
      }
      modal.close();
      restoreWorkspacePosition(compactPosition.current);
    }
  }, [expanded]);

  return <section ref={card} className="min-w-0 rounded-xl border border-slate-700/70 bg-slate-950/60" data-workspace-card={panel.id}>
    <header className="flex items-center gap-2 border-b border-slate-700/60 px-3 py-2">
      <span className="text-sky-400" aria-hidden="true">{panel.icon}</span>
      <h3 className="min-w-0 flex-1 text-sm font-semibold">{panel.title}</h3>
      <Button variant="ghost" size="sm" className="shrink-0 text-sky-300" aria-label={`Expand ${panel.title}`}
        onClick={event => {
          if (card.current) compactPosition.current = captureWorkspacePosition(card.current, event.currentTarget);
          onExpand();
        }}><Expand className="h-4 w-4" aria-hidden="true" /></Button>
    </header>
    <div className="space-y-2 p-3 text-xs">{panel.summary}</div>
    <dialog ref={dialog} aria-labelledby={titleId} aria-describedby={descriptionId} data-workspace-dialog={panel.id}
      className="dark fixed inset-0 m-auto h-[94dvh] max-h-[94dvh] w-[96vw] max-w-[1440px] overflow-hidden rounded-xl border border-slate-700 bg-slate-950 p-0 text-slate-100 shadow-2xl backdrop:bg-black/70"
      onCancel={event => { event.preventDefault(); onReturn(); }}
      onClose={() => { if (dialog.current && !dialog.current.open && expanded) onReturn(); }}>
      <div className="flex h-full min-h-0 flex-col">
        <header className="flex flex-wrap items-center gap-2 border-b border-slate-700 p-3">
          <Button ref={returnButton} variant="outline" size="sm" onClick={onReturn}><ArrowLeft aria-hidden="true" className="h-4 w-4" />Back to workspace</Button>
          <h2 id={titleId} className="text-base font-semibold">{panel.title}</h2>
          <p id={descriptionId} className="w-full text-xs text-slate-400">Selected source version · Escape returns to the workspace.</p>
        </header>
        <div ref={content} className="min-h-0 flex-1 overflow-auto overscroll-contain" data-workspace-reader={panel.id}
          onFocusCapture={event => { if (event.target instanceof HTMLElement) readerFocus.current = event.target; }}>
          {panel.content}
        </div>
      </div>
    </dialog>
  </section>;
}
