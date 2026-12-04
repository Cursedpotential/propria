// Byline: Codex · GPT-6 · 2026-10-21. Synthetic component composition; no application API.
import { useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { Search } from "lucide-react";
import { AttachmentPreview } from "@/components/sbv/attachment-preview";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { InspectionDialog } from "./donors/shadcnio/inspection-dialog";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "./donors/shadcn/empty";
import { ReviewReadingSurface, ReviewSelection, ReviewSourceHeader } from "./review-controls";
import { ReviewComparison, ReviewSelectionActions, ReviewSourceReference } from "./review-workspace-controls";

const REFERENCE = "fixture://garden/master/generation-3/branches/main/turns/1";

/** Exercise the copied donors with exact references and caller-owned synthetic state.
 * Inputs: optional empty-state scenario. Output: working shared review specimen.
 * Side effects: clipboard plus React fixture state only; no saves, queries or retained-media requests.
 * Use for donor/component verification; the existing SBV remains the communication renderer.
 */
function WorkspaceSpecimen({ empty = false }: { empty?: boolean }) {
  const [selected, setSelected] = useState(false);
  const [side, setSide] = useState<"left" | "right">("left");
  const [draft, setDraft] = useState("");
  const [action, setAction] = useState("No action requested.");
  const [searchRequested, setSearchRequested] = useState(false);
  return (
    <main className="min-h-screen bg-pw-canvas p-2 font-sans sm:p-6">
      <p className="mx-auto mb-3 max-w-5xl text-sm text-pw-text-muted">
        Donor workspace specimen · synthetic · drafts and selections are not saved
      </p>
      <ReviewReadingSurface
        header={
          <ReviewSourceHeader
            title="Compare the proposed planting dates"
            summary="Two separate source accounts · uncertain dates preserved"
            status={{ label: "Context only" }}
            actions={
              <ReviewSourceReference
                reference={REFERENCE}
                onOpen={() => setAction("Exact source open requested (fixture only).")}
              >
                Version 3 · Turn 1
              </ReviewSourceReference>
            }
          />
        }
      >
        <div className="px-4">
          <ReviewSelection label="Select source account" checked={selected} onCheckedChange={setSelected} />
        </div>
        <ReviewSelectionActions count={selected ? 1 : 0}>
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            disabled={!selected}
            aria-describedby="selection-reason"
            onClick={() => setAction("Add question requested for one exact fixture source. Not saved.")}
          >
            Add question
          </Button>
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            disabled={!selected}
            aria-describedby="selection-reason"
            onClick={() => setAction("Chronology action requested for one exact fixture source. Not saved.")}
          >
            Add to chronology
          </Button>
        </ReviewSelectionActions>
        <p id="selection-reason" className="px-4 pt-2 text-sm text-pw-text-muted">
          {selected
            ? "Actions apply to the selected source account only."
            : "Select a source account to enable these actions."}
        </p>
        <p role="status" className="px-4 py-2 text-sm text-pw-text-muted">
          {action}
        </p>
        <div className="space-y-2 border-b border-pw-border-subtle p-4">
          <Label htmlFor="comparison-draft">Working question (unsaved fixture)</Label>
          <Input
            id="comparison-draft"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="Capture the question while reading"
            className="min-h-11"
          />
        </div>
        {empty ? (
          <div className="p-4">
            <Empty role="region" aria-labelledby="empty-comparison-title">
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <Search aria-hidden="true" className="size-6" />
                </EmptyMedia>
                <EmptyTitle id="empty-comparison-title">No second account selected</EmptyTitle>
                <EmptyDescription>
                  Choose another source account to compare. This does not mean the corpus contains no other account.
                </EmptyDescription>
              </EmptyHeader>
              <EmptyContent>
                <Button type="button" variant="outline" className="min-h-11" onClick={() => setSearchRequested(true)}>
                  Choose another source
                </Button>
                {searchRequested && (
                  <p role="status" className="mt-2 text-sm">
                    Source chooser requested (fixture only).
                  </p>
                )}
              </EmptyContent>
            </Empty>
          </div>
        ) : (
          <ReviewComparison
            activeSide={side}
            onActiveSideChange={setSide}
            left={{
              label: "Conversation account",
              content: (
                <div className="max-w-prose space-y-4">
                  <p>“We discussed planting herbs next Saturday, but the date depends on when the soil arrives.”</p>
                  <p className="text-sm text-pw-text-muted">Exact phrase retained. No date inferred.</p>
                  <InspectionDialog
                    trigger={
                      <Button type="button" variant="outline" className="min-h-11">
                        Inspect attachment
                      </Button>
                    }
                    title="Attachment and source context"
                    description="The existing SBV attachment component renders its own missing-byte state. This is a synthetic fixture."
                    actions={
                      <Button
                        type="button"
                        variant="outline"
                        className="min-h-11"
                        onClick={() => setAction("Attachment source open requested (fixture only).")}
                      >
                        Open attachment source
                      </Button>
                    }
                  >
                    <AttachmentPreview
                      attachment={{
                        attachment_id: "fixture-attachment-1",
                        source_locator_ref: `${REFERENCE}/attachments/1`,
                        filename: "garden-plan.jpg",
                        media_type: "image/jpeg",
                        payload_missing: true,
                      }}
                      previewHandle="u18-fixture"
                      mode="LIVE"
                    />
                    {Array.from({ length: 12 }, (_, index) => (
                      <p key={index} className="mt-4 text-base leading-6">
                        Context passage {index + 1}: preserve the original account, source support and uncertain time.
                        This inspector adds no content to the original.
                      </p>
                    ))}
                  </InspectionDialog>
                </div>
              ),
            }}
            right={{
              label: "Delivery account",
              content: (
                <div className="max-w-prose space-y-4">
                  <p>“The soil delivery may arrive the following week.”</p>
                  <p className="text-sm text-pw-text-muted">
                    A separate account, not a replacement or an independently verified resolution.
                  </p>
                  <p>The caller supplies actual SBV/native readers in these slots.</p>
                </div>
              ),
            }}
          />
        )}
      </ReviewReadingSurface>
    </main>
  );
}

const meta = {
  title: "Platform/Review workspace donors",
  component: WorkspaceSpecimen,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof WorkspaceSpecimen>;
export default meta;
type Story = StoryObj<typeof meta>;
export const Compare: Story = {};
export const NoComparison: Story = { args: { empty: true } };
