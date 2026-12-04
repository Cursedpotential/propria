// Byline: Codex · GPT-6 · 2026-10-21.
// Read-only projection of portable-master 0.1.0; this is not a persistence schema.
export type NativeFields = Record<string, unknown>;
export interface MasterSourceRef {
  source_id: string;
  locator: string;
  member_id?: string;
  [key: string]: unknown;
}
export interface MasterUnit extends NativeFields {
  id: string;
  kind: string;
  classification: string;
  order?: number;
  parent_id?: string;
  branch_id?: string;
  actor_id?: string;
  native_role?: string;
  tool_call_id?: string;
  content: Array<NativeFields & { type: string }>;
  source_refs: MasterSourceRef[];
}
export interface MasterAsset extends NativeFields {
  id: string;
  status: "stored" | "unresolved";
  media_type: string;
  unresolved_reason?: string;
  occurrences: Array<NativeFields & { source_ref: MasterSourceRef; role: string; original_name?: string }>;
}
export interface MasterSource extends NativeFields {
  id: string;
  availability: string;
  original_name?: string;
  platform: string;
  format: string;
}
export interface AiMasterManifest extends NativeFields {
  schema_version: "0.1.0";
  master_id: string;
  generation: number;
  title: string;
  classification: "ai_context";
  sources: MasterSource[];
  actors: Array<NativeFields & { id: string; kind: string; labels: string[] }>;
  assets: MasterAsset[];
}
export interface AiMasterPackage {
  manifest: AiMasterManifest;
  units: MasterUnit[];
  inventory: Array<
    NativeFields & { id: string; source_ref: MasterSourceRef; component_kind: string; expectation: string }
  >;
  coverage: Array<
    NativeFields & {
      inventory_id: string;
      disposition: string;
      explanation: string;
      targets: Array<{ type: string; id: string }>;
    }
  >;
  /** Loader-supplied omissions, including unread shards; never inferred from extraction state. */
  readIssues?: string[];
  /** Retained U03 record families, available in details without inventing review state. */
  relations?: NativeFields[];
  annotations?: NativeFields[];
}
export interface MasterPin {
  master_id: string;
  generation: number;
}
export interface MasterUnitPin extends MasterPin {
  unit_id: string;
  branch_id?: string;
}

/** List observed branch identities without inventing a default or merging repeated text.
 * Inputs: retained units. Output: distinct branch IDs in encounter order.
 * Side effects: none. Pick for the branch selector; an empty selection means all branches.
 */
export function masterBranches(units: readonly MasterUnit[]): string[] {
  return [...new Set(units.flatMap((unit) => (unit.branch_id ? [unit.branch_id] : [])))];
}

/** Select an observed branch and its explicit ancestors without including sibling continuations.
 * Inputs: retained units and optional branch ID. Output: ordered units and structural gaps.
 * Side effects: none. Pick for reading, never for consolidation or completeness certification.
 * Missing order retains file position and is reported rather than assigned a fabricated order.
 */
export function masterBranch(units: readonly MasterUnit[], branch: string): { units: MasterUnit[]; issues: string[] } {
  const byId = new Map<string, MasterUnit>();
  const issues: string[] = [];
  for (const unit of units) {
    if (byId.has(unit.id)) issues.push("Duplicate unit identity: " + unit.id);
    else byId.set(unit.id, unit);
  }
  const selected = new Set<string>();
  const roots = branch ? units.filter((unit) => unit.branch_id === branch) : units;
  for (const root of roots) {
    const visited = new Set<string>();
    let unit: MasterUnit | undefined = root;
    while (unit) {
      if (visited.has(unit.id)) {
        issues.push("Parent cycle at " + unit.id);
        break;
      }
      if (selected.has(unit.id)) break;
      visited.add(unit.id);
      selected.add(unit.id);
      if (!unit.parent_id) break;
      const parent = byId.get(unit.parent_id);
      if (!parent) issues.push("Parent not loaded: " + unit.parent_id);
      unit = parent;
    }
  }
  const visible = units.filter((unit) => selected.has(unit.id));
  const allOrdered = visible.every((unit) => Number.isSafeInteger(unit.order) && unit.order! >= 0);
  if (!allOrdered && visible.length) issues.push("Some ordering is unknown; retained file order is shown.");
  return {
    units: allOrdered ? [...visible].sort((a, b) => a.order! - b.order!) : visible,
    issues: [...new Set(issues)],
  };
}

/** Bind an exact retained unit to its master generation for reader-owned adapter slots.
 * Inputs: manifest identity and unit. Output: reference-only pin. Side effects: none.
 * Pick for source/search/review adapters; never substitute a normalized message identifier.
 */
export function masterUnitPin(manifest: AiMasterManifest, unit: MasterUnit): MasterUnitPin {
  return {
    master_id: manifest.master_id,
    generation: manifest.generation,
    unit_id: unit.id,
    ...(unit.branch_id ? { branch_id: unit.branch_id } : {}),
  };
}
