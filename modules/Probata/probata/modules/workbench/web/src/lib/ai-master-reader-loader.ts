// Byline: Codex · GPT-6 · 2026-10-21.
import type { AiMasterPackage, MasterPin, MasterUnitPin } from "./ai-master-reader-model";

/** Browser-readable portion of U03 ReopenedMaster; bytes stay with the asset reader.
 * Inputs: manifest/records from an owned retained-object reader. Output: projection only.
 * Effects: none. This is not an HTTP API, storage schema or completeness certificate.
 */
export interface ReopenedMasterRecords {
  manifest: AiMasterPackage["manifest"];
  records: {
    units: AiMasterPackage["units"];
    inventory: AiMasterPackage["inventory"];
    coverage: AiMasterPackage["coverage"];
    relations?: Record<string, unknown>[];
    annotations?: Record<string, unknown>[];
  };
}

/** Load a specified generation; the owning host supplies authorized read-only transport.
 * Inputs: immutable master pin and cancellation signal. Output: U03 record projection.
 * Effects: host-owned reads. Never start extraction or invent a latest-generation fallback.
 */
export type LoadAiMaster = (pin: MasterPin, signal: AbortSignal) => Promise<AiMasterPackage | ReopenedMasterRecords>;

/** Verify identity and reader prerequisites before displaying loaded portable records.
 * Inputs: requested pin and U03 projection. Output: lossless records for the UI.
 * Effects: none. U03 owns closure/schema validation; this check prevents wrong-generation
 * display and malformed rendering, and is never a context admission or hashing gate.
 */
export function loadedMaster(pin: MasterPin, value: AiMasterPackage | ReopenedMasterRecords): AiMasterPackage {
  const manifest = value?.manifest;
  // U03 files.load_context is the normal no-gate read shape. Strict reopen is optional.
  const records = value && "records" in value ? value.records : (value as AiMasterPackage);
  const readIssues = value && "readIssues" in value ? value.readIssues : undefined;
  if (
    !pin.master_id ||
    !Number.isSafeInteger(pin.generation) ||
    pin.generation < 1 ||
    manifest?.master_id !== pin.master_id ||
    manifest?.generation !== pin.generation
  ) {
    throw new Error("The loaded master does not match the requested generation.");
  }
  if (
    manifest.schema_version !== "0.1.0" ||
    manifest.classification !== "ai_context" ||
    manifest.formal_evidence !== "not_admitted"
  ) {
    throw new Error("This reader requires a portable 0.1.0 AI context master.");
  }
  if (
    typeof manifest.title !== "string" ||
    !Array.isArray(manifest.sources) ||
    !Array.isArray(manifest.actors) ||
    !Array.isArray(manifest.assets) ||
    !Array.isArray(records?.units) ||
    !Array.isArray(records.inventory) ||
    !Array.isArray(records.coverage)
  ) {
    throw new Error("The master response is missing required retained records.");
  }
  const ids = new Set<string>();
  if (
    manifest.sources.some((source) => !source || typeof source.id !== "string") ||
    manifest.actors.some((actor) => !actor || !Array.isArray(actor.labels)) ||
    manifest.assets.some(
      (asset) =>
        !asset || !Array.isArray(asset.occurrences) || asset.occurrences.some((occurrence) => !occurrence?.source_ref)
    ) ||
    records.inventory.some((item) => !item?.source_ref) ||
    records.coverage.some(
      (item) =>
        !item || !Array.isArray(item.targets) || item.targets.some((target) => !target || typeof target.id !== "string")
    ) ||
    (records.relations !== undefined && !Array.isArray(records.relations)) ||
    (records.annotations !== undefined && !Array.isArray(records.annotations)) ||
    (readIssues !== undefined && (!Array.isArray(readIssues) || readIssues.some((issue) => typeof issue !== "string")))
  ) {
    throw new Error("The master response contains malformed source or coverage metadata.");
  }
  for (const unit of records.units) {
    if (
      !unit ||
      typeof unit.id !== "string" ||
      ids.has(unit.id) ||
      !Array.isArray(unit.content) ||
      !Array.isArray(unit.source_refs) ||
      unit.classification !== "ai_context" ||
      unit.content.some((block) => !block || typeof block.type !== "string") ||
      unit.source_refs.some((ref) => !ref || typeof ref.source_id !== "string" || typeof ref.locator !== "string")
    ) {
      throw new Error("The master response contains invalid or ambiguous retained units.");
    }
    ids.add(unit.id);
  }
  return { ...records, manifest, ...(readIssues ? { readIssues } : {}) };
}

/** Check an explicitly mapped native-unit location against the loaded generation.
 * Inputs: portable records and exact pin. Output: the retained unit or an error.
 * Effects: none. Use after an authoritative source mapper, never for indexed-range guessing.
 */
export function masterLocation(data: AiMasterPackage, target: MasterUnitPin) {
  if (data.manifest.master_id !== target.master_id || data.manifest.generation !== target.generation) {
    throw new Error("The source location belongs to a different master generation.");
  }
  const matches = data.units.filter((unit) => unit.id === target.unit_id);
  if (matches.length !== 1 || matches[0].branch_id !== target.branch_id) {
    throw new Error("The exact source turn and branch are unavailable in this generation.");
  }
  return matches[0];
}
