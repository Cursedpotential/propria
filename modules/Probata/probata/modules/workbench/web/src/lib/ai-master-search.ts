import { masterUnitPin, type AiMasterPackage, type MasterSourceRef, type MasterUnitPin } from "@/lib/ai-master-reader-model";

/** Exact U03 portable-unit locator; absent branches remain null, never guessed. */
export interface AiMasterSource {
  contract: "portable-ai-source/v1";
  master_id: string;
  generation: number;
  unit_id: string;
  branch_id: string | null;
  block_index: number;
  coordinate_system: "unicode_codepoints" | "json_pointer";
  char_start: number | null;
  char_end: number | null;
  quote: string | null;
  source_refs: MasterSourceRef[];
  origin: "ai";
  promotion_policy: "forbidden";
}

export interface MasterSourceResult {
  pin: MasterUnitPin;
  unit: AiMasterPackage["units"][number];
  content_block: AiMasterPackage["units"][number]["content"][number];
  quote: string | null;
  source_refs: MasterSourceRef[];
}

function stable(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`;
  if (value !== null && typeof value === "object") return `{${Object.keys(value).sort().map(key => `${JSON.stringify(key)}:${stable((value as Record<string, unknown>)[key])}`).join(",")}}`;
  return JSON.stringify(value);
}

/** Resolve a generation/unit/branch/block from actual portable records for U04.
 * Inputs: loaded U03 manifest/units and exact source locator. Output: full retained
 * content plus U04's actual MasterUnitPin. Effects: none; no hash or extraction
 * status gate. Unicode offsets use codepoints, avoiding JavaScript UTF-16 drift.
 */
export function resolveMasterSource(loaded: Pick<AiMasterPackage, "manifest" | "units">, source: AiMasterSource): MasterSourceResult {
  if (source.contract !== "portable-ai-source/v1" || source.origin !== "ai" || source.promotion_policy !== "forbidden"
    || source.master_id !== loaded.manifest.master_id || source.generation !== loaded.manifest.generation) {
    throw new Error("The requested master generation is not loaded.");
  }
  const candidates = loaded.units.filter(unit => unit.id === source.unit_id);
  const unit = candidates[0];
  if (candidates.length !== 1 || (unit.branch_id ?? null) !== source.branch_id
    || stable(unit.source_refs) !== stable(source.source_refs)
    || !Number.isSafeInteger(source.block_index) || source.block_index < 0) {
    throw new Error("The exact retained unit, branch or source mapping differs.");
  }
  const block = unit.content[source.block_index];
  if (!block) throw new Error("The retained source block is unavailable.");
  if (source.coordinate_system === "unicode_codepoints" && block.type === "text" && typeof block.text === "string") {
    const text = Array.from(block.text);
    if (!Number.isSafeInteger(source.char_start) || !Number.isSafeInteger(source.char_end)
      || source.char_start! < 0 || source.char_end! <= source.char_start! || source.char_end! > text.length
      || text.slice(source.char_start!, source.char_end!).join("") !== source.quote) {
      throw new Error("The exact retained phrase differs.");
    }
  } else if (!(source.coordinate_system === "json_pointer" && block.type === "structured"
    && source.char_start === null && source.char_end === null && source.quote === null)) {
    throw new Error("The source coordinate mapping is unsupported.");
  }
  return { pin: masterUnitPin(loaded.manifest, unit), unit, content_block: block, quote: source.quote, source_refs: unit.source_refs };
}

/** Create the exact source-open callback without assuming a successful reader action.
 * Inputs: current loaded package getter and U04 host opener. Output: async callback
 * returning exact retained data after the host resolves. Effects: explicit reader
 * callback only. A generation changed after search rejects rather than opening new text.
 */
export function createMasterSourceOpener(load: () => Pick<AiMasterPackage, "manifest" | "units">,
  open: (result: MasterSourceResult) => Promise<void>) {
  return async (source: AiMasterSource): Promise<MasterSourceResult> => {
    const result = resolveMasterSource(load(), source);
    await open(result);
    return result;
  };
}
