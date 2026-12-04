// Measures the generated response schemas against the live platform API.
// GET operations only. Never prints or stores response bodies or field values: only method, path template,
// HTTP status, verdict, and for a failure the Zod issue paths and codes. One request at a time, 20 s timeout.
// Also proves the API client's operation matcher (src/lib/api-response-check.ts): every concrete URL requested here must
// resolve back to its own operation key, and every key with its {params} filled by a placeholder must resolve to itself.
// Exit code: 1 if any operation FAILs or the matcher misresolves, otherwise 0.
import { fileURLToPath, pathToFileURL } from "node:url";
import { build } from "esbuild";
import { operationList } from "./lib/openapi-operations.mjs";

const base = process.env.VITE_API_URL;
if (!base) {
  console.error("VITE_API_URL is not set; set it to the platform API origin.");
  process.exit(1);
}
const origin = base.replace(/\/+$/, "");
const TIMEOUT_MS = 20_000;

// Load the generated TypeScript map through a throwaway bundle (zod stays external).
const outfile = fileURLToPath(new URL("../node_modules/.cache/check-api-schemas/schemas.mjs", import.meta.url));
await build({
  entryPoints: [fileURLToPath(new URL("../src/lib/api-response-check.ts", import.meta.url))],
  bundle: true,
  format: "esm",
  platform: "node",
  external: ["zod"],
  outfile,
  logLevel: "error",
});
const { apiResponseSchemas, matchingOperationKeys, resolveOperationKey } = await import(pathToFileURL(outfile).href);

// Matcher check over the whole map, no requests: fill each {param} with a placeholder and resolve.
let matcherFailures = 0;
let ambiguities = 0;
for (const key of Object.keys(apiResponseSchemas)) {
  const [method, template] = key.split(" ");
  const concrete = template.replace(/\{\w+\}/g, "placeholder-x");
  const matches = matchingOperationKeys(method, concrete);
  if (matches[0] !== key) {
    console.log(`MATCHER FAIL ${key} -> ${matches[0] ?? "(none)"}`);
    matcherFailures++;
  }
  if (matches.length > 1) {
    console.log(`MATCHER AMBIGUOUS ${key} also matches ${matches.filter((k) => k !== key).join(", ")}`);
    ambiguities++;
  }
}
console.log(`Matcher self-resolution: ${Object.keys(apiResponseSchemas).length} keys, ${matcherFailures} fail, ${ambiguities} with other matches
`);

const specRes = await fetch(`${origin}/openapi.json`, { signal: AbortSignal.timeout(TIMEOUT_MS) });
if (!specRes.ok) {
  console.error(`GET openapi.json failed: HTTP ${specRes.status}`);
  process.exit(1);
}
const spec = await specRes.json();

const pathParamsOf = (op) => [...op.path.matchAll(/\{(\w+)\}/g)].map((m) => m[1]);
const gets = operationList(spec)
  .filter((op) => op.method === "GET")
  .sort((a, b) => pathParamsOf(a).length - pathParamsOf(b).length || (a.path < b.path ? -1 : 1));

// Bodies of successful GETs, in memory only, to find ids for parameterised paths.
const bodies = new Map();

function firstListItem(body) {
  if (Array.isArray(body)) return body[0];
  if (body && typeof body === "object") {
    const arrays = Object.values(body).filter(Array.isArray);
    if (arrays.length === 1) return arrays[0][0];
  }
  return undefined;
}

// Fill each path parameter from the first row of its parent collection, only when that collection was already fetched
// and the row carries the parameter under its own name or "id".
function fillPath(op) {
  let concrete = op.path;
  for (const name of pathParamsOf(op)) {
    const token = `{${name}}`;
    const parent = concrete.slice(0, concrete.indexOf(token)).replace(/\/+$/, "");
    const row = bodies.has(parent) ? firstListItem(bodies.get(parent)) : undefined;
    const id = row && typeof row === "object" ? (row[name] ?? row.id) : undefined;
    if (typeof id !== "string" && typeof id !== "number") return undefined;
    concrete = concrete.replace(token, encodeURIComponent(String(id)));
  }
  return concrete;
}

function describeIssues(issues) {
  const counts = new Map();
  for (const i of issues) {
    const path = i.path.map((p) => (typeof p === "number" ? "[]" : `.${String(p)}`)).join("") || "(root)";
    const key = `${path}:${i.code}`;
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return [...counts].map(([k, n]) => (n > 1 ? `${k}x${n}` : k)).join(" ");
}

const tally = {};
const bump = (k) => (tally[k] = (tally[k] ?? 0) + 1);
const line = (op, status, verdict) => console.log(`${op.method} ${op.path} ${status} ${verdict}`);

for (const op of gets) {
  const key = `${op.method} ${op.path}`;
  const schema = apiResponseSchemas[key];
  if (!schema) {
    line(op, "-", "SKIPPED(no typed JSON success schema)");
    bump("SKIPPED(no typed JSON success schema)");
    continue;
  }
  const required = op.parameters.filter((p) => p.required);
  if (required.some((p) => p.in === "query" || p.in === "header" || p.in === "cookie")) {
    line(op, "-", "SKIPPED(required non-path parameter)");
    bump("SKIPPED(required non-path parameter)");
    continue;
  }
  const concrete = fillPath(op);
  if (concrete === undefined) {
    line(op, "-", "SKIPPED(needs id)");
    bump("SKIPPED(needs id)");
    continue;
  }
  let status = "-";
  try {
    const res = await fetch(`${origin}${concrete}`, { method: "GET", headers: { accept: "application/json" }, signal: AbortSignal.timeout(TIMEOUT_MS) });
    status = String(res.status);
    const text = await res.text();
    if (!res.ok) {
      line(op, status, `SKIPPED(HTTP ${status})`);
      bump("SKIPPED(non-2xx)");
      continue;
    }
    let json;
    try {
      json = JSON.parse(text);
    } catch {
      line(op, status, "FAIL(body is not JSON)");
      bump("FAIL");
      continue;
    }
    bodies.set(concrete, json);
    const resolved = resolveOperationKey("GET", concrete);
    if (resolved !== key) {
      console.log(`MATCHER FAIL ${concrete} resolved to ${resolved ?? "(none)"}, expected ${key}`);
      matcherFailures++;
    } else {
      bump("MATCHER OK (concrete URL)");
    }
    const parsed = schema.safeParse(json);
    if (parsed.success) {
      line(op, status, "PASS");
      bump("PASS");
    } else {
      line(op, status, `FAIL ${describeIssues(parsed.error.issues)}`);
      bump("FAIL");
    }
  } catch (e) {
    const reason = e?.name === "TimeoutError" ? "timeout 20s" : `request error ${e?.name ?? "Error"}`;
    line(op, status, `SKIPPED(${reason})`);
    bump(`SKIPPED(${reason})`);
  }
}

console.log(`\nGET operations: ${gets.length}`);
for (const [k, n] of Object.entries(tally).sort()) console.log(`  ${k}: ${n}`);
console.log(`  MATCHER FAIL: ${matcherFailures}`);
process.exit(tally.FAIL || matcherFailures ? 1 : 0);
