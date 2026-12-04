// Byline: Codex · GPT-6 · 2026-10-20. Synthetic local-state specimen; no API calls.
import { useRef, useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { Button } from "@/components/ui/button";
import {
  ReviewDetailsDrawer,
  ReviewReadingSurface,
  ReviewResultNotice,
  ReviewResultTabs,
  ReviewSelection,
  ReviewSourceHeader,
} from "./review-controls";

/** Exercise shared controls against synthetic content without persisting review marks.
 * Inputs: controlled fixture result state. Output: interactive reader specimen.
 * Side effects: local React state only. Use for component checks, never production acceptance.
 */
function ReviewControlsSpecimen({ resultState = "ready" }: { resultState?: "ready" | "loading" | "empty" | "error" }) {
  const [tab, setTab] = useState("source");
  const [selected, setSelected] = useState(false);
  const [hindsight, setHindsight] = useState(false);
  const [retryRequested, setRetryRequested] = useState(false);
  const sourceRef = useRef<HTMLElement>(null);
  return (
    <main className="min-h-screen bg-pw-canvas p-2 font-sans sm:p-6">
      <p className="mx-auto mb-3 max-w-5xl text-sm text-pw-text-muted">
        Component specimen · synthetic content · selections are not saved
      </p>
      <ReviewReadingSurface
        header={
          <ReviewSourceHeader
            title="Planning the community garden"
            summary="Combined AI conversation · 2 turns · version 3"
            status={{ label: "AI context" }}
            actions={
              <ReviewDetailsDrawer title="Source details" description="Exact synthetic source version and turn.">
                <dl className="space-y-4 text-sm">
                  <div>
                    <dt className="font-medium">Source</dt>
                    <dd>fixture-garden-conversation</dd>
                  </div>
                  <div>
                    <dt className="font-medium">Version</dt>
                    <dd>3</dd>
                  </div>
                  <div>
                    <dt className="font-medium">Locator</dt>
                    <dd className="break-all">fixture://garden/master/generation-3/branches/main/turns/1</dd>
                  </div>
                  <div>
                    <dt className="font-medium">Availability</dt>
                    <dd>Synthetic example only. No retained source was opened.</dd>
                  </div>
                </dl>
              </ReviewDetailsDrawer>
            }
          />
        }
        controls={
          <>
            <ReviewSelection label="Select this source" checked={selected} onCheckedChange={setSelected} />
            <ReviewSelection label="Hindsight" checked={hindsight} onCheckedChange={setHindsight} />
            <ReviewSelection
              label="Evidence candidate"
              checked={false}
              onCheckedChange={() => {}}
              disabledReason="AI conversations and their derivatives remain context."
            />
            <p role="status" className="basis-full pb-2 text-sm text-pw-text-muted">
              {selected ? "1 source selected" : "No sources selected"} ·{" "}
              {hindsight ? "Hindsight checked" : "Hindsight unchecked"} · not saved
            </p>
          </>
        }
      >
        <ReviewResultTabs
          label="Source and extraction results"
          value={tab}
          onValueChange={setTab}
          tabs={[
            {
              id: "source",
              label: "Source",
              content: (
                <article
                  ref={sourceRef}
                  tabIndex={-1}
                  aria-label="Conversation"
                  className="max-w-prose space-y-6 text-base leading-6 outline-none focus-visible:ring-2 focus-visible:ring-pw-accent"
                >
                  <div>
                    <h3 className="mb-2 font-semibold">You · Turn 1</h3>
                    <p>
                      We discussed planting herbs next Saturday, but the date depends on when the soil arrives. Keep
                      both possibilities in the notes.
                    </p>
                  </div>
                  <div>
                    <h3 className="mb-2 font-semibold">Assistant · Turn 2</h3>
                    <p>
                      The plan is provisional. Keep “next Saturday” as stated until the conversation date and delivery
                      date are available.
                    </p>
                  </div>
                </article>
              ),
            },
            {
              id: "results",
              label: "Extracted results",
              content:
                resultState === "ready" ? (
                  <div className="max-w-prose space-y-3 text-base leading-6">
                    <h3 className="font-semibold">Provisional planting plan</h3>
                    <p>Stated time: “next Saturday”. No exact date has been assigned.</p>
                    <Button
                      type="button"
                      variant="outline"
                      className="min-h-11"
                      onClick={() => {
                        setTab("source");
                        requestAnimationFrame(() => sourceRef.current?.focus());
                      }}
                    >
                      Read supporting turn
                    </Button>
                  </div>
                ) : (
                  <ReviewResultNotice
                    state={resultState}
                    message={
                      resultState === "loading"
                        ? "Waiting for this extractor’s result."
                        : resultState === "empty"
                          ? "This extractor returned no findings for the selected turns."
                          : "This result could not be loaded. The source remains available."
                    }
                    action={
                      resultState === "error" ? (
                        <>
                          <Button
                            type="button"
                            variant="outline"
                            className="min-h-11"
                            onClick={() => setRetryRequested(true)}
                          >
                            Retry fixture
                          </Button>
                          {retryRequested && <p role="status">Fixture retry requested. No processing was started.</p>}
                        </>
                      ) : undefined
                    }
                  />
                ),
            },
            {
              id: "attachments",
              label: "Attachments",
              disabledReason: "No attachments in this fixture.",
              content: null,
            },
          ]}
        />
      </ReviewReadingSurface>
    </main>
  );
}

const meta = {
  title: "Platform/Review controls",
  component: ReviewControlsSpecimen,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof ReviewControlsSpecimen>;
export default meta;
type Story = StoryObj<typeof meta>;
export const Ready: Story = {};
export const Loading: Story = { args: { resultState: "loading" } };
export const Empty: Story = { args: { resultState: "empty" } };
export const Error: Story = { args: { resultState: "error" } };
