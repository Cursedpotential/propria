import { entityKnownAt, rejectUnsupportedSearchTime, rejectSystemSnapshot } from '../src/common/temporal-read';
import { activeFactWhere } from '../src/entities/entity-read.helpers';
import { EntitiesService } from '../src/entities/entities.service';
import { EntitiesController } from '../src/entities/entities.controller';
import { SearchService } from '../src/search/search.service';
import type { SurrealService } from '../src/db/surreal.service';
import type { EntityForgetService } from '../src/entities/entity-forget.service';
import type { AuthenticatedRequest } from '../src/auth/api-key.types';
import { registerReadTools } from '../src/mcp/read-tools';
import { z } from 'zod';

const knownAt = '2026-05-01T00:00:00Z';
const asOf = new Date('2026-01-01T00:00:00Z');

describe('Propria independent native entity clock reads (no network)', () => {
  it('keeps validity and known cutoffs independent and preserves supersede replay', () => {
    const known = entityKnownAt({ knownAtRaw: knownAt });
    const result = activeFactWhere(asOf, known);
    expect(result.params).toEqual({ evalAt: asOf, txAt: new Date(knownAt) });
    expect(result.clauses).toContain('recordedAt <= $txAt');
    expect(result.clauses).toContain('validFrom <= $evalAt');
    expect(result.clauses.join(' ')).toContain('supersededBy.recordedAt > $txAt');
    expect(result.clauses.join(' ')).toContain('priorValidUntil');
    expect(result.clauses).toContain('(retractedAt IS NONE OR retractedAt > $txAt)');
  });

  it('retains recordedAt compatibility, accepts equivalent aliases, and rejects conflicting instants', () => {
    expect(entityKnownAt({ recordedAtRaw: knownAt })).toEqual(new Date(knownAt));
    expect(entityKnownAt({ knownAtRaw: knownAt, recordedAtRaw: '2026-04-30T20:00:00-04:00' })).toEqual(new Date(knownAt));
    expect(() => entityKnownAt({ knownAtRaw: knownAt, recordedAtRaw: '2026-06-01' })).toThrow('same instant');
    expect(entityKnownAt({})).toBeNull();
  });

  it.each(['not-a-date', '', '2026-05-01', '2026-05-01T12:00:00', '2026-02-30T00:00:00Z'])(
    'does not invent a known clock for %j', (value) => {
      expect(() => entityKnownAt({ knownAtRaw: value })).toThrow('ISO 8601 instant');
    },
  );

  it('refuses actual system snapshots and incomplete historical search before invoking query work', async () => {
    expect(() => rejectSystemSnapshot(knownAt)).toThrow('verified SurrealKV');
    expect(() => rejectUnsupportedSearchTime({ knownAt })).not.toThrow();
    // A prototype instance proves rejection precedes access to DB, embedding and model dependencies.
    const search = Object.create(SearchService.prototype) as SearchService;
    const scoped = jest.fn().mockRejectedValue(new Error('snapshot path selected'));
    Object.assign(search, { surreal: { withScopedCompany: scoped } });
    await expect(search.search('tenant', { query: 'question', knownAt, searchMode: 'lexical' }, [])).rejects.toThrow('snapshot path selected');
    expect(scoped).toHaveBeenCalledTimes(1);
    await expect(search.search('tenant', { query: '', atInstant: knownAt }, [])).rejects.toThrow('verified SurrealKV');
  });

  it('validates native service clock requests before opening the database', async () => {
    const scoped = jest.fn();
    const service = new EntitiesService({ withScopedCompany: scoped } as unknown as SurrealService, {} as EntityForgetService);
    await expect(service.getProfile({ companyId: 'tenant', entityIdRaw: 'a', asOfRaw: undefined, knownAtRaw: 'bad', scopes: [] })).rejects.toThrow('knownAt');
    await expect(service.getTimeline({ companyId: 'tenant', entityIdRaw: 'a', sinceRaw: undefined, untilRaw: undefined, atInstantRaw: knownAt, scopes: [] })).rejects.toThrow('verified SurrealKV');
    expect(scoped).not.toHaveBeenCalled();
  });

  it('forwards the independent clocks from the REST entity route', async () => {
    const getProfile = jest.fn().mockResolvedValue({ facts: [] });
    const controller = new EntitiesController({ getProfile } as unknown as EntitiesService);
    const request = { brainAuth: { companyId: 'tenant', scopes: [] } } as unknown as AuthenticatedRequest;
    await controller.getProfile(request, 'a', asOf.toISOString(), undefined, knownAt);
    expect(getProfile).toHaveBeenCalledWith(expect.objectContaining({ asOfRaw: asOf.toISOString(), knownAtRaw: knownAt }));
  });

  it('forwards MCP entity knowledge time and rejects unsupported query clocks before dispatch', async () => {
    const registered = new Map<string, { schema: Record<string, z.ZodType>; handler: (args: Record<string, unknown>) => Promise<unknown> }>();
    const getProfile = jest.fn().mockResolvedValue({ facts: [] });
    const search = jest.fn().mockResolvedValue({ results: [] });
    const server = new Proxy({}, { get: (_target, key) => key === 'registerTool'
      ? (name: string, definition: { inputSchema: Record<string, z.ZodType> }, handler: (args: Record<string, unknown>) => Promise<unknown>) => registered.set(name, { schema: definition.inputSchema, handler })
      : () => undefined });
    registerReadTools({ server, companyId: 'tenant', scopes: [], deps: { entities: { getProfile }, search: { search }, embedderDescription: () => 'stub' } } as unknown as Parameters<typeof registerReadTools>[0]);
    const profile = registered.get('get_entity_profile')!;
    await profile.handler(z.object(profile.schema).parse({ entityId: 'a', asOf: asOf.toISOString(), knownAt }));
    expect(getProfile).toHaveBeenCalledWith(expect.objectContaining({ knownAtRaw: knownAt, asOfRaw: asOf.toISOString() }));
    const query = registered.get('search_knowledge')!;
    await query.handler(z.object(query.schema).parse({ query: 'question', knownAt }));
    expect(search).toHaveBeenCalledWith('tenant', expect.objectContaining({ knownAt }), []);
    await expect(profile.handler({ entityId: 'a', atInstant: knownAt })).rejects.toThrow('verified SurrealKV');
    expect(search).toHaveBeenCalledTimes(1);
  });
});
