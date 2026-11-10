// Byline: Claude Code · Sonnet (agent) · 2026-07-22 (C3: Verify action in the custody section — requirements addendum 2)
// Byline: Codex · GPT-5 · 2026-08-13 (structured outcome reasons)
"use client";

import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetDescription,
} from "@/components/ui/sheet";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { StageOutputView } from "./stage-output-view";
import { ingestStageLabel } from "./stage-label";
import { formatDate } from "@/lib/utils";
import type { RunStageDetail } from "@/lib/shared/types";

interface StageDrawerProps {
  stage: RunStageDetail | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Historical whole-source fingerprint, not a promotion seal. */
  sha256?: string | null;
}

function statusBadgeVariant(status: string): "default" | "secondary" | "destructive" | "outline" {
  switch (status) {
    case "success":
      return "default";
    case "running":
      return "secondary";
    case "failed":
      return "destructive";
    default:
      return "outline"; // pending | skipped
  }
}

export function StageDrawer({ stage, open, onOpenChange, sha256 }: StageDrawerProps) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="w-full sm:max-w-lg overflow-y-auto">
        {stage && (
          <>
            <SheetHeader>
              <SheetTitle className="flex items-center gap-2 capitalize">
                {ingestStageLabel(stage.name)}
                <Badge variant={statusBadgeVariant(stage.status)}>{stage.status}</Badge>
              </SheetTitle>
              <SheetDescription>Stage {stage.seq}</SheetDescription>
            </SheetHeader>

            <div className="space-y-4 px-4 pb-4">
              <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
                <div className="flex justify-between">
                  <span className="text-pw-text-muted">Started</span>
                  <span>{stage.started_at ? formatDate(stage.started_at) : "—"}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-pw-text-muted">Finished</span>
                  <span>{stage.finished_at ? formatDate(stage.finished_at) : "—"}</span>
                </div>
              </div>

              {(stage.outcome_reason_code || stage.outcome_reason_detail) && (
                <div className="rounded-pw-control border bg-pw-surface-tile/20 p-3 text-xs">
                  <p className="font-medium">Outcome reason: {stage.outcome_reason_code ?? "unspecified"}</p>
                  {stage.outcome_reason_detail && <p className="mt-1 text-pw-text-muted">{stage.outcome_reason_detail}</p>}
                </div>
              )}

              {stage.content !== null && stage.content !== undefined && stage.content !== "" && (
                <>
                  <Separator />
                  <div>
                    <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-pw-text-muted">
                      Content
                    </p>
                    <div
                      className={
                        "rounded-pw-control border p-3 text-xs whitespace-pre-wrap max-h-40 overflow-y-auto " +
                        (stage.status === "failed"
                          ? "border-pw-danger/40 bg-pw-danger/10 text-pw-danger font-medium"
                          : "bg-pw-surface-tile/30 font-mono")
                      }
                    >
                      {stage.content}
                    </div>
                  </div>
                </>
              )}

              <Separator />
              <div>
                <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-pw-text-muted">
                  Output
                </p>
                <StageOutputView stageName={stage.name} output={stage.output} />
              </div>

              {/* Historical source digest only. The evidence-chain verification
                  endpoint is deliberately not invoked from ingest. */}
              {["custody", "raw_source_verification"].includes(stage.name.toLowerCase()) && (
                <>
                  <Separator />
                  <div>
                    <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-pw-text-muted">
                      Raw-source fingerprint
                    </p>
                    <p className="break-all font-mono text-xs">{sha256 || "No source fingerprint recorded."}</p>
                    <p className="mt-2 text-xs text-pw-text-muted">Recorded source SHA-256 only; not a custody seal or a new verification result.</p>
                  </div>
                </>
              )}
            </div>
          </>
        )}
      </SheetContent>
    </Sheet>
  );
}
