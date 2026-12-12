// Byline: Codex · GPT-5 · 2026-09-12 (context-only live checkpoint rail contract)
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

function source(path) {
  return readFileSync(new URL(path, import.meta.url), "utf8");
}

const checkpoints = source("../src/lib/proffer-context-checkpoints.ts");
const rail = source("../src/components/intake/context-flow-rail.tsx");
const preview = source("../src/components/sbv/proffer-preview-client.tsx");
const operatorPreview = source("../src/components/sbv/proffer-operator-preview.tsx");
const types = source("../src/lib/shared/types.ts");
const platformTypes = source("../src/lib/generated/platform-api.d.ts").replace(/\/\*[\s\S]*?\*\//g, "");

test("the UI receipt contract uses raw source verification and never labels it custody", () => {
  assert.match(types, /type ProfferPreviewReceipt = components\["schemas"\]\["ProfferPreviewReceipt"\]/);
  const receiptTypes = platformTypes.match(/\bProfferPreviewReceipt:\s*\{\s*receipt_type:\s*([^;]+);/)?.[1];
  assert.ok(receiptTypes, "the generated API declares the receipt type");
  assert.match(receiptTypes, /"raw_source_verification"/);
  assert.doesNotMatch(receiptTypes, /custody/i);
  assert.match(preview, /PROFFER_CONTEXT_CHECKPOINTS\.map/);
  assert.match(operatorPreview, /checkpointLabel\(receipt\.receipt_type\)/);
  assert.doesNotMatch(checkpoints, /custody/i);
  assert.doesNotMatch(rail, /custody/i);
  assert.doesNotMatch(operatorPreview, />[^<{]*custody[^<{]*</i);
  assert.match(operatorPreview, /Context acceptance state/);
});

