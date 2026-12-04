// Byline: Codex · GPT-6 · 2026-10-21. Synthetic read transport, no production endpoint.
import { useLayoutEffect, useRef, useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AiMasterReaderHost } from "@/components/packages/ai-master-reader-host";
import type { LoadAiMaster, ReopenedMasterRecords } from "@/lib/ai-master-reader-loader";
import fixture from "@/lib/fixtures/u04-reopened-master.json";
import type { AiMasterSource } from "@/lib/ai-master-search";
import type { MasterPin } from "@/lib/ai-master-reader-model";

const projection = fixture as ReopenedMasterRecords;
const pin = { master_id: "master:synthetic", generation: 1 };
const location = { ...pin, unit_id: "unit:2", branch_id: "branch:alternative" };
const source: AiMasterSource = {
  ...location,
  contract: "portable-ai-source/v1",
  block_index: 0,
  coordinate_system: "unicode_codepoints",
  char_start: 0,
  char_end: 11,
  quote: "Tool result",
  source_refs: projection.records.units[2].source_refs,
  origin: "ai",
  promotion_policy: "forbidden",
};
const load: LoadAiMaster = async () => projection;
const stale: LoadAiMaster = async () => ({ ...projection, manifest: { ...projection.manifest, generation: 2 } });
const unsupported: LoadAiMaster = async () =>
  ({
    ...projection,
    manifest: { ...projection.manifest, schema_version: "unsupported" },
  }) as unknown as ReopenedMasterRecords;

/** Keep a controlled search draft mounted while reading an actual U03 record projection.
 * Inputs: none. Output: synthetic read/return/retry journey. Effects: local state only.
 * Use for integration verification; this is not the application search router.
 */
function SourceOpeningFixture() {
  const [opened, setOpened] = useState(false);
  const [draft, setDraft] = useState("Tool result");
  const [mode, setMode] = useState("ready");
  const origin = useRef<HTMLButtonElement>(null);
  const pendingReturn = useRef(false);
  const failures = useRef(0);
  const [retryLoader] = useState<LoadAiMaster>(() => async () => {
    if (failures.current++ === 0)
      throw new Error("Synthetic retained read interrupted. Retry reads the same generation.");
    return projection;
  });
  useLayoutEffect(() => {
    if (!opened && pendingReturn.current) {
      origin.current?.focus();
      pendingReturn.current = false;
    }
  }, [opened]);
  return (
    <main className="mx-auto max-w-5xl space-y-4 p-4">
      <h1 className="text-xl font-semibold">Synthetic source-opening integration</h1>
      <p className="text-sm text-pw-text-muted">
        Actual U03 portable records; controlled transport. No provider execution or saved marks.
      </p>
      <div hidden={opened} className="space-y-3" data-testid="originating-results">
        <label htmlFor="source-draft">Search draft</label>
        <Input id="source-draft" value={draft} onChange={(event) => setDraft(event.target.value)} />
        <label htmlFor="read-mode">Read response</label>
        <select
          id="read-mode"
          className="min-h-11 border bg-pw-canvas"
          value={mode}
          onChange={(event) => setMode(event.target.value)}
        >
          <option value="ready">Ready</option>
          <option value="stale">Wrong generation</option>
          <option value="unsupported">Unsupported version</option>
          <option value="retry">Interrupted read</option>
        </select>
        <p>Exact retained turn: unit:2 · branch:alternative · generation 1</p>
        <Button ref={origin} onClick={() => setOpened(true)}>
          Open retained source
        </Button>
      </div>
      {opened && (
        <AiMasterReaderHost
          pin={pin}
          source={source}
          load={mode === "stale" ? stale : mode === "unsupported" ? unsupported : mode === "retry" ? retryLoader : load}
          onReturn={() => {
            pendingReturn.current = true;
            setOpened(false);
          }}
        />
      )}
    </main>
  );
}

const meta = {
  title: "Packages/AI master opening",
  component: SourceOpeningFixture,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof SourceOpeningFixture>;
export default meta;
type Story = StoryObj<typeof meta>;
export const SourceAndReturn: Story = {};

/** Exercise an adapter that ignores cancellation and delivers an old generation late.
 * Inputs: none. Output: controlled race fixture. Effects: local promise resolution only.
 * Choose for verifying response isolation; no network timing or provider calls are used.
 */
function GenerationRaceFixture() {
  const [generation, setGeneration] = useState(1);
  const [returned, setReturned] = useState(false);
  const [aborted, setAborted] = useState(false);
  const pending = useRef<((value: ReopenedMasterRecords) => void) | null>(null);
  const [readerLoad] = useState<LoadAiMaster>(() => async (requested: MasterPin, signal: AbortSignal) => {
    if (requested.generation === 1) {
      signal.addEventListener("abort", () => setAborted(true), { once: true });
      return new Promise<ReopenedMasterRecords>((resolve) => {
        pending.current = resolve;
      });
    }
    return { ...projection, manifest: { ...projection.manifest, generation: requested.generation } };
  });
  return (
    <main className="space-y-4 p-4">
      <h1>Controlled generation race</h1>
      <Button onClick={() => setGeneration(2)}>Open generation 2</Button>
      <Button
        onClick={() => {
          pending.current?.(projection);
          setReturned(true);
        }}
      >
        Deliver older response
      </Button>
      <p data-testid="race-state">
        {aborted ? "Old request cancelled" : "First request pending"} ·{" "}
        {returned ? "Old response returned" : "Old response outstanding"}
      </p>
      <AiMasterReaderHost pin={{ ...pin, generation }} load={readerLoad} onReturn={() => setGeneration(1)} />
    </main>
  );
}
export const GenerationRace: Story = { render: () => <GenerationRaceFixture /> };

const many = {
  ...projection,
  records: {
    ...projection.records,
    units: Array.from({ length: 65 }, (_, index) => ({
      ...projection.records.units[0],
      id: "large:" + index,
      order: index,
      content: [{ type: "text", text: "Retained UI paging specimen " + index, media_type: "text/plain" }],
    })),
  },
};
const loadMany: LoadAiMaster = async () => many;
export const LaterPage: Story = {
  render: () => (
    <AiMasterReaderHost pin={pin} location={{ ...pin, unit_id: "large:60" }} load={loadMany} onReturn={() => {}} />
  ),
};

const unicode = structuredClone(projection);
unicode.records.units[2].content[0].text =
  "😀 before café after\n" + "Complete retained text\n".repeat(800) + "FULL END";
const loadUnicode: LoadAiMaster = async () => unicode;
const unicodeSource = { ...source, char_start: 9, char_end: 13, quote: "café" };
export const UnicodeSource: Story = {
  render: () => <AiMasterReaderHost pin={pin} source={unicodeSource} load={loadUnicode} onReturn={() => {}} />,
};

const partialContext = {
  manifest: projection.manifest,
  ...projection.records,
  units: projection.records.units.slice(0, 2),
  readIssues: ["Attachment read issue: asset:shared: missing bytes", "records/partial.jsonl: unavailable"],
};
const loadPartial: LoadAiMaster = async () => partialContext;
export const PartialContext: Story = {
  render: () => <AiMasterReaderHost pin={pin} load={loadPartial} onReturn={() => {}} />,
};
