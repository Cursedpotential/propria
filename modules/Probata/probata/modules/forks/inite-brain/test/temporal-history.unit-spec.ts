import type { Surreal } from 'surrealdb';
import { reconstructTemporalRows, type TemporalEvent, type TemporalRow } from '../src/common/temporal-store';
import { searchTemporalWorld, readTemporalEntity } from '../src/search/temporal-search';
import { requestTemporalClocks, withTemporalRead } from '../src/common/temporal-context';
import { FactsService } from '../src/facts/facts.service';
import { DateTime } from 'surrealdb';

const date = (month: string) => `2026-${month}-01T00:00:00Z`;
const entity: TemporalRow = { id: 'knowledge_entity:a', type: 'person', canonicalName: 'Alpha', userId: null };
const original: TemporalRow = { id: 'knowledge_fact:a', entityId: entity.id, predicate: 'role', object: 'alpha original', confidence: 1, status: 'active', validFrom: date('01'), userId: null, source: { documentId: 'original-v1' } };
function event(snapshot: TemporalRow, sequence: number, month: string): TemporalEvent {
  return { recordId: snapshot.id, tableName: String(snapshot.id).split(':')[0]!, sequence, knownAt: date(month), snapshot };
}
const events = [event(entity, 0, '01'), event(original, 0, '01'),
  event({ ...original, status: 'superseded', validUntil: date('02') }, 1, '03'),
  event({ ...original }, 2, '04'),
  event({ ...original, status: 'retracted', validUntil: date('05'), retractedAt: date('05') }, 3, '05')];

function database(history = events, currentRows: TemporalRow[] = [entity, events[4]!.snapshot]) {
  const query = jest.fn(async (sql: string, bindings?: Record<string, unknown>) => {
    if (sql.includes('brain_temporal_meta:coverage')) return [[{ since: date('01') }]];
    if (sql.includes('FROM brain_temporal_version')) {
      const known = Date.parse(String(bindings?.known));
      const system = bindings?.system ? Date.parse(String(bindings.system)) : Infinity;
      // Stub engine VERSION independently of the application known-time predicate.
      return [history.filter(item => Date.parse(String(item.knownAt)) <= known && Date.parse(String(item.knownAt)) <= system)];
    }
    const table = sql.match(/FROM (\w+)/)?.[1];
    return [currentRows.filter(row => String(row.id).startsWith(`${table}:`))];
  });
  return { db: { query } as unknown as Surreal, query };
}

describe('complete temporal content reconstruction without DB/model calls', () => {
  it('retains the exact original, superseded, revived and retracted state as separate known instants', () => {
    expect(reconstructTemporalRows(events, new Date(date('02'))).get(String(original.id))).toEqual(original);
    expect(reconstructTemporalRows(events, new Date(date('03'))).get(String(original.id))?.validUntil).toBe(date('02'));
    expect(reconstructTemporalRows(events, new Date(date('04'))).get(String(original.id))?.validUntil).toBeUndefined();
    expect(reconstructTemporalRows(events, new Date(date('05'))).get(String(original.id))?.status).toBe('retracted');
    expect(original.validUntil).toBeUndefined();
  });

  it('preserves SDK nanosecond boundaries instead of rounding a supplied known instant down to Date milliseconds', () => {
    const exact = new DateTime('2026-02-01T00:00:00.123456789Z');
    const item = { ...event(original, 0, '02'), knownAt: exact };
    expect(reconstructTemporalRows([item], new DateTime('2026-02-01T00:00:00.123456788Z')).size).toBe(0);
    expect(reconstructTemporalRows([item], exact).get(String(original.id))).toEqual(original);
  });

  it('answers future validity from the actual earlier knowledge state even after later retraction', async () => {
    const { db } = database();
    const result = await searchTemporalWorld({ db, dto: { query: 'alpha', searchMode: 'lexical', knownAt: date('02'), asOf: date('12') }, callerScopes: [], pin: null });
    expect(result.results[0]?.facts[0]?.object).toBe('alpha original');
    expect(result.temporal.knownAt).toBe(new DateTime(date('02')).toISOString());
    expect(result.temporal.validAt).toBe(new DateTime(date('12')).toISOString());
  });

  it('does not reveal a late-arriving backdated correction before its known time', async () => {
    const correction = { ...original, id: 'knowledge_fact:b', object: 'alpha corrected', validFrom: date('01') };
    const { db } = database([...events, event(correction, 0, '03')], [entity, original, correction]);
    const before = await searchTemporalWorld({ db, dto: { query: 'alpha', knownAt: date('02'), asOf: date('02'), searchMode: 'lexical' }, callerScopes: [], pin: null });
    const after = await searchTemporalWorld({ db, dto: { query: 'alpha', knownAt: date('04'), asOf: date('02'), searchMode: 'lexical' }, callerScopes: [], pin: null });
    expect(before.results.flatMap(hit => hit.facts).some(fact => fact.object === 'alpha corrected')).toBe(false);
    expect(after.results.flatMap(hit => hit.facts).some(fact => fact.object === 'alpha corrected')).toBe(true);
  });

  it('uses VERSION only for immutable content history, keeping grants/current rows unversioned', async () => {
    const saved = process.env.BRAIN_VERSIONED_READS_SINCE;
    process.env.BRAIN_VERSIONED_READS_SINCE = date('01');
    try {
      const { db, query } = database();
      const result = await searchTemporalWorld({ db, dto: { query: 'alpha', searchMode: 'lexical', knownAt: date('05'), atInstant: date('02'), asOf: date('02') }, callerScopes: [], pin: null });
      expect(result.results[0]?.facts[0]?.status).toBe('active');
      expect(query.mock.calls.filter(call => call[0].includes('VERSION')).every(call => call[0].includes('FROM brain_temporal_version'))).toBe(true);
      expect(result.temporal.atInstant).toBe(new DateTime(date('02')).toISOString());
    } finally {
      if (saved === undefined) delete process.env.BRAIN_VERSIONED_READS_SINCE; else process.env.BRAIN_VERSIONED_READS_SINCE = saved;
    }
  });

  it('intersects current revocation and historical user scope instead of restoring old access', async () => {
    const { db } = database(events, [entity, { ...original, userId: 'another-user' }]);
    const result = await searchTemporalWorld({ db, dto: { query: 'alpha', knownAt: date('02'), userId: 'owner', searchMode: 'lexical' }, callerScopes: [], pin: null });
    expect(result.results).toEqual([]);
    const erased = database(events, [entity]);
    expect((await searchTemporalWorld({ db: erased.db, dto: { query: 'alpha', knownAt: date('02'), searchMode: 'lexical' }, callerScopes: [], pin: null })).results).toEqual([]);
  });

  it('reads entity facts from history and rejects dates before coverage', async () => {
    const { db } = database();
    const profile = await readTemporalEntity({ db, entityId: String(entity.id), clocks: { knownAt: date('02'), asOf: date('12') }, scopes: [] });
    expect(profile.facts?.[0]?.object).toBe('alpha original');
    await expect(readTemporalEntity({ db, entityId: String(entity.id), clocks: { knownAt: '2025-01-01T00:00:00Z' }, scopes: [] })).rejects.toThrow('precedes available application history');
  });

  it('isolates clocks across concurrent awaited native calls', async () => {
    const first = withTemporalRead({ knownAt: date('02') }, async () => { await Promise.resolve(); return requestTemporalClocks().knownAt; });
    const second = withTemporalRead({ knownAt: date('05') }, async () => { await Promise.resolve(); return requestTemporalClocks().knownAt; });
    expect(await Promise.all([first, second])).toEqual([date('02'), date('05')]);
    expect(requestTemporalClocks()).toEqual({});
  });

  it('does not mix future edges or passages into an earlier reconstructed content world', async () => {
    const peer = { id: 'knowledge_entity:b', canonicalName: 'Leak organization', type: 'organization', userId: null };
    const edge = { id: 'knowledge_edge:a', in: entity.id, out: peer.id, kind: 'works_at', userId: null };
    const passage = { id: 'episode_segment:a', text: 'leak raw source', userId: null, userIds: [] };
    const history = [...events, event(peer, 0, '03'), event(edge, 0, '03'), event(passage, 0, '03')];
    const { db } = database(history, [entity, original, peer, edge, passage]);
    const before = await searchTemporalWorld({ db, dto: { query: 'leak', knownAt: date('02'), searchMode: 'lexical' }, callerScopes: [], pin: null });
    const after = await searchTemporalWorld({ db, dto: { query: 'leak', knownAt: date('04'), searchMode: 'lexical' }, callerScopes: [], pin: null });
    expect(before.results).toEqual([]);
    expect(after.results.flatMap(hit => hit.facts).map(fact => fact.factId).sort()).toEqual(['episode_segment:a', 'knowledge_edge:a']);
  });

  it('resolves search citations and original grounding through native fact methods at the same clocks', async () => {
    const episode = { id: 'episode:source', text: 'alpha original quotation', occurredAt: date('01'), userId: null };
    const fact = { ...original, source: { vertical: 'propria', documentId: 'original-v1', episodeIds: [episode.id] } };
    const retracted = { ...fact, retractedAt: date('05'), status: 'retracted' };
    const { db } = database([event(entity, 0, '01'), event(episode, 0, '01'), event(fact, 0, '01'), event(retracted, 1, '05')], [entity, episode, retracted]);
    const service = Object.create(FactsService.prototype) as FactsService;
    Object.assign(service, { surreal: { withScopedCompany: async (_company: string, _scopes: unknown, run: (value: Surreal) => unknown) => run(db) } });
    const read = await withTemporalRead({ knownAt: date('02') }, () => service.getFact({ companyId: 'tenant', factId: 'a', scopes: [] }));
    expect(read.statement).toBe('alpha original');
    expect(read.retracted).toBe(false);
    const proof = await withTemporalRead({ knownAt: date('02') }, () => service.getProvenance({ companyId: 'tenant', factId: 'a', scopes: [] }));
    expect(proof.episodes[0]?.text).toBe('alpha original quotation');
    expect(proof.episodes[0]?.episodeId).toBe('episode:source');
  });
});
