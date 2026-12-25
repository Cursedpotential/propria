import test from "node:test";
import assert from "node:assert/strict";
import { buildSync } from "esbuild";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { outputFiles } = buildSync({
  entryPoints: [fileURLToPath(new URL("../src/lib/geo-client.ts", import.meta.url))],
  write: false,
  bundle: true,
  platform: "node",
  format: "cjs",
  external: ["react", "react/*", "@tanstack/react-query"],
});
const module = { exports: {} };
new Function("module", "exports", "require", outputFiles[0].text)(module, module.exports, require);
const { GEO_LEDGER_CONTRACT, decodeGeoSourceCatalog, isGeoLedgerSummary } = module.exports;

test("the recorded ledger is explicit even when empty", () => {
  const source = { contract: GEO_LEDGER_CONTRACT, sha256: "a".repeat(64) };
  assert.deepEqual(decodeGeoSourceCatalog({ contract: GEO_LEDGER_CONTRACT, items: [] }), {
    contract: GEO_LEDGER_CONTRACT,
    items: [],
  });
  assert.equal(decodeGeoSourceCatalog({ contract: GEO_LEDGER_CONTRACT, items: [source] }).items[0], source);
  assert.equal(isGeoLedgerSummary({ contract: GEO_LEDGER_CONTRACT }), true);
  assert.equal(isGeoLedgerSummary({ points: 2 }), false);
});

test("legacy array is compatible, unknown or mixed catalog fails closed", () => {
  assert.deepEqual(decodeGeoSourceCatalog([]), { items: [] });
  assert.throws(() => decodeGeoSourceCatalog({ contract: "unknown", items: [] }), /contract/);
  assert.throws(() => decodeGeoSourceCatalog({ contract: GEO_LEDGER_CONTRACT, items: [{}] }), /contract/);
});
