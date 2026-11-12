// Propria: the personal-history entity types (migration 0174) survive every normalizer.
// Claude Code · Opus 5.5 · 2026-11-12
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { normalizeEntityType, parseEntities } from '../src/ai/extractor-internals/grounding';
import { bindStateHolder } from '../src/ai/extractor-internals/state-verb-harvest';
import { ENTITY_TYPE_VOCABULARY, toEntityType } from '../src/ai/extractor-internals/types';

const PERSONAL_HISTORY_TYPES = ['person', 'organization', 'event', 'document', 'account'] as const;

describe('entity type vocabulary (0174)', () => {
  it('keeps every vocabulary value, including the personal-history types', () => {
    for (const t of ENTITY_TYPE_VOCABULARY) {
      expect(toEntityType(t)).toBe(t);
      expect(normalizeEntityType(t)).toBe(t);
    }
    for (const t of PERSONAL_HISTORY_TYPES) expect(normalizeEntityType(t)).toBe(t);
  });

  it('maps anything outside the closed enum to other', () => {
    for (const t of ['Person', 'people', '', 42, null, undefined, {}]) {
      expect(normalizeEntityType(t)).toBe('other');
    }
  });

  it('parses an LLM entity typed person as a person, not other', () => {
    const entities = parseEntities({
      entities: [
        { name: 'Dana Whitfield', type: 'person' },
        { name: 'Lincoln Elementary', type: 'organization' },
        { name: 'custody exchange', type: 'event' },
      ],
    });
    expect(entities.map((e) => e.type)).toEqual(['person', 'organization', 'event']);
  });

  it('binds a person-typed holder for state verbs, like customer and staff', () => {
    const holder = bindStateHolder(
      [
        { name: 'library', type: 'location' },
        { name: 'Dana', type: 'person' },
      ],
      'Dana moved to Grand Rapids.',
      null,
    );
    expect(holder).toBe(1);
  });

  it('matches the closed enum migration 0174 asserts on knowledge_entity.type', () => {
    const migration = readFileSync(
      resolve(__dirname, '../src/db/migrations/0174_entity_types_personal_history.surql'),
      'utf8',
    );
    const list = /INSIDE \[([^\]]+)\]/.exec(migration)?.[1] ?? '';
    const asserted = list.split(',').map((s) => s.trim().replace(/'/g, ''));
    expect([...asserted].sort()).toEqual([...ENTITY_TYPE_VOCABULARY].sort());
  });
});
