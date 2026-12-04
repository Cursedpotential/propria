// Byline: Codex · GPT-6 · 2026-10-21. Synthetic source/result and mark composition.
import { useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { Button } from "@/components/ui/button";
import { ReviewBulkMarkChoices, ReviewExtractionCoverage, type ReviewBulkMark } from "./review-extraction-controls";
import { ReviewReadingSurface, ReviewSourceHeader } from "./review-controls";
import { ReviewComparison } from "./review-workspace-controls";

const initialMarks: ReviewBulkMark[] = [
  { id: "hindsight", label: "Hindsight", choice: "leave" },
  {
    id: "known-original",
    label: "Known original",
    choice: "leave",
    description: "Owner knowledge, independent of hash verification.",
  },
  {
    id: "evidence-candidate",
    label: "Evidence candidate",
    choice: "leave",
    setDisabledReason: "This fixture selection includes AI context; AI conversations remain context only.",
  },
  {
    id: "surreal",
    label: "Send to SurrealDB",
    choice: "leave",
    description: "A separate requested analysis mark; no dispatch occurs in this specimen.",
  },
];

/** Compose the two new donor controls with the existing responsive source/result comparison.
 * Inputs: coverage edge-case scenario. Output: usable controlled component specimen.
 * Side effects: React state and explicit callback readback only; no network, processing or saved marks.
 * Use to verify consumer composition before U04/U10 connect their actual data and commands.
 */
function ExtractionSpecimen({ scenario = "mixed" }: { scenario?: "mixed" | "conflicting" | "empty" }) {
  const [side, setSide] = useState<"left" | "right">("right");
  const [marks, setMarks] = useState(initialMarks);
  const [sourceOpened, setSourceOpened] = useState(false);
  const [preview, setPreview] = useState<string | null>(null);
  return (
    <main className="min-h-screen bg-pw-canvas p-2 font-sans sm:p-6">
      <p className="mx-auto mb-3 max-w-5xl text-sm text-pw-text-muted">
        Synthetic component specimen · no extraction or mark writes
      </p>
      <ReviewReadingSurface
        header={
          <ReviewSourceHeader
            title="Compare original with separate extractor results"
            summary="AI context · fixture master garden · generation 3 · branch main"
            status={{ label: "Original available" }}
            actions={
              <Button type="button" variant="outline" className="min-h-11" onClick={() => setSourceOpened(true)}>
                Open original source
              </Button>
            }
          />
        }
      >
        {sourceOpened && (
          <p role="status" className="p-4">
            Exact original requested: fixture://garden/master/generation-3/branches/main. No navigation or write
            performed.
          </p>
        )}
        <ReviewComparison
          activeSide={side}
          onActiveSideChange={setSide}
          left={{
            label: "Original",
            content: (
              <div className="space-y-4">
                <p>“The delivery might be next week. We have not agreed on the planting date.”</p>
                <p>Source excerpt fixture · Turn 7 · original wording retained.</p>
                <p>Original reading does not depend on extraction success or coverage.</p>
              </div>
            ),
          }}
          right={{
            label: "Extractor results",
            content: (
              <ReviewExtractionCoverage
                defaultOpen={["go-kimi"]}
                tools={
                  scenario === "empty"
                    ? []
                    : [
                        {
                          id: "go-kimi",
                          label: "Go / Kimi K3",
                          state: "partial",
                          scope: "fixture master garden / generation 3 / branch main / turns 1–8",
                          processed: scenario === "conflicting" ? 9 : 3,
                          total: 8,
                          unitLabel: "turns",
                          children: (
                            <>
                              <p>Reported proposal: a possible delivery next week. A proposal is not an agreement.</p>
                              <p className="text-sm">
                                Support supplied by caller: fixture://garden/master/generation-3/branches/main/turns/7
                              </p>
                            </>
                          ),
                        },
                        {
                          id: "semantica",
                          label: "Semantica",
                          state: "failed",
                          scope: "fixture master garden / generation 3 / branch main; attempted range unavailable",
                          processed: null,
                          total: null,
                          unitLabel: "turns",
                          children: (
                            <p role="alert">
                              Fixture extraction failed: provider timeout. No successful coverage receipt supplied.
                            </p>
                          ),
                        },
                        {
                          id: "langextract",
                          label: "LangExtract",
                          state: "available",
                          scope: "fixture master garden / generation 3 / branch main; support turn 7",
                          processed: 1,
                          total: null,
                          unitLabel: "turns",
                          children: (
                            <>
                              <p>
                                Reported uncertainty: “might”. This tool result remains separate from the Go / Kimi
                                result.
                              </p>
                              <p>Exact source support: fixture://garden/master/generation-3/branches/main/turns/7</p>
                            </>
                          ),
                        },
                      ]
                }
              />
            ),
          }}
        />
        <div className="p-4">
          <ReviewBulkMarkChoices
            marks={marks}
            selectionSummary="Caller-supplied selection: two fixture units, including one AI conversation. Membership and existing marks are owned by the caller."
            onChoiceChange={(id, choice) => {
              setMarks((current) => current.map((mark) => (mark.id === id ? { ...mark, choice } : mark)));
              setPreview(null);
            }}
          >
            <p role="status" data-testid="mark-choices" className="break-words text-sm leading-6">
              {marks.map((mark) => `${mark.label}: ${mark.choice}`).join("; ")}
            </p>
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              onClick={() => setPreview(marks.map((mark) => `${mark.label}: ${mark.choice}`).join("; "))}
            >
              Preview requested choices
            </Button>
            {preview && (
              <p role="status" data-testid="choice-preview" className="break-words text-sm leading-6">
                Unsaved choice preview: {preview}. No items have been changed.
              </p>
            )}
          </ReviewBulkMarkChoices>
        </div>
      </ReviewReadingSurface>
    </main>
  );
}

const meta = {
  title: "Platform/Extraction review donors",
  component: ExtractionSpecimen,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof ExtractionSpecimen>;
export default meta;
type Story = StoryObj<typeof meta>;
export const MixedCoverage: Story = {};
export const ConflictingCoverage: Story = { args: { scenario: "conflicting" } };
export const NoResults: Story = { args: { scenario: "empty" } };
