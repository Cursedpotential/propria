/**
 * The hold-for-review routes (Propria B3), collaborators stubbed:
 *  - GET /v1/documents/:id/held pages held candidates with spans, quotes
 *    the source only under brain:read_pii, and redacts a gated fact
 *    (object, clause and quote) for a caller without it;
 *  - GET /v1/review/held passes only the declared objectMeta filters;
 *  - POST /v1/documents/:id/review validates the body, names the calling
 *    credential by a key-hash reference (never the key), and marks the
 *    document committed only when something was written.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 */
import { BadRequestException } from '@nestjs/common';
import { ReviewController } from '../src/documents/review.controller';
import type { AuthenticatedRequest } from '../src/auth/api-key.types';
import type { StoredDocument } from '../src/documents/document-store.service';

const DOC = { id: 'source_document:d1', hasContent: true } as StoredDocument;
const req = (scopes: string[]): AuthenticatedRequest =>
  ({
    brainAuth: {
      companyId: 'co',
      scopes,
      keyHash: 'sha256:0123456789abcdef0123456789abcdef',
      actorId: 'agent-x',
    },
  }) as unknown as AuthenticatedRequest;

function fixture(commitResult: Record<string, unknown> = { committed: true }) {
  const statuses: string[] = [];
  const calls: Record<string, unknown[]> = {
    listHeld: [],
    listHeldDocuments: [],
    commitReviewed: [],
  };
  const store = {
    getById: async () => DOC,
    setStatus: async (p: { status: string }) => {
      statuses.push(p.status);
    },
  };
  const review = {
    listHeld: async (p: { withQuote: boolean }) => {
      calls.listHeld!.push(p);
      const row = (id: string, predicate: string) => ({
        id,
        runId: 'indexer_run:r',
        chunkSeq: 0,
        kind: 'fact',
        confidence: 0.9,
        status: 'pending',
        payload: { predicate, object: '1990-04-02', clause: 'born 1990-04-02' },
        span: { charStart: 5, charEnd: 15, exact: true },
        ...(p.withQuote ? { quote: 'born 1990-04-02' } : {}),
      });
      return {
        documentId: DOC.id,
        total: 2,
        start: 0,
        next: null,
        candidates: [row('candidate:a', 'dob'), row('candidate:b', 'note')],
      };
    },
    listHeldDocuments: async (p: unknown) => {
      calls.listHeldDocuments!.push(p);
      return { total: 0, start: 0, next: null, documents: [] };
    },
  };
  const commit = {
    commitReviewed: async (_c: string, _d: unknown, p: unknown) => {
      calls.commitReviewed!.push(p);
      return commitResult;
    },
  };
  const ctl = new ReviewController(store as never, commit as never, review as never);
  return { ctl, statuses, calls };
}

describe('GET /v1/documents/:id/held', () => {
  it('without brain:read_pii: no quote, and the gated fact is redacted', async () => {
    const { ctl, calls } = fixture();
    const res = await ctl.listHeld(req(['brain:read']), DOC.id);
    expect((calls.listHeld![0] as { withQuote: boolean }).withQuote).toBe(false);
    const dob = res.candidates.find((c) => c.id === 'candidate:a')!;
    expect(dob.payload).toMatchObject({
      object: '[redacted]',
      clause: '[redacted]',
      redacted: true,
    });
    expect('quote' in dob).toBe(false);
    expect(dob.span).toMatchObject({ charStart: 5, exact: true });
  });

  it('with brain:read_pii: the source words come back as the quote', async () => {
    const { ctl } = fixture();
    const res = await ctl.listHeld(req(['brain:read', 'brain:read_pii']), DOC.id);
    expect(res.candidates.map((c) => (c as { quote?: string }).quote)).toEqual([
      'born 1990-04-02',
      'born 1990-04-02',
    ]);
  });

  it('refuses a page outside the bounds', async () => {
    const { ctl } = fixture();
    await expect(ctl.listHeld(req(['brain:read']), DOC.id, '0', '500')).rejects.toBeInstanceOf(
      BadRequestException,
    );
  });
});

describe('GET /v1/review/held', () => {
  it('passes only the declared objectMeta filters', async () => {
    const { ctl, calls } = fixture();
    await ctl.listHeldDocuments(req(['brain:read']), {
      container_id: 'ctr_1',
      package_id: 'pkg_1',
      'objectMeta.x; DELETE candidate': 'boom',
      start: '0',
      limit: '10',
    });
    expect(calls.listHeldDocuments![0]).toEqual({
      companyId: 'co',
      filters: { container_id: 'ctr_1', package_id: 'pkg_1' },
      start: 0,
      limit: 10,
    });
  });
});

describe('POST /v1/documents/:id/review', () => {
  it('names the credential by a key-hash reference and marks the document committed', async () => {
    const { ctl, statuses, calls } = fixture({ committed: true });
    await ctl.commitReview(req(['brain:admin']), DOC.id, {
      decisionId: 'dec-1',
      approve: ['candidate:a'],
      decidedBy: 'matt',
    });
    const p = calls.commitReviewed![0] as {
      reviewer: Record<string, unknown>;
      decision: Record<string, unknown>;
    };
    expect(p.reviewer).toEqual({ keyRef: '0123456789abcdef', actorId: 'agent-x' });
    expect(p.decision).toMatchObject({
      decisionId: 'dec-1',
      approve: ['candidate:a'],
      decidedBy: 'matt',
    });
    expect(statuses).toEqual(['committed']);
  });

  it('does not mark the document when nothing was written', async () => {
    const { ctl, statuses } = fixture({ committed: false });
    await ctl.commitReview(req(['brain:admin']), DOC.id, {
      decisionId: 'd',
      reject: ['candidate:a'],
    });
    expect(statuses).toEqual([]);
  });

  it('refuses a body without a decision id, or one that decides nothing', async () => {
    const { ctl } = fixture();
    await expect(
      ctl.commitReview(req(['brain:admin']), DOC.id, { approve: 'all' }),
    ).rejects.toThrow(/decisionId/);
    await expect(
      ctl.commitReview(req(['brain:admin']), DOC.id, { decisionId: 'd' }),
    ).rejects.toThrow(/approve, reject or correct/);
    await expect(
      ctl.commitReview(req(['brain:admin']), DOC.id, { decisionId: 'd', approve: 'some' }),
    ).rejects.toThrow(/approve must be an array/);
  });
});

describe('Nest wiring', () => {
  it('resolves the review controller and injects the review service into the commit step', async () => {
    const { Test } = await import('@nestjs/testing');
    const { CandidateCommitService } = await import('../src/documents/candidate-commit.service');
    const { CandidateReviewService } = await import('../src/documents/candidate-review.service');
    const { CandidateStoreService } = await import('../src/documents/candidate-store.service');
    const { CommitWriterService } = await import('../src/documents/commit-writer.service');
    const { DocumentStoreService } = await import('../src/documents/document-store.service');
    const { FactEmbeddingService } = await import('../src/ingest/fact-embedding.service');
    const { SurrealService } = await import('../src/db/surreal.service');
    const { ApiKeyGuard } = await import('../src/auth/api-key.guard');
    const mod = await Test.createTestingModule({
      controllers: [ReviewController],
      providers: [
        CandidateCommitService,
        CandidateReviewService,
        { provide: CandidateStoreService, useValue: {} },
        { provide: CommitWriterService, useValue: {} },
        { provide: DocumentStoreService, useValue: {} },
        { provide: FactEmbeddingService, useValue: {} },
        { provide: SurrealService, useValue: {} },
      ],
    })
      // The guard's own wiring (credential resolver, policy gate) is not under test here.
      .overrideGuard(ApiKeyGuard)
      .useValue({ canActivate: () => true })
      .compile();
    expect(mod.get(ReviewController)).toBeInstanceOf(ReviewController);
    const commit = mod.get(CandidateCommitService);
    expect((commit as unknown as { review?: unknown }).review).toBeInstanceOf(
      CandidateReviewService,
    );
  });
});

describe('GET /v1/review/hold', () => {
  const saved = { hold: process.env.CANDIDATE_HOLD_FOR_REVIEW, ingest: process.env.DOCUMENT_INGEST_ENABLED };
  afterEach(() => {
    for (const [k, v] of [
      ['CANDIDATE_HOLD_FOR_REVIEW', saved.hold],
      ['DOCUMENT_INGEST_ENABLED', saved.ingest],
    ] as const) {
      if (v === undefined) delete process.env[k];
      else process.env[k] = v;
    }
  });

  it('reports the hold switch as it is at call time', () => {
    const { ctl } = fixture();
    delete process.env.DOCUMENT_INGEST_ENABLED;
    process.env.CANDIDATE_HOLD_FOR_REVIEW = '1';
    expect(ctl.holdStatus()).toEqual({ holdForReview: true });
    process.env.CANDIDATE_HOLD_FOR_REVIEW = '0';
    expect(ctl.holdStatus()).toEqual({ holdForReview: false });
  });

  it('answers 503 while document ingest is switched off', () => {
    const { ctl } = fixture();
    process.env.DOCUMENT_INGEST_ENABLED = '0';
    expect(() => ctl.holdStatus()).toThrow();
  });
});
