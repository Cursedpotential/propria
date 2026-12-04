/**
 * Checks a successful JSON response against the generated response schema of its operation.
 *
 * The operation is found by matching the request's method and path against the path templates in the keys of
 * `apiResponseSchemas` (the only list of routes). When two templates match, the one with a literal segment at the
 * first position where they differ wins over the one with a `{param}` there. A request with no matching entry is not
 * checked. A mismatch throws `ApiError`; the message names the operation key and the Zod issue paths and codes, never
 * response values.
 */
import { apiResponseSchemas, type ApiOperationKey } from "./generated/api-response-schemas";

export { apiResponseSchemas };

interface Route {
  key: ApiOperationKey;
  method: string;
  /** Path segments; `null` marks a `{param}` segment. */
  segments: (string | null)[];
}

const routes: Route[] = (Object.keys(apiResponseSchemas) as ApiOperationKey[]).map((key) => {
  const space = key.indexOf(" ");
  return {
    key,
    method: key.slice(0, space),
    segments: splitPath(key.slice(space + 1)).map((s) => (/^\{[^}]+\}$/.test(s) ? null : s)),
  };
});

function splitPath(path: string): string[] {
  return path.split("/").filter((s) => s !== "");
}

/** Negative when `a` is more specific than `b`: literal beats param at the first differing segment. */
function compareSpecificity(a: Route, b: Route): number {
  for (let i = 0; i < a.segments.length; i++) {
    const aLiteral = a.segments[i] !== null;
    const bLiteral = b.segments[i] !== null;
    if (aLiteral !== bLiteral) return aLiteral ? -1 : 1;
  }
  return 0;
}

/** All operation keys whose template matches, most specific first. */
export function matchingOperationKeys(method: string, path: string): ApiOperationKey[] {
  const verb = method.toUpperCase();
  const pathOnly = path.split(/[?#]/, 1)[0];
  const segments = splitPath(pathOnly);
  return routes
    .filter(
      (r) =>
        r.method === verb &&
        r.segments.length === segments.length &&
        r.segments.every((s, i) => s === null || s === segments[i])
    )
    .sort(compareSpecificity)
    .map((r) => r.key);
}

/** The operation key a request resolves to, or undefined when the map has no entry for it. */
export function resolveOperationKey(method: string, path: string): ApiOperationKey | undefined {
  return matchingOperationKeys(method, path)[0];
}

export interface ResponseIssue {
  path: PropertyKey[];
  code: string;
}

/** `.a[].b:code` per issue, repeated issues counted; same shape as scripts/check-api-schemas.mjs. */
export function describeIssues(issues: readonly ResponseIssue[]): string {
  const counts = new Map<string, number>();
  for (const i of issues) {
    const path = i.path.map((p) => (typeof p === "number" ? "[]" : `.${String(p)}`)).join("") || "(root)";
    const key = `${path}:${i.code}`;
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return [...counts].map(([k, n]) => (n > 1 ? `${k}x${n}` : k)).join(" ");
}

/**
 * Returns the reason a body does not match its operation's schema, or undefined when it matches or has no schema.
 * The body itself is never part of the reason.
 */
export function responseMismatch(method: string, path: string, body: unknown): string | undefined {
  const key = resolveOperationKey(method, path);
  if (key === undefined) return undefined;
  const parsed = apiResponseSchemas[key].safeParse(body);
  if (parsed.success) return undefined;
  return `Response does not match schema for ${key}: ${describeIssues(parsed.error.issues)}`;
}
