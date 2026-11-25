import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { assembleSeed, validatePack } from '../src/ai/domain-packs/validate';
import { CORE_PREDICATES } from '../src/ai/predicate-registry-internals/core-seed';
import type { DomainPackManifest } from '../src/ai/domain-packs/manifest';

// Propria's AI-chat domain packs (2026-11-25): one dedicated pack per domain, chosen per chunk by
// the Brain's relevance router (src/indexers/routing.ts), every predicate mapped to one typed
// Analysis record (propria/pack-mapping.json). Claude Code · Opus 5.5 · 2026-11-25
const root = resolve(__dirname, '..');
const read = <T>(path: string): T => JSON.parse(readFileSync(resolve(root, path), 'utf8')) as T;

interface Entry {
  id: string;
  path: string;
  version: string;
}
const selection = read<{
  packs: Entry[];
  parked: Entry[];
  decommissioned: Entry[];
  automaticImport: boolean;
  automaticEvidencePromotion: boolean;
}>('propria/pack-selection.json');
const mapping = read<{
  predicates: Record<string, { record_type: string; table: string }>;
  droppedFromAiChat: Record<string, string>;
}>('propria/pack-mapping.json');
const load = (entries: Entry[]) => entries.map((e) => read<DomainPackManifest>(e.path));
const routed = load(selection.packs);
const parked = load(selection.parked);
const decommissioned = load(selection.decommissioned);
const LATER_PASS = [
  'ep_love_bombing',
  'ep_deceit',
  'ep_darvo_like',
  'ep_reality_destabilization',
  'ep_commitment_withdrawal_cycle',
  'ep_triangulation',
];

describe('Propria domain packs', () => {
  it('validates every pack and assembles with core without collisions', () => {
    [...selection.packs, ...selection.parked].forEach((entry, index) => {
      const pack = [...routed, ...parked][index]!;
      expect(pack.id).toBe(entry.id);
      expect(pack.version).toBe(entry.version);
      expect(() => validatePack(pack)).not.toThrow();
    });
    expect(() => assembleSeed(CORE_PREDICATES, [...routed, ...parked])).not.toThrow();
  });

  it('lets the router choose: content relevance only, never a vertical, alwaysRun or keyword', () => {
    for (const pack of routed) {
      expect(pack.indexer?.mode).toBe('dedicated');
      expect(pack.indexer?.relevance?.description?.length ?? 0).toBeGreaterThan(0);
      expect(pack.indexer?.relevance?.verticals).toBeUndefined();
      expect(pack.indexer?.relevance?.alwaysRun).toBeUndefined();
      expect(pack.indexer?.relevance?.keywords).toBeUndefined();
    }
    for (const pack of [...parked, ...decommissioned])
      expect(pack.indexer?.relevance).toBeUndefined();
  });

  it('maps every predicate to one typed record and nothing else', () => {
    const ids = [...routed, ...parked].flatMap((p) =>
      p.predicates.map((q) => `${p.id}__${q.localId}`),
    );
    expect(new Set(ids).size).toBe(ids.length);
    expect(Object.keys(mapping.predicates).sort()).toEqual([...ids].sort());
    for (const target of Object.values(mapping.predicates)) {
      expect(target.table).toMatch(/^(analysis\/main|reference\/case)\.[a-z_]+$/);
    }
  });

  it('keeps later-pass kinds and personality cues out of every pack', () => {
    for (const pack of [...routed, ...parked]) {
      for (const id of LATER_PASS)
        expect(pack.predicates.some((p) => p.localId === id)).toBe(false);
      expect(pack.memoryModel?.attentionHints).toBeUndefined();
      expect(pack.evalFixtures?.length ?? 0).toBeGreaterThan(0);
    }
    for (const id of LATER_PASS) expect(mapping.droppedFromAiChat[id]).toContain('later pass');
    expect(selection.automaticImport).toBe(false);
    expect(selection.automaticEvidencePromotion).toBe(false);
  });

  it('keeps a decommissioned pack valid, unrouted and fully deprecated', () => {
    selection.decommissioned.forEach((entry, index) => {
      const pack = decommissioned[index]!;
      expect(pack.id).toBe(entry.id);
      expect(pack.version).toBe(entry.version);
      expect(() => validatePack(pack)).not.toThrow();
      expect(pack.description).toMatch(/^DECOMMISSIONED /);
      expect(pack.predicates.every((p) => p.status === 'deprecated')).toBe(true);
    });
  });
});
