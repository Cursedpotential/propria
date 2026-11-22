/**
 * Hold-for-review (Propria B3), collaborators stubbed:
 *  - with CANDIDATE_HOLD_FOR_REVIEW on, the commit step never writes the
 *    graph, never marks statuses and answers committed:false — so no
 *    caller marks the document committed (admin commit, external submit,
 *    the queue job, reindex, relearn, the records door all go through it);
 *  - with it off, the commit writes exactly as before;
 *  - the reviewed commit writes exactly the approved rows (plus the
 *    subject entity they need), rejects the rejected ones, records who
 *    decided, and a replayed decision id writes nothing;
 *  - the reviewer's candidate_review rows are written BEFORE the graph
 *    write, and a failure at the write, the status marks or the finish
 *    step leaves recorded-not-applied rows that a retry with the same
 *    decision id resumes (s3fix, Claude Code · Opus 5.5 · 2026-11-16);
 *  - holding re-applies a correction a reviewer made to the same target
 *    before a re-extraction;
 *  - the sweeper's TTL and the re-commit reconciler skip held rows;
 *  - the direct fact/mention/link writers are refused under the hold;
 *  - a document's objectMeta is stored and a record locator separates
 *    dedupe hashes.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 */
import { ConflictException, Logger } from '@nestjs/common';
import { CandidateCommitService, withoutSettled } from '../src/documents/candidate-commit.service';
import {
  CandidateReviewService,
  DECISION_INDEX,
  DecisionRecordedElsewhere,
} from '../src/documents/candidate-review.service';
import { CandidateStoreService, type CandidateRow } from '../src/documents/candidate-store.service';
import { CandidateSweeperService } from '../src/documents/candidate-sweeper.service';
import { DocumentIngestService } from '../src/documents/document-ingest.service';
import { DocumentStoreService } from '../src/documents/document-store.service';
import { IngestService } from '../src/ingest/ingest.service';
import { assertDirectWritesOpen, holdForReviewEnabled } from '../src/documents/review-hold';
import { candidateIdentity, entityIndexOf, matchKeyOf } from '../src/documents/review-corrections';
import { locateCandidate } from '../src/documents/candidate-span';
import type { SurrealService } from '../src/db/surreal.service';
import type { StoredDocument } from '../src/documents/document-store.service';
import type { IngestDocumentDto } from '../src/documents/dto/ingest-document.dto';

const saved = process.env.CANDIDATE_HOLD_FOR_REVIEW;
const hold = (on: boolean) => {
  if (on) process.env.CANDIDATE_HOLD_FOR_REVIEW = '1';
  else delete process.env.CANDIDATE_HOLD_FOR_REVIEW;
};
afterEach(() => {
  if (saved === undefined) delete process.env.CANDIDATE_HOLD_FOR_REVIEW;
  else process.env.CANDIDATE_HOLD_FOR_REVIEW = saved;
  jest.restoreAllMocks();
});
beforeEach(() => {
  jest.spyOn(Logger.prototype, 'log').mockImplementation(() => undefined);
  jest.spyOn(Logger.prototype, 'warn').mockImplementation(() => undefined);
});

const TEXT = 'Katrina Kinzel lives in Flint. Gary works at Acme.';
const DOC: StoredDocument = {
  id: 'source_document:d1',
  kind: 'chat',
  contentHash: 'h',
  charLen: TEXT.length,
  chunkCount: 1,
  hasContent: true,
  vertical: 'propria',
  occurredAt: new Date('2025-01-10T00:00:00Z'),
  status: 'indexed',
};

function cand(
  over: Partial<CandidateRow> & { id: string; kind: CandidateRow['kind'] },
): CandidateRow {
  return {
    runId: 'indexer_run:r1',
    chunkSeq: 0,
    confidence: 0.9,
    status: 'pending',
    payload: {},
    ...over,
  };
}
const E1 = cand({
  id: 'candidate:e1',
  kind: 'entity',
  payload: { entityIndex: 0, name: 'Katrina Kinzel', type: 'person' },
});
const F1 = cand({
  id: 'candidate:f1',
  kind: 'fact',
  payload: { entityIndex: 0, predicate: 'lives_in', object: 'Flint' },
});
const E2 = cand({
  id: 'candidate:e2',
  kind: 'entity',
  payload: { entityIndex: 1, name: 'Gary', type: 'person' },
});
const F2 = cand({
  id: 'candidate:f2',
  kind: 'fact',
  payload: { entityIndex: 1, predicate: 'works_at', object: 'Acme' },
});

/** A candidate_review row as the review fake stores it (s3fix). */
interface StoredReview {
  decisionId: string;
  candidateId: string;
  verdict: 'approved' | 'rejected' | 'corrected';
  decidedBy: Record<string, unknown>;
  applied: boolean;
}

type FailPoint = 'write' | 'mark' | 'finish';

/**
 * The commit service over in-memory candidates and an in-memory
 * candidate_review table. `fail` makes the named step throw that many
 * times (s3fix failure injection); `unapproved` counts graph writes of a
 * candidate that had no candidate_review row at that moment.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (s3fix: stateful, ordered).
 */
function commitFixture(
  initial: CandidateRow[],
  opts: {
    stored?: StoredReview[];
    fail?: Partial<Record<FailPoint, number>>;
    /** Another process records the same decision first (0177's unique index refuses this one). */
    raceLostTo?: { applied: boolean };
  } = {},
) {
  let rows = initial.map((r) => ({ ...r }));
  const stored: StoredReview[] = (opts.stored ?? []).map((s) => ({ ...s }));
  const fails = { ...opts.fail };
  const maybeFail = (point: FailPoint) => {
    if ((fails[point] ?? 0) > 0) {
      fails[point] = (fails[point] ?? 0) - 1;
      throw new Error(`injected ${point} failure`);
    }
  };
  const events: string[] = [];
  const marked: Array<Array<{ id: string; status: string; statusReason?: string }>> = [];
  const candidates = {
    loadPending: async () => rows.filter((r) => r.status === 'pending'),
    listByDoc: async () => rows,
    markStatuses: async (
      _c: string,
      u: Array<{ id: string; status: string; statusReason?: string }>,
    ) => {
      if (!u.length) return;
      maybeFail('mark');
      events.push('mark');
      marked.push(u);
      const next = new Map(u.map((x) => [x.id, x.status]));
      rows = rows.map((r) => (next.has(r.id) ? { ...r, status: next.get(r.id) ?? r.status } : r));
    },
    countNonTerminalRuns: async () => 0,
  };
  const writes: Array<{ entities: string[]; facts: string[] }> = [];
  const spans = new Map<string, Record<string, unknown> | undefined>();
  let unapproved = 0;
  const writer = {
    writeMerged: async (p: {
      merge: { entities: Array<{ key: string; name: string; candidateIds: string[] }> };
      factsToWrite: Array<{
        object: string;
        leaderId: string;
        mergedIds: string[];
        span?: Record<string, unknown>;
      }>;
    }) => {
      maybeFail('write');
      events.push('write');
      const ids = [
        ...p.merge.entities.flatMap((e) => e.candidateIds),
        ...p.factsToWrite.flatMap((f) => [f.leaderId, ...f.mergedIds]),
      ];
      // Only held rows are under review; an already-committed subject is not.
      const heldNow = new Set(
        rows.filter((r) => r.heldAt && r.status === 'pending').map((r) => r.id),
      );
      unapproved += ids.filter(
        (id) => heldNow.has(id) && !stored.some((s) => s.candidateId === id),
      ).length;
      writes.push({
        entities: p.merge.entities.map((e) => e.name),
        facts: p.factsToWrite.map((f) => f.object),
      });
      for (const f of p.factsToWrite) spans.set(f.leaderId, f.span);
      return {
        entityIds: new Map(p.merge.entities.map((e) => [e.key, `knowledge_entity:${e.name}`])),
        facts: p.factsToWrite.map((f) => ({
          fact: f,
          factId: `knowledge_fact:${f.object}`,
          outcome: 'INSERTED',
        })),
        relations: [],
      };
    },
  };
  const embed = { embedMany: async (t: string[]) => t.map(() => [0]) };
  const recorded: Array<{
    reviewer: Record<string, unknown>;
    records: Array<{ candidateId: string; verdict: StoredReview['verdict'] }>;
  }> = [];
  const finished: Array<{ decisionId: string; overlays: Array<{ candidateId: string }> }> = [];
  const holds: CandidateRow[][] = [];
  const review = {
    hold: async (_c: string, _d: StoredDocument, pending: CandidateRow[]) => {
      holds.push(pending);
      return pending.length;
    },
    priorDecision: async (_c: string, _d: string, decisionId: string) => {
      const mine = stored.filter((s) => s.decisionId === decisionId);
      if (mine.length === 0) return null;
      const counts: Record<string, number> = {};
      for (const s of mine) counts[s.verdict] = (counts[s.verdict] ?? 0) + 1;
      return { counts, applied: mine.every((s) => s.applied), rows: mine };
    },
    refreshHold: async () => rows.filter((r) => r.status === 'pending').length,
    text: async () => ({
      chunks: [{ seq: 0, text: TEXT, charStart: 0, charEnd: TEXT.length }],
      docText: TEXT,
    }),
    recordDecision: async (p: (typeof recorded)[number] & { decisionId: string }) => {
      if (p.records.length === 0) return;
      if (opts.raceLostTo) {
        // The other writer's rows are what the store now holds; ours never landed.
        for (const r of p.records) {
          stored.push({
            decisionId: p.decisionId,
            candidateId: r.candidateId,
            verdict: r.verdict,
            decidedBy: { keyRef: 'other-process' },
            applied: opts.raceLostTo.applied,
          });
        }
        events.push('record-refused');
        throw new DecisionRecordedElsewhere(p.decisionId);
      }
      events.push('record');
      recorded.push(p);
      for (const r of p.records) {
        stored.push({
          decisionId: p.decisionId,
          candidateId: r.candidateId,
          verdict: r.verdict,
          decidedBy: p.reviewer,
          applied: false,
        });
      }
    },
    finishDecision: async (p: (typeof finished)[number]) => {
      maybeFail('finish');
      events.push('finish');
      finished.push(p);
      for (const s of stored) if (s.decisionId === p.decisionId) s.applied = true;
    },
  };
  const svc = new CandidateCommitService(
    candidates as never,
    writer as never,
    embed as never,
    undefined,
    undefined,
    review as never,
  );
  return {
    svc,
    writes,
    marked,
    recorded,
    finished,
    holds,
    spans,
    events,
    stored,
    rowsNow: () => rows,
    unapproved: () => unapproved,
  };
}

describe('the hold switch', () => {
  it('is off unless set, and closes the direct writers when on', () => {
    hold(false);
    expect(holdForReviewEnabled()).toBe(false);
    expect(() => assertDirectWritesOpen('fact')).not.toThrow();
    hold(true);
    expect(holdForReviewEnabled()).toBe(true);
    expect(() => assertDirectWritesOpen('link')).toThrow(ConflictException);
  });
});

describe('commit under the hold', () => {
  it('holds instead of writing: no graph write, no status change, committed:false', async () => {
    hold(true);
    const f = commitFixture([E1, F1]);
    const res = await f.svc.commitDocument('co', DOC);
    expect(res.committed).toBe(false);
    expect(res.held).toBe(2);
    expect(res.counts.pending).toBe(2);
    expect(f.writes).toEqual([]);
    expect(f.marked).toEqual([]);
    expect(f.holds[0]?.map((r) => r.id)).toEqual([E1.id, F1.id]);
  });

  it('fails closed with no review service wired: still nothing written', async () => {
    hold(true);
    const writer = { writeMerged: jest.fn() };
    const candidates = { loadPending: async () => [E1, F1], markStatuses: jest.fn() };
    const svc = new CandidateCommitService(candidates as never, writer as never, {} as never);
    const res = await svc.commitDocument('co', DOC);
    expect(res).toMatchObject({ committed: false, held: 2 });
    expect(writer.writeMerged).not.toHaveBeenCalled();
    expect(candidates.markStatuses).not.toHaveBeenCalled();
  });

  it('commitIfRunsSettled (queue job, extraction batch, reindex, relearn) holds too', async () => {
    hold(true);
    const f = commitFixture([E1, F1]);
    const res = await f.svc.commitIfRunsSettled('co', DOC);
    expect(res).toMatchObject({ committed: false, deferred: false, held: 2 });
    expect(f.writes).toEqual([]);
  });

  it('with the switch off the commit writes as before and has no held field', async () => {
    hold(false);
    const f = commitFixture([E1, F1]);
    const res = await f.svc.commitDocument('co', DOC);
    expect(res.committed).toBe(true);
    expect('held' in res).toBe(false);
    expect(f.writes).toEqual([{ entities: ['Katrina Kinzel'], facts: ['Flint'] }]);
  });

  it('the admin commit route and external submissions do not mark a held document committed', async () => {
    hold(true);
    const f = commitFixture([E1, F1]);
    const statuses: string[] = [];
    const store = {
      getById: async () => DOC,
      setStatus: async (p: { status: string }) => {
        statuses.push(p.status);
      },
    };
    const ingest = new DocumentIngestService(store as never, {} as never, f.svc);
    expect(await ingest.commitPending('co', DOC.id)).toMatchObject({ committed: false, held: 2 });
    expect(await ingest.commitIfSettled('co', DOC.id)).toMatchObject({ committed: false, held: 2 });
    expect(statuses).toEqual([]);
    expect(f.writes).toEqual([]);
  });
});

describe('the reviewed commit', () => {
  const held = (r: CandidateRow): CandidateRow => ({
    ...r,
    heldAt: '2026-11-16T00:00:00Z',
    matchKey: `k-${r.id}`,
  });

  it('writes exactly the approved fact and its subject entity; rejects the rejected one; records the reviewer', async () => {
    const rows = [E1, F1, E2, F2].map(held);
    const f = commitFixture(rows);
    const res = await f.svc.commitReviewed('co', DOC, {
      decision: {
        decisionId: 'dec-1',
        approve: [F1.id],
        reject: [F2.id, E2.id],
        decidedBy: 'matt',
      },
      reviewer: { keyRef: 'abcd' },
    });
    expect(f.writes).toEqual([{ entities: ['Katrina Kinzel'], facts: ['Flint'] }]);
    expect(res).toMatchObject({
      committed: true,
      approved: 1,
      rejected: 2,
      replayed: false,
      decisionId: 'dec-1',
    });
    expect(res.autoIncluded).toEqual([E1.id]);
    const rejected = f.marked.flat().filter((u) => u.status === 'rejected');
    expect(rejected.map((u) => [u.id, u.statusReason])).toEqual([
      [E2.id, 'reviewer_rejected'],
      [F2.id, 'reviewer_rejected'],
    ]);
    const rec = f.recorded[0] as {
      reviewer: Record<string, unknown>;
      records: Array<{ candidateId: string; verdict: string; matchKey: string }>;
    };
    expect(rec.reviewer).toEqual({ keyRef: 'abcd', asserted: 'matt' });
    expect(rec.records.map((r) => [r.candidateId, r.verdict])).toEqual([
      [F1.id, 'approved'],
      [E1.id, 'approved'],
      [E2.id, 'rejected'],
      [F2.id, 'rejected'],
    ]);
    expect(rec.records[0]?.matchKey).toBe(`k-${F1.id}`);
  });

  it('applies a correction before writing and stores it for re-application', async () => {
    const rows = [E1, F1, E2, F2].map(held);
    const f = commitFixture(rows);
    await f.svc.commitReviewed('co', DOC, {
      decision: {
        decisionId: 'dec-2',
        approve: 'all',
        corrections: [{ candidateId: F2.id, set: { object: 'Flint' } }],
      },
      reviewer: { keyRef: 'abcd' },
    });
    expect(f.writes[0]?.facts.sort()).toEqual(['Flint', 'Flint']);
    const rec = f.recorded[0] as {
      records: Array<{ candidateId: string; corrections?: { set: Record<string, unknown> } }>;
    };
    expect(rec.records.find((r) => r.candidateId === F2.id)?.corrections?.set).toEqual({
      object: 'Flint',
    });
    // A field-only correction re-locates the span from the corrected words.
    const span = f.spans.get(F2.id) as { charStart: number; charEnd: number; exact: boolean };
    expect(span.exact).toBe(true);
    expect(TEXT.slice(span.charStart, span.charEnd)).toBe('Flint');
  });

  it('a candidate that is not held is refused 409, and nothing is written', async () => {
    const f = commitFixture([held(E1), F1]);
    await expect(
      f.svc.commitReviewed('co', DOC, {
        decision: { decisionId: 'd', approve: [F1.id] },
        reviewer: { keyRef: 'k' },
      }),
    ).rejects.toBeInstanceOf(ConflictException);
    expect(f.writes).toEqual([]);
  });

  it('a replayed decision id writes nothing again', async () => {
    const applied = (candidateId: string): StoredReview => ({
      decisionId: 'dec-1',
      candidateId,
      verdict: 'approved',
      decidedBy: { keyRef: 'k' },
      applied: true,
    });
    const f = commitFixture([E1, F1].map(held), {
      stored: [applied(E1.id), applied(F1.id)],
    });
    const res = await f.svc.commitReviewed('co', DOC, {
      decision: { decisionId: 'dec-1', approve: 'all' },
      reviewer: { keyRef: 'k' },
    });
    expect(res).toMatchObject({ replayed: true, approved: 2, committed: false });
    expect(f.writes).toEqual([]);
    expect(f.recorded).toEqual([]);
    expect(f.finished).toEqual([]);
  });
});

describe('the reviewed commit records the approver rows before the graph write (s3fix)', () => {
  const held = (r: CandidateRow): CandidateRow => ({
    ...r,
    heldAt: '2026-11-16T00:00:00Z',
    matchKey: `k-${r.id}`,
  });
  const decision = {
    decisionId: 'dec-9',
    approve: [F1.id],
    reject: [F2.id, E2.id],
    decidedBy: 'matt',
  };
  const call = (f: ReturnType<typeof commitFixture>) =>
    f.svc.commitReviewed('co', DOC, { decision, reviewer: { keyRef: 'abcd' } });

  it('orders record → write → marks → finish, and every written row had its approver row', async () => {
    const f = commitFixture([E1, F1, E2, F2].map(held));
    await call(f);
    expect(f.events).toEqual(['record', 'write', 'mark', 'mark', 'finish']);
    expect(f.unapproved()).toBe(0);
    expect(f.stored.every((s) => s.applied)).toBe(true);
    expect(f.finished[0]?.overlays.map((o) => o.candidateId).sort()).toEqual(
      [E1.id, E2.id, F1.id, F2.id].sort(),
    );
  });

  it.each<[FailPoint, string[]]>([
    // The graph write itself fails: nothing written, rows recorded, not applied.
    ['write', ['record']],
    // The graph write lands, the status marks fail: the write had its rows.
    ['mark', ['record', 'write']],
    // Everything lands but the finish step: statuses are final, not applied.
    ['finish', ['record', 'write', 'mark', 'mark']],
  ])(
    'a %s failure leaves approved-not-applied rows, and a retry with the same id converges',
    async (point, before) => {
      const f = commitFixture([E1, F1, E2, F2].map(held), { fail: { [point]: 1 } });
      await expect(call(f)).rejects.toThrow(`injected ${point} failure`);
      expect(f.events).toEqual(before);
      expect(f.unapproved()).toBe(0);
      expect(f.stored.length).toBe(4);
      expect(f.stored.some((s) => s.applied)).toBe(false);

      // Same decision id again: resumed, not replayed, no 409, no duplicate rows.
      const res = await call(f);
      expect(res.replayed).toBe(false);
      expect(f.unapproved()).toBe(0);
      expect(f.stored.length).toBe(4);
      expect(f.stored.every((s) => s.applied)).toBe(true);
      expect(f.recorded.length).toBe(1);
      const byId = new Map(f.rowsNow().map((r) => [r.id, r.status]));
      expect([...byId.entries()].sort()).toEqual(
        [
          [E1.id, 'committed'],
          [E2.id, 'rejected'],
          [F1.id, 'committed'],
          [F2.id, 'rejected'],
        ].sort(),
      );
      // The finish overlays cover every candidate of the decision.
      expect(
        f.finished
          .at(-1)
          ?.overlays.map((o) => o.candidateId)
          .sort(),
      ).toEqual([E1.id, E2.id, F1.id, F2.id].sort());

      // A third call is the replay.
      const again = await call(f);
      expect(again).toMatchObject({ replayed: true, approved: 2, rejected: 2 });
    },
  );

  // surrealfix (Claude Code · Opus 5.5 · 2026-11-16): 0177's unique index is
  // the authority across processes; the loser re-reads once and never runs
  // the graph write.
  it('losing the record race to an applied decision answers replayed and writes nothing', async () => {
    const f = commitFixture([E1, F1, E2, F2].map(held), { raceLostTo: { applied: true } });
    const res = await call(f);
    expect(res).toMatchObject({ replayed: true, decisionId: 'dec-9', committed: false });
    expect(f.events).toEqual(['record-refused']);
    expect(f.writes).toEqual([]);
    expect(f.finished).toEqual([]);
  });

  it('losing the record race to a decision still being applied is a retryable 409, nothing written', async () => {
    const f = commitFixture([E1, F1, E2, F2].map(held), { raceLostTo: { applied: false } });
    const err = await call(f).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ConflictException);
    expect((err as ConflictException).getResponse()).toMatchObject({
      code: 'decision_in_progress',
      retryable: true,
    });
    expect(f.events).toEqual(['record-refused']);
    expect(f.writes).toEqual([]);
    expect(f.marked).toEqual([]);
    expect(f.finished).toEqual([]);
  });

  it('withoutSettled drops only ids the earlier attempt recorded that are no longer held', () => {
    const prior = {
      counts: { approved: 1 },
      applied: false,
      rows: [{ candidateId: F1.id, verdict: 'approved' as const, decidedBy: {} }],
    };
    const out = withoutSettled(
      {
        decisionId: 'd',
        approve: [F1.id, F2.id],
        reject: [E2.id],
        corrections: [{ candidateId: F1.id, set: { object: 'x' } }],
      },
      prior,
      new Set([F2.id, E2.id]),
    );
    expect(out.approve).toEqual([F2.id]);
    expect(out.reject).toEqual([E2.id]);
    expect(out.corrections).toEqual([]);
    // Still held → kept, even though recorded.
    expect(
      withoutSettled({ decisionId: 'd', approve: [F1.id] }, prior, new Set([F1.id])).approve,
    ).toEqual([F1.id]);
    expect(withoutSettled({ decisionId: 'd', approve: 'all' }, prior, new Set()).approve).toBe(
      'all',
    );
  });
});

/** A SurrealService stub that records every query and answers by SQL text. */
function surrealStub(answer: (sql: string, vars: Record<string, unknown>) => unknown[]) {
  const issued: Array<{ sql: string; vars: Record<string, unknown> }> = [];
  const db = {
    query: async (sql: string, vars: Record<string, unknown> = {}) => {
      issued.push({ sql, vars });
      return answer(sql, vars);
    },
  };
  const surreal = {
    withCompany: async <T>(_c: string, fn: (d: typeof db) => Promise<T>) => fn(db),
  };
  return { surreal: surreal as unknown as SurrealService, issued };
}

describe('holding re-applies corrections after a re-extraction', () => {
  it('a new row for the same target gets the stored correction, a span and its key', async () => {
    // The re-extracted rows have new ids and a new run — the old ids are gone.
    const e = cand({
      id: 'candidate:new-e',
      runId: 'indexer_run:r2',
      kind: 'entity',
      payload: { entityIndex: 0, name: 'Gary', type: 'person' },
    });
    const f = cand({
      id: 'candidate:new-f',
      runId: 'indexer_run:r2',
      kind: 'fact',
      payload: { entityIndex: 0, predicate: 'works_at', object: 'Acme' },
    });
    const chunks = [{ seq: 0, text: TEXT, charStart: 0, charEnd: TEXT.length }];
    const span = locateCandidate({ docId: DOC.id, chunks, docText: TEXT, candidate: f });
    const key = matchKeyOf(DOC.id, candidateIdentity(f, entityIndexOf([e, f])), span);
    const { surreal, issued } = surrealStub((sql) => {
      if (sql.includes('FROM candidate_review')) {
        return [
          [
            {
              id: 'candidate_review:c1',
              matchKey: key,
              verdict: 'corrected',
              decisionId: 'dec-0',
              corrections: { set: { predicate: 'employed_by' } },
            },
          ],
        ];
      }
      if (sql.includes('count()')) return [[{ c: 2 }]];
      return [[]];
    });
    const store = { getChunks: async () => chunks };
    const svc = new CandidateReviewService(surreal, store as unknown as DocumentStoreService);
    expect(await svc.hold('co', DOC, [e, f])).toBe(2);
    const write = issued.find((q) => q.sql.includes('heldAt = time::now()'));
    const updates = write?.vars['updates'] as Array<{
      id: string;
      payload: Record<string, unknown>;
      review: Record<string, unknown> | null;
      key: string;
      span: { exact: boolean };
    }>;
    const fu = updates.find((u) => u.id === 'candidate:new-f');
    expect(fu?.payload).toMatchObject({ predicate: 'employed_by', object: 'Acme' });
    expect(fu?.review).toEqual({
      reappliedFrom: 'candidate_review:c1',
      priorVerdict: 'corrected',
      priorDecisionId: 'dec-0',
    });
    expect(fu?.key).toBe(key);
    expect(fu?.span.exact).toBe(true);
    const eu = updates.find((u) => u.id === 'candidate:new-e');
    expect(eu?.review).toBeNull();
    // The document is marked as waiting.
    expect(issued.some((q) => q.sql.includes('SET reviewHold = { heldAt'))).toBe(true);
  });

  it('rows already held are not restamped', async () => {
    const { surreal, issued } = surrealStub((sql) =>
      sql.includes('count()') ? [[{ c: 1 }]] : [[]],
    );
    const svc = new CandidateReviewService(surreal, { getChunks: async () => [] } as never);
    await svc.hold('co', DOC, [{ ...F1, heldAt: '2026-11-16T00:00:00Z' }]);
    expect(issued.some((q) => q.sql.includes('heldAt = time::now()'))).toBe(false);
  });
});

describe('recording a decision against the 0177 unique index (surrealfix)', () => {
  const records = [
    { candidateId: F1.id, kind: 'fact', matchKey: 'k-f1', verdict: 'approved' as const },
  ];
  const record = (svc: CandidateReviewService) =>
    svc.recordDecision({
      companyId: 'co',
      docId: DOC.id,
      decisionId: 'dec-race',
      reviewer: { keyRef: 'k' },
      records,
    });

  it('a unique violation on the decision index becomes DecisionRecordedElsewhere', async () => {
    const { surreal } = surrealStub(() => {
      throw new Error(
        `Database index \`${DECISION_INDEX}\` already contains [source_document:d1, 'dec-race', '${F1.id}']`,
      );
    });
    const svc = new CandidateReviewService(surreal, {} as never);
    await expect(record(svc)).rejects.toBeInstanceOf(DecisionRecordedElsewhere);
  });

  it('any other error is thrown as it is', async () => {
    const { surreal } = surrealStub(() => {
      throw new Error('Database index `candidate_review_match_idx` already contains x');
    });
    const svc = new CandidateReviewService(surreal, {} as never);
    const err = await record(svc).catch((e: unknown) => e);
    expect(err).not.toBeInstanceOf(DecisionRecordedElsewhere);
    expect(String((err as Error).message)).toContain('candidate_review_match_idx');
  });
});

describe('held rows never expire and are never re-enqueued', () => {
  it('the re-commit reconciler skips held candidates', async () => {
    const { surreal, issued } = surrealStub(() => [[]]);
    await new CandidateStoreService(surreal).findDocsNeedingCommit('co');
    expect(issued[0]?.sql).toMatch(/status = 'pending' AND heldAt = NONE/);
  });

  it('the pending TTL skips held candidates', async () => {
    const { surreal, issued } = surrealStub((sql) =>
      sql.includes('count()') ? [[{ c: 3 }]] : [[]],
    );
    const sweeper = new CandidateSweeperService(surreal, {} as never, {} as never);
    await sweeper.sweepTenant('co');
    const ttl = issued.filter((q) => q.sql.includes("'expired'") || q.sql.includes('heldAt'));
    expect(ttl.length).toBeGreaterThan(0);
    for (const q of issued.filter((x) => x.sql.includes("status = 'pending'"))) {
      expect(q.sql).toContain('heldAt = NONE');
    }
  });
});

describe('direct writers under the hold', () => {
  const fact = { ingestFact: jest.fn(async () => ({})) };
  const mention = { ingestMention: jest.fn(async () => ({})) };
  const link = { ingestLink: jest.fn(async () => ({})) };
  const viaDoc = { ingest: jest.fn(async () => ({})) };
  const savedVia = process.env.INGEST_MENTION_VIA_DOCUMENT;
  afterAll(() => {
    if (savedVia === undefined) delete process.env.INGEST_MENTION_VIA_DOCUMENT;
    else process.env.INGEST_MENTION_VIA_DOCUMENT = savedVia;
  });

  it('refuses fact, link and direct mention writes with 409 held_for_review', () => {
    hold(true);
    delete process.env.INGEST_MENTION_VIA_DOCUMENT;
    const svc = new IngestService(fact as never, mention as never, link as never, viaDoc as never);
    for (const call of [
      () => svc.ingestFact('co', {} as never),
      () => svc.ingestLink('co', {} as never),
      () => svc.ingestMention('co', {} as never),
    ]) {
      try {
        void call();
        throw new Error('not refused');
      } catch (e) {
        expect(e).toBeInstanceOf(ConflictException);
        expect((e as ConflictException).getResponse()).toMatchObject({ error: 'held_for_review' });
      }
    }
    expect(fact.ingestFact).not.toHaveBeenCalled();
    expect(link.ingestLink).not.toHaveBeenCalled();
    expect(mention.ingestMention).not.toHaveBeenCalled();
  });

  it('a mention routed through the document pipeline stays open (its candidates are held)', async () => {
    hold(true);
    process.env.INGEST_MENTION_VIA_DOCUMENT = '1';
    const svc = new IngestService(fact as never, mention as never, link as never, viaDoc as never);
    await svc.ingestMention('co', {} as never);
    expect(viaDoc.ingest).toHaveBeenCalled();
  });

  it('with the switch off the direct writers run', async () => {
    hold(false);
    const svc = new IngestService(fact as never, mention as never, link as never);
    await svc.ingestFact('co', {} as never);
    expect(fact.ingestFact).toHaveBeenCalled();
  });
});

describe('document objectMeta', () => {
  const dto = (objectMeta?: Record<string, unknown>): IngestDocumentDto =>
    ({
      kind: 'chat',
      text: TEXT,
      occurredAt: '2025-01-10T00:00:00Z',
      contextRef: { vertical: 'propria' },
      ...(objectMeta ? { objectMeta } : {}),
    }) as IngestDocumentDto;

  function storeFixture() {
    const created: Array<Record<string, unknown>> = [];
    const { surreal } = surrealStub((sql, vars) => {
      if (sql.includes('CREATE type::table($t)')) {
        const d = vars['d'] as Record<string, unknown>;
        created.push(d);
        return [[{ ...d, id: 'source_document:new' }]];
      }
      return [[]];
    });
    return { store: new DocumentStoreService(surreal), created };
  }

  it('stores objectMeta on the document and returns it', async () => {
    const { store, created } = storeFixture();
    const om = { container_id: 'ctr_1', package_id: 'pkg_1', source_party: 'second' };
    const res = await store.createOrGet('co', dto(om), {
      channel: 'ingest_sync',
      internal: undefined,
    });
    expect(created[0]?.['objectMeta']).toEqual(om);
    expect(res.doc.objectMeta).toEqual(om);
  });

  it('a record locator separates the dedupe hash; no objectMeta leaves the hash as before', async () => {
    const a = storeFixture();
    await a.store.createOrGet('co', dto(), { channel: 'ingest_sync', internal: undefined });
    await a.store.createOrGet('co', dto({ package_id: 'pkg_1' }), {
      channel: 'ingest_sync',
      internal: undefined,
    });
    await a.store.createOrGet('co', dto({ record_locator: 'pkg_1#1' }), {
      channel: 'ingest_sync',
      internal: undefined,
    });
    await a.store.createOrGet('co', dto({ record_locator: 'pkg_2#1' }), {
      channel: 'ingest_sync',
      internal: undefined,
    });
    const hashes = a.created.map((c) => c['contentHash']);
    expect(hashes[0]).toBe(hashes[1]);
    expect(new Set(hashes).size).toBe(3);
    expect('objectMeta' in (a.created[0] ?? {})).toBe(false);
  });

  it('an unknown objectMeta key is a 400 before anything is written', async () => {
    const { store, created } = storeFixture();
    await expect(
      store.createOrGet('co', dto({ containerId: 'x' }), {
        channel: 'ingest_sync',
        internal: undefined,
      }),
    ).rejects.toThrow(/not a known key/);
    expect(created).toEqual([]);
  });

  it('keeps the exact submitted character space for a pinned document without changing legacy trimming', async () => {
    const { store } = storeFixture();
    const text = ' \n📎 a source passage \n';
    const origin = { channel: 'ingest_sync', internal: undefined } as const;
    const exact = await store.createOrGet('co', {
      ...dto({ span_basis: 'submitted_text', record_locator: 'fixture:source-version-1#chunk-1' }), text,
    }, origin);
    expect(exact.chunks[0]).toMatchObject({ text, charStart: 0, charEnd: text.length });
    const normal = await store.createOrGet('co', { ...dto(), text }, origin);
    expect(normal.chunks[0]?.text).toBe(text.trim());
  });

  it('refuses exact-span storage when configured text policy would change coordinates', async () => {
    const { store, created } = storeFixture();
    const previous = process.env.INGEST_SANITIZE_UNICODE;
    process.env.INGEST_SANITIZE_UNICODE = '1';
    try {
      const input = dto({ span_basis: 'submitted_text', record_locator: 'fixture:source-version-1#chunk-1' });
      await expect(store.createOrGet('co', { ...input, text: 'one\u200btwo' }, {
        channel: 'ingest_sync', internal: undefined,
      })).rejects.toMatchObject({ response: { error: 'source_span_basis_changed' } });
      expect(created).toEqual([]);
    } finally {
      if (previous === undefined) delete process.env.INGEST_SANITIZE_UNICODE;
      else process.env.INGEST_SANITIZE_UNICODE = previous;
    }
  });
});
