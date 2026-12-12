// Byline: Codex · GPT-6 · 2026-09-13 (Context Review workspace contract)
// Byline: Claude Code · Opus 5.5 · 2026-09-27 (sidebar pin follows the Sources copy)
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const surface = readFileSync(new URL("../src/components/sbv/proffer-operator-preview.tsx", import.meta.url), "utf8");
const review = readFileSync(new URL("../src/components/sbv/proffer-preview-client.tsx", import.meta.url), "utf8");
// The resource list moved into its own compact component (2026-09-20); its contract text lives there.
const resourceList = readFileSync(new URL("../src/components/sbv/review-resource-list.tsx", import.meta.url), "utf8");
// `platform-message-viewer.tsx` (Codex · GPT-5.6 · 2026-08-29) was superseded by the
// fuller SBV port (Claude Code · Opus 5 · 2026-09-20): message-thread-view.tsx is now
// the reader, fed by message-bubble.tsx / attachment-preview.tsx.
const viewer = [
  "../src/components/sbv/message-thread-view.tsx",
  "../src/components/sbv/message-bubble.tsx",
  "../src/components/sbv/attachment-preview.tsx",
]
  .map((path) => readFileSync(new URL(path, import.meta.url), "utf8"))
  .join("\n");
const flow = readFileSync(new URL("../src/components/intake/context-flow-rail.tsx", import.meta.url), "utf8");
const navigation = readFileSync(new URL("../src/surfaces/primary/navigation.ts", import.meta.url), "utf8");
const sidebar = readFileSync(new URL("../src/components/layout/app-sidebar.tsx", import.meta.url), "utf8");
const desk = readFileSync(new URL("../src/surfaces/primary/evidence-operations-desk.tsx", import.meta.url), "utf8");
const tools = readFileSync(new URL("../src/components/tools/atomic-tools.tsx", import.meta.url), "utf8");
const client = readFileSync(new URL("../src/lib/api-client.ts", import.meta.url), "utf8");

test("the primary surface retains Sources, Activity and the Library & Review reader", () => {
  for (const title of ["Sources", "Activity", "Library & Review"]) assert.ok(navigation.includes(`title: "${title}"`));
  assert.match(sidebar, /Sources/);
  assert.match(sidebar, /Activity/);
  assert.match(sidebar, /Read/);
  assert.match(desk, /Open Review workspace/);
  assert.match(review, /Context Review workspace/);
  assert.match(flow, /Checkpoint completion is separate from saved artifact availability/);
});

test("direct Review entry uses a resource list instead of manual opaque-handle plumbing", () => {
  assert.match(review, /Sources and proposals/);
  assert.match(review, /listProfferProposalResources\(mode, \{ limit: 50 \}/);
  // AMENDED 2026-09-25 (Claude Code · Opus 5.5): since 21a4872 (owner 2026-09-24, "still
  // fucked") the landing run is the most-processed non-failed run, falling back to the newest;
  // the old `selectResource(response.items[0].preview_handle)` pin failed on main from then on.
  assert.match(review, /selectResource\(\(reviewable\[0\] \?\? response\.items\[0\]\)\.preview_handle\)/);
  assert.match(review, /query\.get\("resource"\)/);
  assert.match(review, /query\.get\("preview_handle"\)/);
  assert.match(review, /query\.get\("attempt"\)/);
  assert.match(review, /Start intake/);
  // AMENDED 2026-09-25 (Claude Code · Opus 5.5): the one-line-per-run list (owner 2026-09-20
  // 23:10, "massive and hard to nav") dropped the six-line card and its "Committed readback"
  // label; the representation detail stays on each row's tooltip. This pin was stale on main.
  assert.match(resourceList, /aria-label="Sources and proposals"/);
  assert.match(resourceList, /resource\.representation_detail/);
  assert.match(client, /\/api\/proffer\/proposal-resources/);
  assert.match(client, /context_review_resources/);
  assert.doesNotMatch(review, /draftHandle|proffer-preview-handle|Attach to an import|Enter the preview handle/);
});

test("the Review workspace exposes every required operator view", () => {
  for (const label of [
    "Overview",
    "Source records",
    "Chunks",
    "Entities",
    "Relationships",
    "Graph",
    "Attachments / files",
    "Lineage",
    "Warnings",
    "Attempts / runs",
  ]) assert.match(surface, new RegExp(`label: "${label.replaceAll("/", "\\/")}"`));
  assert.match(surface, /aria-label="Context review views"/);
  // Owner ruling 2026-09-20 23:48 (docs/pending-review/2026-09-20-review-screen-layout-diagnosis.md):
  // The operator's selection wins. Otherwise open Messages, Calls, or retained Records if available.
  assert.match(
    surface,
    /const tab: ReviewTab\s*=\s*pickedTab\s*\?\?\s*\(\s*messagingSource\s*\?\s*"messages"\s*:\s*callsSource\s*\?\s*"calls"\s*:\s*content\?\.records\.length\s*\?\s*"records"\s*:\s*"overview"\s*\)/,
  );
});

test("available source records, chunks, files, and lineage use returned API data", () => {
  assert.match(client, /getProfferPreviewContent/);
  assert.match(client, /record_cursor/);
  assert.match(client, /chunk_cursor/);
  assert.match(surface, /content\.records\.map/);
  assert.match(surface, /content\.chunks\.map/);
  assert.match(surface, /content\.attachments\.map/);
  assert.match(surface, /record\.source_locator_ref/);
  assert.match(surface, /content\.chunk_generation\?\.generation_ref/);
  assert.match(surface, /piece\.byte_start/);
  assert.match(surface, /piece\.sha256/);
});

test("entities come from the extraction panel; relationships and graph stay truthful and do not fabricate rows", () => {
  // 2026-09-26 (Claude Code · Opus 5.5): the Entities tab renders the entity/event extraction panel
  // (propose, correct, commit) instead of the old "unavailable" placeholder.
  assert.match(
    surface,
    /tab === "entities"\s*&&\s*\(preview\.results\?\.source_kind === "ai_chat"\s*\?\s*\(\s*<p\b[^>]*>\s*AI entity, event, timeline and artifact proposals use the native context candidate reader\.[^<]*<\/p>\s*\)\s*:\s*\(\s*<EntitiesPanel\s+previewHandle=\{snapshot\.preview_handle\}\s+mode=\{snapshot\.matter_mode\}\s+extractionUnavailableReason=/,
  );
  assert.match(surface, /Relationship rows will appear here when the backend returns/);
  assert.match(surface, /This view needs a read API that returns attempt-bound nodes, relationships, and write receipts/);
  assert.doesNotMatch(surface, /demoEntit|sampleNode|mockRelationship|fakeGraph/i);
});

test("SurrealDB is explicitly later and manual", () => {
  assert.match(surface, /SurrealDB projection is separate/);
  assert.match(surface, /later, manual projection/);
  assert.match(surface, /is not run\s+or implied by this Context review/);
});

test("attempt history limitations, warnings, events, and receipts remain visible", () => {
  assert.match(surface, /attempts_complete/);
  assert.match(surface, /Compare attempts and edit-template rerun remain unavailable/);
  assert.match(surface, /snapshot\.unavailable_controls/);
  assert.match(surface, /snapshot\.stages\.filter/);
  assert.match(surface, /Replayable events/);
  assert.match(surface, /Context receipts/);
  assert.match(surface, /layer\.layer === "n8n"/);
});

test("operator controls are server projected and approval is attempt-bound", () => {
  assert.match(surface, /snapshot\.valid_actions/);
  assert.match(surface, /Approve this attempt/);
  assert.match(surface, /disabled=\{actionPending \|\| !decisionReady\}/);
  assert.match(review, /normalized records, source locators, and every required completed receipt/);
  assert.doesNotMatch(surface, /retryStage\(|cancelOperation\(|resumeCheckpoint\(|applyRepair\(/);
});

test("later-review annotations stay reversible and preserve actor and attempt provenance", () => {
  assert.match(surface, /Potential future use/);
  assert.match(surface, /reversible Context annotation/);
  assert.match(surface, /Mark for later review/);
  assert.match(surface, /item\.attempt_id/);
  assert.match(surface, /item\.actor_username/);
  assert.match(review, /createProfferPotentialPromotionFlag/);
  assert.match(review, /listProfferPotentialPromotionFlags/);
});

test("DuckDB tools remain governed under the Go-managed extraction overview", () => {
  assert.match(surface, /Go-managed structured extraction/);
  assert.match(surface, /DuckDB is the primary ELT path/);
  // AMENDED 2026-10-02 (Claude Code · Opus 5.5): the tool catalog left Review. Its run service
  // (/api/monitored-actions) was never built, so on Review it only said "Execution unavailable";
  // D-159 keeps tool catalogs off Review. The catalog stays on the Tools page.
  assert.doesNotMatch(surface, /<AtomicTools/);
  assert.match(tools, /requiredToolTerm/);
  assert.doesNotMatch(surface, /textarea[^>]+sql|executeSql|runSql/i);
});

test("visible Review copy stays within Context scope", () => {
  const userFacingSources = [surface, review, viewer, flow, navigation, sidebar, desk];
  for (const source of userFacingSources) {
    assert.doesNotMatch(source, />[^<{]*(?:evidence|custody)[^<{]*</i);
  }
});
