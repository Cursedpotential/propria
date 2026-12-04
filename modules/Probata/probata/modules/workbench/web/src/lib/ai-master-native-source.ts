// Byline: Codex · GPT-6 · 2026-10-21.
// Browser adaptation of U03 native.source_value at 13b03627b; no producer or index changes.
import type { AiMasterPackage, MasterSourceRef } from "./ai-master-reader-model";

type Fields = Record<string, unknown>;
const object = (value: unknown): value is Fields =>
  value !== null && typeof value === "object" && !Array.isArray(value);
const same = (left: unknown, right: unknown): boolean => {
  if (left === right) return true;
  if (Array.isArray(left) && Array.isArray(right))
    return left.length === right.length && left.every((v, i) => same(v, right[i]));
  if (!object(left) || !object(right)) return false;
  return (
    Object.keys(left).length === Object.keys(right).length &&
    Object.keys(left).every((key) => Object.hasOwn(right, key) && same(left[key], right[key]))
  );
};
const invalid = (reason: string): never => {
  throw new Error("Retained source contribution unavailable: " + reason);
};

/** Resolve one exact v1/v2 source contribution without substituting the shared unit's primary value.
 * Inputs: loaded context records and exact source reference. Output: source-specific value,
 * mapping and representation; native IDs remain exactly as supplied, including null.
 * Effects: none; never reads an original or certifies source/cell completeness.
 * Pick for source inspection; U09's separate block/phrase resolver still owns indexed opening.
 */
export function resolveNativeContribution(data: Pick<AiMasterPackage, "manifest" | "units">, ref: MasterSourceRef) {
  const extensions = data.manifest.extensions;
  const mappings = object(extensions) ? extensions["propria.locators"] : undefined;
  if (!Array.isArray(mappings)) return invalid("native locator mappings were not supplied");
  const matches = mappings.filter(
    (row) => object(row) && row.source_version_id === ref.source_id && row.native_locator === ref.locator
  );
  if (matches.length !== 1 || !object(matches[0])) return invalid("exact source mapping is missing or ambiguous");
  const mapping = matches[0];
  const units = data.units.filter((unit) => unit.id === mapping.unit_id);
  if (units.length !== 1) return invalid("mapped unit is missing or ambiguous");
  const unit = units[0];
  if (
    mapping.master_id !== data.manifest.master_id ||
    mapping.generation !== data.manifest.generation ||
    mapping.branch_id !== (unit.branch_id ?? null) ||
    mapping.precision !== "native_component" ||
    !unit.source_refs.some((source) => same(source, ref))
  )
    return invalid("source, branch or generation does not match");
  const fields = unit.extensions;
  if (!object(fields)) return invalid("unit extensions are missing");
  if (mapping.contract === "ai-master-locator/v1" && mapping.native_value_pointer === "/extensions/propria.native") {
    if (!Object.hasOwn(fields, "propria.native")) return invalid("native value is missing");
    return {
      mapping,
      representation:
        typeof fields["propria.representation"] === "string" ? fields["propria.representation"] : "unspecified",
      value: structuredClone(fields["propria.native"]),
    };
  }
  if (
    mapping.contract !== "ai-master-locator/v2" ||
    mapping.native_value_pointer !== "/extensions/propria.contributions" ||
    mapping.native_resolver !== "source-native-value/v1"
  )
    return invalid("unsupported native resolver");
  const contributions = fields["propria.contributions"];
  if (!Array.isArray(contributions)) return invalid("source-specific contributions are missing");
  const selected = contributions.filter((row) => object(row) && same(row.source_ref, ref));
  if (selected.length !== 1 || !object(selected[0]))
    return invalid("source-specific contribution is missing or ambiguous");
  const contribution = selected[0];
  if (!Object.hasOwn(contribution, "template") || !Array.isArray(contribution.text_slots))
    return invalid("template or text slots are missing");
  let value: unknown = structuredClone(contribution.template);
  const paths: Array<Array<string | number>> = [];
  for (const slot of contribution.text_slots) {
    if (
      !object(slot) ||
      !Array.isArray(slot.path) ||
      !Array.isArray(slot.parts) ||
      slot.path.some((key) => typeof key !== "string" && !(Number.isSafeInteger(key) && key >= 0))
    )
      return invalid("malformed text slot");
    const path = slot.path as Array<string | number>;
    if (
      paths.some((previous) =>
        previous.slice(0, Math.min(previous.length, path.length)).every((key, i) => key === path[i])
      )
    )
      return invalid("overlapping replacement paths");
    paths.push(path);
    const pieces = slot.parts.map((part) => {
      if (!object(part)) return invalid("malformed text part");
      if (Object.hasOwn(part, "literal")) {
        if (typeof part.literal !== "string") return invalid("literal is not text");
        return part.literal;
      }
      const targets = data.units.filter((candidate) => candidate.id === part.unit_id);
      if (targets.length !== 1) return invalid("shared unit is missing or ambiguous");
      if (typeof part.content_index !== "number" || !Number.isSafeInteger(part.content_index) || part.content_index < 0)
        return invalid("invalid shared block index");
      const block = targets[0].content[part.content_index];
      if (!block || block.type !== "text" || typeof block.text !== "string")
        return invalid("shared text is unavailable");
      const points = Array.from(block.text);
      if (
        typeof part.start !== "number" ||
        typeof part.end !== "number" ||
        !Number.isSafeInteger(part.start) ||
        !Number.isSafeInteger(part.end) ||
        part.start < 0 ||
        part.end < part.start ||
        part.end > points.length
      )
        return invalid("invalid shared text range");
      return points.slice(part.start, part.end).join("");
    });
    const replacement = pieces.join("");
    if (!path.length) {
      value = replacement;
      continue;
    }
    let target: unknown = value;
    for (const key of path.slice(0, -1)) target = at(target, key);
    const key = path.at(-1)!;
    if (at(target, key) !== null) return invalid("replacement does not address a placeholder");
    // Define an own data property; source keys can never invoke a prototype setter.
    Object.defineProperty(target, key, { value: replacement, writable: true, enumerable: true, configurable: true });
  }
  return {
    mapping,
    representation: typeof contribution.representation === "string" ? contribution.representation : "unspecified",
    value,
  };
}

/** Traverse an existing JSON slot without prototype lookup or coercing object/array coordinates.
 * Inputs: JSON container and exact key. Output: own child or an explicit mapping error.
 * Effects: none. Pick only within source-native-value reconstruction.
 */
function at(value: unknown, key: string | number): unknown {
  if (Array.isArray(value)) {
    if (typeof key !== "number" || !Number.isSafeInteger(key) || key < 0 || key >= value.length)
      return invalid("array slot is unavailable");
    return value[key];
  }
  if (!object(value) || typeof key !== "string" || !Object.hasOwn(value, key))
    return invalid("object slot is unavailable");
  return value[key];
}
