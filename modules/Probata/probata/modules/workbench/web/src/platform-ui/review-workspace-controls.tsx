// Byline: Codex · GPT-6 · 2026-10-21. Thin adapters over copied donor implementations.
import { useId, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useIsMobile } from "@/hooks/use-mobile";
import { Popover, PopoverContent, PopoverTrigger } from "./donors/origin-ui/popover";
import { useCopy } from "./donors/origin-ui/use-copy";
import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from "./donors/origin-ui/resizable";
import { ButtonGroup, ButtonGroupText } from "./donors/shadcn/button-group";
import { ReviewResultTabs } from "./review-controls";

/** Show exact source support using Origin UI's popover and clipboard implementation.
 * Inputs: exact reference, optional source description and caller-owned open action.
 * Output: named popup with selectable reference and truthful copy feedback.
 * Side effects: clipboard write or supplied open callback; no record writes or source inference.
 * Use for brief support while reading; use ReviewDetailsDrawer for long metadata.
 */
export function ReviewSourceReference({
  reference,
  children,
  onOpen,
}: {
  reference: string;
  children?: ReactNode;
  onOpen?: () => void;
}) {
  const id = useId();
  const { copied, copy, error } = useCopy();
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button type="button" variant="outline" className="min-h-11">
          Source reference
        </Button>
      </PopoverTrigger>
      <PopoverContent aria-label="Exact source reference" align="start" className="space-y-3">
        {children}
        <Label htmlFor={id}>Exact reference</Label>
        <Input
          id={id}
          readOnly
          value={reference}
          onFocus={(event) => event.target.select()}
          className="min-h-11 font-mono text-xs"
        />
        <ButtonGroup aria-label="Reference actions">
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            onClick={() => {
              void copy(reference);
            }}
          >
            Copy reference
          </Button>
          {onOpen && (
            <Button type="button" variant="outline" className="min-h-11" onClick={onOpen}>
              Open source
            </Button>
          )}
        </ButtonGroup>
        <p role={error ? "alert" : "status"} className="text-sm text-pw-text-muted">
          {error ?? (copied ? "Reference copied." : "Copying preserves the exact source reference.")}
        </p>
      </PopoverContent>
    </Popover>
  );
}

/** Place exact selection scope beside supplied actions using the shadcn button group.
 * Inputs: known count or null for unknown, and caller-rendered action controls.
 * Output: labelled wrapping action region. Side effects: supplied action callbacks only.
 * Use above source/result selections; it does not infer cross-page membership or saved state.
 */
export function ReviewSelectionActions({ count, children }: { count: number | null; children: ReactNode }) {
  return (
    <div
      aria-label="Selection actions"
      role="region"
      className="flex min-w-0 flex-wrap items-center gap-3 border-y border-pw-border-subtle p-3"
    >
      <ButtonGroupText className="min-h-11 text-sm font-medium" role="status">
        {count === null ? "Selection count unavailable" : `${count} selected`}
      </ButtonGroupText>
      <ButtonGroup aria-label="Actions for selected items" className="max-w-full flex-wrap gap-y-2">
        {children}
      </ButtonGroup>
    </div>
  );
}

export type ReviewComparisonSide = { label: string; content: ReactNode };

/** Compare caller-rendered accounts with Origin UI resize controls and readable phone tabs.
 * Inputs: two labelled sides and caller-controlled phone tab. Output: one mounted composition.
 * Side effects: local panel sizing/tab callback; no relationship inference or source changes.
 * Use around retained SBV/native readers; keep drafts/selection in the caller across width changes.
 */
export function ReviewComparison({
  left,
  right,
  activeSide,
  onActiveSideChange,
}: {
  left: ReviewComparisonSide;
  right: ReviewComparisonSide;
  activeSide: "left" | "right";
  onActiveSideChange: (side: "left" | "right") => void;
}) {
  const mobile = useIsMobile();
  const panel = (side: ReviewComparisonSide, inset = true) => (
    <section
      tabIndex={0}
      aria-label={side.label}
      className={`h-full min-w-0 overflow-auto text-base leading-6 outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-pw-accent ${inset ? "p-4" : ""}`}
    >
      <h3 className="mb-3 break-words font-semibold">{side.label}</h3>
      {side.content}
    </section>
  );
  if (mobile) {
    return (
      <ReviewResultTabs
        label="Comparison accounts"
        value={activeSide}
        onValueChange={(value) => {
          if (value === "left" || value === "right") onActiveSideChange(value);
        }}
        tabs={[
          { id: "left", label: left.label, content: panel(left, false) },
          { id: "right", label: right.label, content: panel(right, false) },
        ]}
      />
    );
  }
  return (
    <div className="h-[32rem] min-w-0">
      <ResizablePanelGroup direction="horizontal" role="group" aria-label="Compare source accounts">
        <ResizablePanel defaultSize={50} minSize={30}>
          {panel(left)}
        </ResizablePanel>
        <ResizableHandle withHandle aria-label="Resize comparison panes" />
        <ResizablePanel defaultSize={50} minSize={30}>
          {panel(right)}
        </ResizablePanel>
      </ResizablePanelGroup>
    </div>
  );
}
