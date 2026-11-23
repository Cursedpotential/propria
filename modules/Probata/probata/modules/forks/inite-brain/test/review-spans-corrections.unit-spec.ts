/**
 * Hold-for-review, the pure half (Propria B3): spans in UTF-16 and code
 * points, correction keys that survive a re-extraction, correction checks
 * against the stored text, the review plan, and the caller's objectMeta.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 */
import { BadRequestException, ConflictException } from '@nestjs/common';
import {
  codePointOffset,
  documentTextFromChunks,
  findQuote,
  locateCandidate,
} from '../src/documents/candidate-span';
import {
  applyCorrection,
  candidateIdentity,
  checkCorrection,
  entityIndexOf,
  matchKeyOf,
  planReview,
  type ReviewRow,
} from '../src/documents/review-corrections';
import { OBJECT_META_FILTER_KEYS, parseObjectMeta } from '../src/documents/document-object-meta';

const DOC = 'source_document:d1';

function row(over: Partial<ReviewRow> & { id: string; kind: string }): ReviewRow {
  return { runId: 'indexer_run:r1', chunkSeq: 0, status: 'pending', payload: {}, ...over };
}

describe('candidate spans', () => {
  it('gives UTF-16 and code-point offsets that differ after an emoji', () => {
    const text = 'Hi 😀 Katrina Kinzel called at noon.';
    const chunks = [{ seq: 0, text, charStart: 0, charEnd: text.length }];
    const span = locateCandidate({
      docId: DOC,
      chunks,
      docText: text,
      candidate: { kind: 'entity', chunkSeq: 0, payload: { name: 'Katrina Kinzel' } },
    });
    expect(span.exact).toBe(true);
    expect(span.matched).toBe('name');
    expect(text.slice(span.charStart, span.charEnd)).toBe('Katrina Kinzel');
    // The emoji is two UTF-16 units but one code point.
    expect(span.charStart).toBe(6);
    expect(span.cpStart).toBe(5);
    expect(span.cpEnd - span.cpStart).toBe('Katrina Kinzel'.length);
    expect(Array.from(text).slice(span.cpStart, span.cpEnd).join('')).toBe('Katrina Kinzel');
  });

  it('counts a combining mark as its own code point', () => {
    expect(codePointOffset('éx', 2)).toBe(2);
    expect(codePointOffset('😀😀', 4)).toBe(2);
  });

  it('rebuilds the stored text from overlapping chunks and finds a quote in a later chunk', () => {
    const full = 'aaaa bbbb cccc dddd eeee';
    const chunks = [
      { seq: 0, text: full.slice(0, 14), charStart: 0, charEnd: 14 },
      { seq: 1, text: full.slice(10), charStart: 10, charEnd: full.length },
    ];
    expect(documentTextFromChunks(chunks)).toBe(full);
    const span = locateCandidate({
      docId: DOC,
      chunks,
      docText: full,
      candidate: { kind: 'fact', chunkSeq: 1, payload: { object: 'dddd' } },
    });
    expect(span).toMatchObject({ chunkSeq: 1, charStart: 15, charEnd: 19, exact: true });
  });

  it('searches the whole document for an external candidate staged at chunk 0', () => {
    const full = 'first part. second part names Gary.';
    const chunks = [
      { seq: 0, text: full.slice(0, 12), charStart: 0, charEnd: 12 },
      { seq: 1, text: full.slice(12), charStart: 12, charEnd: full.length },
    ];
    const span = locateCandidate({
      docId: DOC,
      chunks,
      docText: full,
      candidate: { kind: 'entity', chunkSeq: 0, payload: { name: 'Gary' } },
    });
    expect(span).toMatchObject({ chunkSeq: 1, exact: true });
    expect(full.slice(span.charStart, span.charEnd)).toBe('Gary');
  });

  it('prefers the clause, matches across whitespace and case, and falls back to a chunk locator', () => {
    expect(findQuote('He  SAID\nthat', 'he said that')).toEqual([0, 13]);
    const text = 'Matt said the pickup was at six.';
    const chunks = [{ seq: 0, text, charStart: 0, charEnd: text.length }];
    const clause = locateCandidate({
      docId: DOC,
      chunks,
      docText: text,
      candidate: {
        kind: 'fact',
        chunkSeq: 0,
        payload: { clause: 'the pickup was at six', object: 'six' },
      },
    });
    expect(clause.matched).toBe('clause');
    const missing = locateCandidate({
      docId: DOC,
      chunks,
      docText: text,
      candidate: { kind: 'fact', chunkSeq: 0, payload: { object: 'inferred value' } },
    });
    expect(missing).toMatchObject({
      exact: false,
      chunkSeq: 0,
      charStart: 0,
      charEnd: text.length,
    });
  });
});

describe('correction keys survive a re-extraction', () => {
  it('two extractions of the same fact in the same place get the same key, whatever their ids', () => {
    const extract = (prefix: string) => {
      const e = row({
        id: `candidate:${prefix}e`,
        kind: 'entity',
        runId: `indexer_run:${prefix}`,
        payload: { entityIndex: 0, name: 'Katrina Kinzel', type: 'person' },
      });
      const f = row({
        id: `candidate:${prefix}f`,
        kind: 'fact',
        runId: `indexer_run:${prefix}`,
        payload: { entityIndex: 0, predicate: 'lives_in', object: 'Flint' },
      });
      const span = {
        docId: DOC,
        chunkSeq: 0,
        charStart: 20,
        charEnd: 25,
        cpStart: 20,
        cpEnd: 25,
        exact: true,
      };
      return matchKeyOf(DOC, candidateIdentity(f, entityIndexOf([e, f])), span);
    };
    expect(extract('a')).toBe(extract('b'));
  });

  it('a different place or a different value is a different key', () => {
    const e = row({ id: 'candidate:e', kind: 'entity', payload: { entityIndex: 0, name: 'Gary' } });
    const f = row({
      id: 'candidate:f',
      kind: 'fact',
      payload: { entityIndex: 0, predicate: 'p', object: 'x' },
    });
    const id = candidateIdentity(f, entityIndexOf([e, f]));
    const at = (s: number) => ({
      docId: DOC,
      chunkSeq: 0,
      charStart: s,
      charEnd: s + 1,
      cpStart: s,
      cpEnd: s + 1,
      exact: true,
    });
    expect(matchKeyOf(DOC, id, at(1))).not.toBe(matchKeyOf(DOC, id, at(2)));
    const g = row({
      id: 'candidate:g',
      kind: 'fact',
      payload: { entityIndex: 0, predicate: 'p', object: 'y' },
    });
    expect(candidateIdentity(g, entityIndexOf([e, g]))).not.toBe(id);
  });
});

describe('checkCorrection', () => {
  const text = 'Katrina Kinzel moved to Flint in March.';
  const fact = row({
    id: 'candidate:f',
    kind: 'fact',
    payload: { entityIndex: 0, predicate: 'lives_in', object: 'Detroit' },
  });

  it('accepts a value that appears in the source', () => {
    const c = checkCorrection({
      row: fact,
      input: { candidateId: fact.id, set: { object: 'Flint' } },
      docText: text,
      docId: DOC,
    });
    expect(applyCorrection(fact.payload, c)).toMatchObject({
      object: 'Flint',
      predicate: 'lives_in',
    });
  });

  it('refuses a typed-in value the source does not contain', () => {
    expect(() =>
      checkCorrection({
        row: fact,
        input: { candidateId: fact.id, set: { object: 'Lansing' } },
        docText: text,
        docId: DOC,
      }),
    ).toThrow(BadRequestException);
  });

  it('refuses a field the kind does not allow and a malformed date', () => {
    expect(() =>
      checkCorrection({
        row: fact,
        input: { candidateId: fact.id, set: { confidence: '1' } },
        docText: text,
        docId: DOC,
      }),
    ).toThrow(/not a correctable field/);
    expect(() =>
      checkCorrection({
        row: fact,
        input: { candidateId: fact.id, set: { eventTime: 'March' } },
        docText: text,
        docId: DOC,
      }),
    ).toThrow(/YYYY-MM-DD/);
  });

  it('a re-selected span sets the clause from the stored text and must contain the value', () => {
    const start = text.indexOf('moved');
    const c = checkCorrection({
      row: fact,
      input: {
        candidateId: fact.id,
        set: { object: 'Flint' },
        span: { charStart: start, charEnd: start + 'moved to Flint'.length },
      },
      docText: text,
      docId: DOC,
    });
    expect(c.set.clause).toBe('moved to Flint');
    expect(c.span).toMatchObject({ charStart: start, exact: true });
    expect(() =>
      checkCorrection({
        row: fact,
        input: {
          candidateId: fact.id,
          set: { object: 'Flint' },
          span: { charStart: 0, charEnd: 7 },
        },
        docText: text,
        docId: DOC,
      }),
    ).toThrow(/does not contain/);
    expect(() =>
      checkCorrection({
        row: fact,
        input: { candidateId: fact.id, span: { charStart: 5, charEnd: 999 } },
        docText: text,
        docId: DOC,
      }),
    ).toThrow(/UTF-16 offsets/);
  });

  it('refuses a name correction on a document with no stored text', () => {
    const e = row({ id: 'candidate:e', kind: 'entity', payload: { name: 'K' } });
    expect(() =>
      checkCorrection({
        row: e,
        input: { candidateId: e.id, set: { name: 'Katrina' } },
        docText: '',
        docId: DOC,
      }),
    ).toThrow(/no stored text/);
  });
});

describe('planReview', () => {
  const e = row({ id: 'candidate:e', kind: 'entity', payload: { entityIndex: 0, name: 'Gary' } });
  const f1 = row({
    id: 'candidate:f1',
    kind: 'fact',
    payload: { entityIndex: 0, predicate: 'p', object: 'a' },
  });
  const f2 = row({
    id: 'candidate:f2',
    kind: 'fact',
    payload: { entityIndex: 0, predicate: 'p', object: 'b' },
  });
  const H = '2026-11-16T00:00:00Z';
  const held = [e, f1, f2].map((r) => ({ ...r, heldAt: H }));
  const [he, hf1] = held as [ReviewRow, ReviewRow, ReviewRow];

  it('approve all approves every held row except the rejected ones', () => {
    const plan = planReview({
      decision: { decisionId: 'd', approve: 'all', reject: [f2.id] },
      held,
      all: held,
    });
    expect(plan.approved.map((r) => r.id)).toEqual([e.id, f1.id]);
    expect(plan.rejected.map((r) => r.id)).toEqual([f2.id]);
    expect(plan.autoIncluded).toEqual([]);
  });

  it('an approved fact pulls in its subject entity', () => {
    const plan = planReview({ decision: { decisionId: 'd', approve: [f1.id] }, held, all: held });
    expect(plan.approved.map((r) => r.id)).toEqual([f1.id]);
    expect(plan.autoIncluded.map((r) => r.id)).toEqual([e.id]);
  });

  it('refuses an approved fact whose entity the same decision rejects', () => {
    expect(() =>
      planReview({
        decision: { decisionId: 'd', approve: [f1.id], reject: [e.id] },
        held,
        all: held,
      }),
    ).toThrow(BadRequestException);
  });

  it('answers 409 for a candidate that is not held (stale or re-extracted)', () => {
    expect(() =>
      planReview({ decision: { decisionId: 'd', approve: ['candidate:gone'] }, held, all: held }),
    ).toThrow(ConflictException);
  });

  it('refuses an id that is both approved and rejected', () => {
    expect(() =>
      planReview({
        decision: { decisionId: 'd', approve: [f1.id], reject: [f1.id] },
        held,
        all: held,
      }),
    ).toThrow(/approved and rejected/);
  });

  it('a subject already committed comes along; one rejected earlier, not yet held, or gone is a 409', () => {
    const committed = { ...e, status: 'committed', heldAt: undefined };
    const plan = planReview({
      decision: { decisionId: 'd', approve: [hf1.id] },
      held: [hf1],
      all: [committed, hf1],
    });
    expect(plan.autoIncluded.map((r) => r.id)).toEqual([e.id]);
    for (const subject of [
      { ...e, status: 'rejected', heldAt: undefined },
      { ...e, status: 'pending', heldAt: undefined },
    ]) {
      expect(() =>
        planReview({
          decision: { decisionId: 'd', approve: [hf1.id] },
          held: [hf1],
          all: [subject, hf1],
        }),
      ).toThrow(ConflictException);
    }
    expect(() =>
      planReview({ decision: { decisionId: 'd', approve: [hf1.id] }, held: [hf1], all: [hf1] }),
    ).toThrow(/no longer exists/);
    expect(he.heldAt).toBe(H);
  });
});

describe('parseObjectMeta', () => {
  it('keeps the declared keys and the three clocks', () => {
    expect(
      parseObjectMeta({
        record_locator: 'ctr_b13d/pkg_b0ac/gen_8759#turn:12-18',
        container_id: 'ctr_b13dad3e16caf1f2af7e7d6d6632b8f1',
        package_id: 'pkg_b0acbecdf0d6dcf6ec5f3edd',
        source_party: 'first',
        occurred_at: '2025-01-10T08:12:00-05:00',
        discovered_at: { value: '2025-02-18', precision: 'day', tz_source: 'device_timezone' },
        recorded_at: 'unknown',
      }),
    ).toMatchObject({ source_party: 'first', recorded_at: 'unknown' });
    expect(parseObjectMeta(undefined)).toBeUndefined();
    expect(parseObjectMeta({})).toBeUndefined();
  });

  it('refuses an unknown key, a bad party and a bad clock — never drops them silently', () => {
    expect(() => parseObjectMeta({ containerId: 'x' })).toThrow(/not a known key/);
    expect(() => parseObjectMeta({ source_party: 'fourth' })).toThrow(/source_party/);
    expect(() => parseObjectMeta({ occurred_at: 'last spring' })).toThrow(/ISO 8601/);
    expect(() => parseObjectMeta({ discovered_at: { value: '2025-02-18', guess: true } })).toThrow(
      /unknown field/,
    );
    expect(() => parseObjectMeta({ package_id: 'x'.repeat(513) })).toThrow(/at most 512/);
  });

  it('retains and allows filtering on the exact source version and occurrence', () => {
    const pins = { occurrence_id: 'fixture-occurrence-1', version_id: 'fixture-version-2' };
    expect(parseObjectMeta(pins)).toEqual(pins);
    expect(OBJECT_META_FILTER_KEYS).toEqual(expect.arrayContaining(Object.keys(pins)));
    expect(() => parseObjectMeta({ version_id: 2 })).toThrow(/objectMeta\.version_id/);
    expect(() => parseObjectMeta({ occurrence_id: '' })).toThrow(/objectMeta\.occurrence_id/);
  });
});
