import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import React from "react";
import * as jsxRuntime from "react/jsx-runtime";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const source = readFileSync(new URL("../src/components/endpoint-registry/EndpointRegistryCard.tsx", import.meta.url), "utf8");
const output = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2022,
    jsx: ts.JsxEmit.ReactJSX,
  },
}).outputText;
const routes = {
  workspace: { path: "workspace", fullPath: "/workspace" },
  mobile: { path: "messages", fullPath: "/m/messages" },
  param: { path: "package/$id", fullPath: "/package/$id" },
};

function renderRegistry(queryResult) {
  const module = { exports: {} };
  runInNewContext(output, {
    module, exports: module.exports, URL,
    require(name) {
      if (name === "react") return React;
      if (name === "react/jsx-runtime") return jsxRuntime;
      if (name === "@tanstack/react-router") return { useRouter: () => ({ routesById: routes }) };
      if (name === "@tanstack/react-query") return {
        useQuery(options) {
          assert.equal(options.queryKey[0], "service-port-registry");
          return { refetch() {}, ...queryResult };
        },
      };
      throw new Error("Unexpected dependency " + name);
    },
  });
  return renderToStaticMarkup(React.createElement(module.exports.EndpointRegistryCard));
}

const allocation = {
  product: "Example",
  family: "http",
  service: "legacy allocation",
  client_endpoint: "https://allocation.example.test",
  canonical_backend_port: 1234,
  allocation_status: "historical",
};

const observed = {
  as_of: "2026-12-25T02:00:00Z",
  sources: [
    { source: "Fleet inventory", status: "observed", as_of: "2026-12-25T02:00:00Z" },
    { source: "Host listeners", status: "unavailable", as_of: null, detail: "No observation returned" },
  ],
  endpoints: [
    { id: "safe", name: "private ingress", address: "https://private.example.test", visibility: "private", kind: "ingress", source: "Fleet inventory", status: "approved", health: "not_checked", as_of: "2026-12-25T02:00:00Z" },
    { id: "internal", name: "internal service", address: "https://internal.example.test", visibility: "internal", kind: "service", source: "Fleet inventory", status: "configured", health: "unknown" },
    { id: "raw", name: "raw address", address: "https://192.0.2.1", visibility: "private", kind: "ingress", source: "Fleet inventory", status: "configured", health: "unknown" },
    { id: "http", name: "plain HTTP", address: "http://plain.example.test", visibility: "public", kind: "ingress", source: "Fleet inventory", status: "configured", health: "unknown" },
    { id: "unknown", name: "address unavailable", address: null, visibility: "unknown", kind: "listener", source: "Fleet inventory", status: "unknown", health: "unknown" },
  ],
};

test("renders old allocation-only responses without inventing observations or health", () => {
  const html = renderRegistry({ data: { endpoints: [allocation, { ...allocation, product: "Reserved example", service: "reserved allocation", client_endpoint: null, allocation_status: "reserved" }] } });
  assert.match(html, /Fleet observations unavailable/);
  assert.match(html, /Declared allocations \(2 of 2\)/);
  assert.match(html, /Observed fleet \(0 of 0\)/);
  assert.match(html, /allocation\.example\.test/);
  assert.doesNotMatch(html, /href="https:\/\/allocation\.example\.test"/);
  assert.match(html, /historical/);
  assert.match(html, /reserved allocation/);
  assert.match(html, /Not reported/);
  assert.match(html, /Not checked/);
});

test("renders independent fleet provenance, coverage, and status; only suitable HTTPS ingress is an open link", () => {
  const html = renderRegistry({ data: { endpoints: [allocation], observed } });
  assert.match(html, /Observed fleet \(5 of 5\)/);
  assert.match(html, /Desktop routes \(2 of 2\)/);
  assert.match(html, /Mobile routes \(1 of 1\)/);
  assert.match(html, /2026-12-25T02:00:00Z/);
  assert.match(html, /Host listeners/);
  assert.match(html, /unavailable/);
  assert.match(html, /No observation returned/);
  assert.match(html, /approved/);
  assert.match(html, /not checked/);
  assert.match(html, /href="https:\/\/private\.example\.test"/);
  for (const address of ["https://internal.example.test", "https://192.0.2.1", "http://plain.example.test", "https://allocation.example.test"]) {
    assert.ok(html.includes(address), address + " is still visible and copyable");
    assert.ok(!html.includes('href="' + address + '"'), address + " is not a browser link");
  }
  assert.match(html, /Not reported/);
  assert.doesNotMatch(html, /href="\/package\/\$id"/);
});

test("failed or missing fleet responses still show registered application routes", () => {
  const unavailable = renderRegistry({ isError: true });
  assert.match(unavailable, /Service registry unavailable/);
  assert.match(unavailable, /href="\/workspace"/);
  const stale = renderRegistry({ isError: true, data: { endpoints: [], observed } });
  assert.match(stale, /Previously retrieved inventory/);
  assert.match(stale, /2026-12-25T02:00:00Z/);
});
