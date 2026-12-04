// Literal field comparison only: no timestamp conversion, alias guessing or normalization.
export interface FieldValue {
  exists: boolean;
  value: unknown;
}

/** Resolve an explicit JSON pointer, retaining the distinction between missing and null.
 * Input: a stored JSON value and pointer. Output: existence and exact value.
 * Pure; never reads inherited properties or treats a missing key as null.
 */
export function pointerValue(root: unknown, pointer: string): FieldValue {
  if (pointer === "") return { exists: true, value: root };
  if (!pointer.startsWith("/") || /~(?![01])/u.test(pointer)) return { exists: false, value: undefined };
  let value = root;
  for (const encoded of pointer.slice(1).split("/")) {
    const key = encoded.replaceAll("~1", "/").replaceAll("~0", "~");
    if (value === null || typeof value !== "object" || !Object.hasOwn(value, key))
      return { exists: false, value: undefined };
    value = (value as Record<string, unknown>)[key];
  }
  return { exists: true, value };
}

/** Enumerate all retained field paths iteratively without removing any source fields.
 * Input: stored JSON. Output: selectable escaped paths, including the whole value.
 * Pure; container paths and leaf paths are both inspectable.
 */
export function pointerOptions(root: unknown): string[] {
  const options: string[] = [];
  const pending: Array<{ value: unknown; path: string }> = [{ value: root, path: "" }];
  while (pending.length) {
    const { value, path } = pending.pop()!;
    options.push(path);
    if (value !== null && typeof value === "object") {
      for (const key of Object.keys(value).sort().reverse())
        pending.push({
          value: (value as Record<string, unknown>)[key],
          path: `${path}/${key.replaceAll("~", "~0").replaceAll("/", "~1")}`,
        });
    }
  }
  return options;
}

/** Compare JSON values structurally without coercing types or reordering arrays.
 * Inputs: two stored JSON values. Output: equality. Pure; object key order is not data.
 */
export function sameJson(left: unknown, right: unknown): boolean {
  const pending: Array<[unknown, unknown]> = [[left, right]];
  while (pending.length) {
    const [a, b] = pending.pop()!;
    if (a === b) continue;
    if (a === null || b === null || typeof a !== "object" || typeof b !== "object") return false;
    if (Array.isArray(a) !== Array.isArray(b)) return false;
    const keys = Object.keys(a);
    if (keys.length !== Object.keys(b).length) return false;
    for (const key of keys) {
      if (!Object.hasOwn(b, key)) return false;
      pending.push([(a as Record<string, unknown>)[key], (b as Record<string, unknown>)[key]]);
    }
  }
  return true;
}

/** Compare two explicitly selected stored fields; missing never counts as a match.
 * Inputs: raw/normalized values and their chosen paths. Output: literal comparison.
 * Pure; this result is not a normalization-correctness or original-byte attestation.
 */
export function compareFields(raw: unknown, rawPath: string, normalized: unknown, normalizedPath: string) {
  const left = pointerValue(raw, rawPath),
    right = pointerValue(normalized, normalizedPath);
  return {
    left,
    right,
    status: !left.exists || !right.exists ? "missing" : sameJson(left.value, right.value) ? "equal" : "different",
  } as const;
}
