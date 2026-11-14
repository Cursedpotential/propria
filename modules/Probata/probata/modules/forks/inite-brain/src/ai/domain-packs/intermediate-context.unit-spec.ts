import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import type { DomainPackManifest } from './manifest';
import { validatePack } from './validate';

describe('Propria intermediate context external pack', () => {
  it('conforms to the native manifest contract without a dedicated extraction run', () => {
    const pack = JSON.parse(
      readFileSync(resolve(process.cwd(), 'packs/intermediate-context.pack.json'), 'utf8'),
    ) as DomainPackManifest;
    expect(() => validatePack(pack)).not.toThrow();
    expect(pack.indexer?.mode).toBe('external');
    expect(pack.predicates.find((p) => p.localId === 'assertion')?.datatype).toBe('string');
    expect(pack.predicates.find((p) => p.localId === 'draft_revision')?.semantics).toBe('append_only');
  });
});
