// Byline: Codex · GPT-6 · 2026-10-21. Synthetic APIs only; uses the actual Read page.
import { useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import ReadPage from "@/app/read/page";
import type { AiPackageReadBinding } from "@/components/packages/ai-context-package-workspace";
import type { AiMasterPackage } from "@/lib/ai-master-reader-model";
import type { ReopenedMasterRecords } from "@/lib/ai-master-reader-loader";
import type { ContextPackageSnapshot } from "@/lib/context-package-client";
import type { AiMasterSource } from "@/lib/ai-master-search";
import conversation from "@/lib/fixtures/u04-reopened-master.json";
import archive from "@/lib/fixtures/u04-archive-master.json";

const projection = conversation as ReopenedMasterRecords;
const source: AiMasterSource = {
  contract: "portable-ai-source/v1",
  master_id: projection.manifest.master_id,
  generation: projection.manifest.generation,
  unit_id: "unit:2",
  branch_id: "branch:alternative",
  block_index: 0,
  coordinate_system: "unicode_codepoints",
  char_start: 0,
  char_end: 11,
  quote: "Tool result",
  source_refs: projection.records.units[2].source_refs,
  origin: "ai",
  promotion_policy: "forbidden",
};
const HANDLE = "synthetic-retained-package";
type ScenarioProps = {
  unavailable?: boolean;
  interrupted?: boolean;
  archivePackage?: boolean;
  missingAsset?: boolean;
  chunkResults?: boolean;
};

/** Supply the existing BFF package response with no writes and an explicitly unmapped second result.
 * Inputs: story scenario. Output: reversible fetch fixture. Effects: story-only GET handling.
 * Pick for testing the real package hooks/editor; no production transport is claimed.
 */
function installApi({ args }: { args: ScenarioProps }) {
  const previous = globalThis.fetch;
  let nextPageReads = 0;
  globalThis.fetch = async (input, init) => {
    const request = new Request(
      new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url, location.origin),
      init
    );
    if (request.method !== "GET") throw new Error("This read-only fixture prohibits writes");
    if (new URL(request.url).pathname !== `/api/context/packages/${HANDLE}`) return new Response("{}", { status: 404 });
    if (args.unavailable)
      return Response.json(
        { detail: "Synthetic extraction results unavailable; raw retained source is independent." },
        { status: 503 }
      );
    const cursor = new URL(request.url).searchParams.get("cursor");
    if (args.chunkResults && cursor && nextPageReads++ === 0)
      return Response.json(
        { detail: "Synthetic next result page interrupted; loaded results remain available." },
        { status: 503 }
      );
    const stage = {
      stage: "chunk",
      tool: "chonkie",
      run_id: "run:synthetic:chunk",
      result_ref: "result:synthetic:chunk:1",
      receipt_ref: "receipt:synthetic:chunk:1",
      status: "partial",
      input_ref: "result:synthetic:split:1",
    };
    if (args.chunkResults && cursor)
      return Response.json({
        package_ref: "fixture:package",
        source_ref: "fixture://conversation",
        source_version_ref: "fixture:version",
        source_type: "ai_chat",
        revision: "fixture:r1",
        metadata: { stage },
        sections: [{ id: "chunks", label: "Chunks", count: 3, available: true }],
        items: [
          {
            id: "result:page2",
            kind: "chunk",
            label: "Synthetic exact result",
            fields: {
              text: "Distinct repeated result on page two. PAGE-TWO-END",
              stage: { ...stage, result_ref: "result:synthetic:chunk:2" },
            },
            source_refs: [source],
            edges: [],
            review_state: "unreviewed",
            revision: "r2",
            capabilities: [],
          },
        ],
        next_cursor: null,
        capabilities: [],
      });
    return Response.json({
      package_ref: "fixture:package",
      source_ref: "fixture://conversation",
      source_version_ref: "fixture:version",
      source_type: "ai_chat",
      revision: "fixture:r1",
      metadata: { extraction_status: "partial" },
      sections: [{ id: "chunks", label: "Chunks", count: args.chunkResults ? 3 : 2, available: true }],
      items: [
        {
          id: "result:exact",
          kind: "chunk",
          label: "Synthetic exact result",
          fields: {
            text: args.chunkResults
              ? "Tool result; " +
                "Complete retained result text. ".repeat(100) +
                "RESULT-END <script>literal content</script>"
              : "Tool result; partial extraction remains separate from raw context.",
            ...(args.chunkResults ? { stage } : {}),
          },
          source_refs: [source as unknown as Record<string, unknown>],
          edges: [],
          review_state: "unreviewed",
          revision: "r1",
          capabilities: ["edit"],
        },
        {
          id: "result:unmapped",
          kind: "chunk",
          label: "Synthetic legacy range",
          fields: { text: "No native component mapping" },
          source_refs: [{ contract: "ai-topic-source/v1", turn_start: 4, turn_end: 8 }],
          edges: [],
          review_state: "unreviewed",
          revision: "r1",
          capabilities: [],
        },
      ],
      next_cursor: args.chunkResults ? "opaque:next:2" : null,
      capabilities: [],
    } satisfies ContextPackageSnapshot);
  };
  return () => {
    globalThis.fetch = previous;
  };
}

/** Mount the actual Read route with host-injected retained reads and the real package query client.
 * Inputs: synthetic failure/reader scenarios. Output: real page-to-reader-to-result composition.
 * Effects: only the synthetic BFF reads and local route state. The production resolver stays absent.
 */
function Scenario(props: ScenarioProps) {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } })
  );
  const [router] = useState(() => {
    let reads = 0;
    const archiveData = structuredClone(archive) as AiMasterPackage;
    if (props.missingAsset) {
      archiveData.manifest.assets[0].status = "unresolved";
      archiveData.manifest.assets[0].unresolved_reason =
        "Synthetic missing binding: retained occurrence has no available member bytes.";
      archiveData.readIssues = ["Synthetic archive byte read unavailable; other members remain readable."];
    }
    const data = props.archivePackage ? archiveData : projection;
    const binding: AiPackageReadBinding = {
      pin: { master_id: data.manifest.master_id, generation: data.manifest.generation },
      load: async () => {
        if (props.interrupted && reads++ === 0) throw new Error("Synthetic retained read interrupted");
        return data;
      },
      sourceForItem: (item) =>
        !props.archivePackage && ["result:exact", "result:page2"].includes(item.id) ? source : undefined,
    };
    const root = createRootRoute();
    const route = createRoute({
      getParentRoute: () => root,
      path: "/read",
      component: () => <ReadPage resolveAiPackage={(handle) => (handle === HANDLE ? binding : undefined)} />,
    });
    return createRouter({
      routeTree: root.addChildren([route]),
      history: createMemoryHistory({
        initialEntries: [`/read?package=${HANDLE}&section=chunks&item=result%3Aexact&mode=LIVE`],
      }),
    });
  });
  return (
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}

const meta = {
  title: "Packages/AI context page",
  component: Scenario,
  beforeEach: installApi,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof Scenario>;
export default meta;
type Story = StoryObj<typeof meta>;
export const PackageReaderReturn: Story = {};
export const ResultsUnavailable: Story = { args: { unavailable: true } };
export const RetainedReadRetry: Story = { args: { interrupted: true } };
export const ArchivePackage: Story = { args: { archivePackage: true } };
export const ArchiveMissingAsset: Story = { args: { archivePackage: true, missingAsset: true } };

export const ChunkResultInspection: Story = { args: { chunkResults: true } };
