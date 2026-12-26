import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const compile = (source) =>
  "data:text/javascript;base64," +
  Buffer.from(
    ts.transpileModule(source, {
      compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 },
    }).outputText
  ).toString("base64");
const base = new URL("../src/app/unit-workspace/", import.meta.url);
const geo = compile(await readFile(new URL("geo/geo-scope.ts", base), "utf8"));
const phone = compile(await readFile(new URL("../src/lib/message-phone-display.ts", import.meta.url), "utf8"));
const workspace = compile(
  (await readFile(new URL("message-workspace-model.ts", base), "utf8"))
    .replace('"./geo/geo-scope"', JSON.stringify(geo))
    .replaceAll('"@/lib/message-phone-display"', JSON.stringify(phone))
);
const { availableDimensions, selectedFacetLabel, facetChips } = await import(
  compile(
    (await readFile(new URL("message-filter-model.ts", base), "utf8")).replace(
      '"./message-workspace-model"',
      JSON.stringify(workspace)
    )
  )
);
const { EMPTY_FILTER } = await import(workspace);
const { messageWorkspaceData } = await import(
  compile(await readFile(new URL("../src/lib/message-workspace-data.ts", import.meta.url), "utf8"))
);

test("platform facet only appears for a normalized source; independent values become removable chips", () => {
  assert.deepEqual(availableDimensions(true), ["contact", "platform", "device"]);
  assert.deepEqual(availableDimensions(false), ["contact", "device"]);
  const filter = { ...EMPTY_FILTER, contact: "Contact Person", platform: "sms", device: "Primary phone" };
  assert.deepEqual(facetChips(filter, false), [
    { dimension: "contact", value: "Contact Person" },
    { dimension: "device", value: "Primary phone" },
  ]);
  assert.deepEqual(facetChips({ ...filter, contact: "" }, true), [
    { dimension: "platform", value: "sms" },
    { dimension: "device", value: "Primary phone" },
  ]);
});
test("use actual available label and never show an internal person identifier as a chip fallback", () => {
  const value = "person:116b3dc1-eda3-4d0d-a8ab-f361845df8c1";
  assert.equal(selectedFacetLabel("contact", value, [{ value, label: "Actual contact" }]), "Actual contact");
  assert.equal(selectedFacetLabel("contact", value, []), "Selected contact");
});
test("facet transport uses authenticated relative table endpoint, real dimension, and explicit thread/search scope", async () => {
  const original = globalThis.fetch;
  const signal = new AbortController().signal;
  try {
    globalThis.fetch = async (path, init) => {
      const url = new URL(path, "https://test.invalid");
      assert.equal(url.pathname, "/v1/sms/tables/raw%3Atable/facets");
      assert.equal(url.searchParams.get("dimension"), "device");
      assert.equal(url.searchParams.get("address"), "thread:1");
      assert.equal(url.searchParams.get("q"), "Pixel");
      assert.equal(url.searchParams.get("limit"), "100");
      assert.equal(init.signal, signal);
      assert.equal(init.credentials, "same-origin");
      return {
        ok: true,
        status: 200,
        json: async () => ({ items: [{ value: "Pixel", label: "Pixel" }], has_more: false }),
      };
    };
    assert.deepEqual(
      await messageWorkspaceData.listFacets(
        { table: "raw:table", address: "thread:1", dimension: "device", q: "Pixel" },
        signal
      ),
      { items: [{ value: "Pixel", label: "Pixel" }], has_more: false }
    );
  } finally {
    globalThis.fetch = original;
  }
});
test("compact toolbar uses two selectors, removable chips, and one date jump, not manual range inputs", async () => {
  const source = await readFile(new URL("message-filter-toolbar.tsx", base), "utf8");
  assert.match(source, /aria-label="Filter by"/);
  assert.match(source, /aria-label="Filter value"/);
  assert.match(source, /aria-label="Applied filters"/);
  assert.match(source, /Jump to date\/time/);
  assert.equal((source.match(/enterKeyHint="go"/g) ?? []).length, 1);
  assert.match(source, /event.key !== "Enter"/);
  assert.doesNotMatch(source, /type="datetime-local"|Jump to \(ET\)/);
  assert.doesNotMatch(source, /<summary[^>]*>Jump to date\/time/);
  assert.doesNotMatch(source, /type="(?:date|time)"/);
  assert.match(source, /Advanced filters/);
  assert.doesNotMatch(source, /name="(?:from|to)"/);
});

test("facet chip shows ten-digit US label without replacing the filter's canonical value", () => {
  const value = "+18105550123";
  assert.equal(selectedFacetLabel("contact", value, [{ value, label: value }]), "8105550123");
  assert.deepEqual(facetChips({ ...EMPTY_FILTER, contact: value }, false), [{ dimension: "contact", value }]);
});

test("ranked search uses the same authenticated tables API and preserves real backend/score for addressed and unaddressed results", async () => {
  const original = globalThis.fetch;
  const message = { id: "message:ranked", body: "fixture", lexical_score: 4.25 };
  try {
    globalThis.fetch = async (path, init) => {
      const url = new URL(path, "https://test.invalid");
      assert.equal(url.searchParams.get("sort"), "relevance");
      assert.equal(url.searchParams.get("mode"), "standard");
      assert.equal(url.searchParams.get("q"), "court order");
      assert.equal(init.credentials, "same-origin");
      const addressed = url.pathname.endsWith("/messages");
      if (addressed) assert.equal(url.searchParams.get("address"), "thread:one");
      return {
        ok: true,
        status: 200,
        json: async () => ({ items: addressed ? [{ message }] : [message], total: 1, search_backend: "bm25" }),
      };
    };
    const request = { table: "message", q: "court order", mode: "standard", sort: "relevance", offset: 0, limit: 20 };
    for (const address of [undefined, "thread:one"]) {
      const result = await messageWorkspaceData.readWindow({ ...request, address });
      assert.equal(result.search_backend, "bm25");
      assert.equal(result.items[0].lexical_score, 4.25);
    }
  } finally {
    globalThis.fetch = original;
  }
});
test("advanced search exposes literal, full-text and fuzzy with explicit ranked order, no semantic pretense", async () => {
  const source = await readFile(new URL("message-filter-toolbar.tsx", base), "utf8");
  assert.match(source, /option value="standard">Full-text/);
  assert.match(source, /option value="literal"/);
  assert.match(source, /option value="fuzzy"/);
  assert.match(source, /option value="chronological"/);
  assert.match(source, /option value="relevance"/);
  assert.doesNotMatch(source, /Semantic search/);
});
