import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { assembleSeed, validatePack } from '../src/ai/domain-packs/validate';
import { CORE_PREDICATES } from '../src/ai/predicate-registry-internals/core-seed';
import type { DomainPackManifest } from '../src/ai/domain-packs/manifest';

const root = resolve(__dirname, '..');
const selection = JSON.parse(
  readFileSync(resolve(root, 'propria/pack-selection.json'), 'utf8'),
) as {
  packs: { id: string; path: string; version: string }[];
  automaticImport: boolean;
  automaticEvidencePromotion: boolean;
};
const mapping = JSON.parse(readFileSync(resolve(root, 'propria/pack-mapping.json'), 'utf8')) as {
  graphCatalog: { family: string; predicates: string[]; automaticExtraction: boolean }[];
  predicateMappings: {
    predicate: string;
    graphPredicate: string;
    family: string;
    requiresAssertionEnvelope: boolean;
  }[];
  upstreamOriginals: Record<string, { predicateIds: string[] }>;
  adapterContracts: Record<
    'humanNormalized' | 'nativeHuman' | 'aiChat' | 'sourceEnvelope',
    { fields?: Record<string, string>; requiredForProjection?: string[]; rules: string[] }
  >;
  // Pack-native predicates with no catalog edge (ai_chat v0.2.0, owner 2026-11-12 13:37), and
  // grouping views that are never assignable predicates. Claude Code · Opus 5.5 · 2026-11-12
  packNative: {
    predicates: { predicate: string; projection: string; requiresAssertionEnvelope: boolean }[];
    groupingViews: { id: string; assignable: boolean; members: string[] }[];
  };
};
const packs = selection.packs.map(
  (entry) => JSON.parse(readFileSync(resolve(root, entry.path), 'utf8')) as DomainPackManifest,
);

describe('Propria selected domain pack contract', () => {
  it('validates all seven manifests with donor validator and assembles with core without collisions', () => {
    expect(packs).toHaveLength(7);
    packs.forEach((pack, index) => {
      expect(pack.id).toBe(selection.packs[index]?.id);
      expect(pack.version).toBe(selection.packs[index]?.version);
      expect(() => validatePack(pack)).not.toThrow();
    });
    expect(() => assembleSeed(CORE_PREDICATES, packs)).not.toThrow();
    expect(() => assembleSeed(CORE_PREDICATES, [...packs, packs[0]!])).toThrow();
  });

  it('retains donor predicates, extraction fixtures, memory models and source declarations', () => {
    for (const entry of selection.packs.filter((item) => item.id !== 'ai_chat')) {
      const name = entry.path.split('/').pop()!.replace('.pack.json', '');
      const pack = packs.find((item) => item.id === entry.id)!;
      for (const localId of mapping.upstreamOriginals[name]!.predicateIds) {
        expect(pack.predicates.some((predicate) => predicate.localId === localId)).toBe(true);
      }
      expect(pack.evalFixtures?.length).toBeGreaterThan(0);
      if (name !== 'relationship') expect(pack.memoryModel).toBeDefined();
      expect(
        pack.sources?.some(
          (source) => source.id === 'propria_context' && source.kind === 'external',
        ),
      ).toBe(true);
    }
  });

  it('maps every added predicate to an exact existing family edge without treating catalog as deployed schema', () => {
    const predicates = new Set(
      packs.flatMap((pack) => pack.predicates.map((p) => `${pack.id}__${p.localId}`)),
    );
    expect(mapping.graphCatalog).toHaveLength(37);
    for (const edge of mapping.predicateMappings) {
      expect(predicates.has(edge.predicate)).toBe(true);
      expect(
        mapping.graphCatalog.find((family) => family.family === edge.family)?.predicates,
      ).toContain(edge.graphPredicate);
      expect(edge.predicate.endsWith(`__${edge.graphPredicate}`)).toBe(true);
      expect(edge.requiresAssertionEnvelope).toBe(true);
    }
    for (const pack of packs) {
      const name = selection.packs
        .find((item) => item.id === pack.id)!
        .path.split('/')
        .pop()!
        .replace('.pack.json', '');
      const donor = mapping.upstreamOriginals[name]?.predicateIds ?? [];
      for (const p of pack.predicates.filter((item) => !donor.includes(item.localId))) {
        const id = `${pack.id}__${p.localId}`;
        const mapped = mapping.predicateMappings.some((edge) => edge.predicate === id);
        const native = mapping.packNative.predicates.some((entry) => entry.predicate === id);
        // Exactly one of the two: a catalog edge, or a declared pack-native predicate.
        expect(mapped !== native).toBe(true);
      }
    }
    expect(mapping.graphCatalog.every((family) => family.automaticExtraction === false)).toBe(true);
  });

  it('declares pack-native predicates explicitly and keeps grouping views out of the vocabulary', () => {
    const predicates = new Set(
      packs.flatMap((pack) => pack.predicates.map((p) => `${pack.id}__${p.localId}`)),
    );
    const catalog = new Set(mapping.graphCatalog.flatMap((family) => family.predicates));
    for (const entry of mapping.packNative.predicates) {
      expect(predicates.has(entry.predicate)).toBe(true);
      expect(catalog.has(entry.predicate.split('__')[1] ?? '')).toBe(false);
      expect(entry.requiresAssertionEnvelope).toBe(true);
    }
    for (const view of mapping.packNative.groupingViews) {
      expect(view.assignable).toBe(false);
      expect(predicates.has(view.id)).toBe(false);
      for (const member of view.members) expect(predicates.has(member)).toBe(true);
    }
  });

  it('pins actual parser fields, role-separated context and mandatory source coordinates', () => {
    expect(mapping.adapterContracts.humanNormalized.fields).toMatchObject({
      sender: 'sender',
      recipients: 'recipients',
      message_corpus: 'message_corpus',
      attrs: 'attrs',
    });
    expect(mapping.adapterContracts.nativeHuman.fields).toMatchObject({
      provider_version_id: 'provider_version_id',
      source_version_ref: 'source_version_ref',
      ordinal: 'ordinal',
      native: 'native',
    });
    expect(mapping.adapterContracts.aiChat.fields).toMatchObject({
      role: 'role',
      message_index: 'message_index',
      message_indexes: 'message_indexes',
      attachments: 'attachments',
    });
    expect(mapping.adapterContracts.aiChat.fields).not.toHaveProperty('thinking');
    expect(mapping.adapterContracts.sourceEnvelope.requiredForProjection).toEqual(
      expect.arrayContaining([
        'source_ref',
        'source_version_ref',
        'locator_ref',
        'content_unit_ref',
        'review_state',
      ]),
    );
    expect(mapping.adapterContracts.aiChat.rules.join(' ')).toContain('permanently context');
    expect(selection.automaticImport).toBe(false);
    expect(selection.automaticEvidencePromotion).toBe(false);
  });
});
