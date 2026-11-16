import { ConflictException, Injectable, Optional } from '@nestjs/common';
import { KeyedMutex } from '../common/keyed-mutex';
import { FactEmbeddingService } from '../ingest/fact-embedding.service';
import { factIndexText } from '../ingest/fact-index-text';
import { MetricsService } from '../metrics/metrics.service';
import { traceArtifact, traceSpan } from '../common/debug-trace';
import { CandidateStoreService } from './candidate-store.service';
import {
  CommitWriterService,
  FactWriteOutcome,
  RelationWriteOutcome,
} from './commit-writer.service';
import type { StoredDocument } from './document-store.service';
import { mergeCandidates, MergedFact, MergeResult } from './candidate-merge';
import { SceneCandidateWriterService } from './scene-candidate-writer.service';
import { packMemoryProjectionsEnabled } from '../common/pack-projection-flags';
import type { CandidateKind } from '../indexers/candidate.types';
import type { CandidateRow } from './candidate-store.service';
import {
  CandidateReviewService,
  decidedByOf,
  DecisionRecordedElsewhere,
  type PriorDecision,
  type ReviewRecord,
  type Reviewer,
} from './candidate-review.service';
import { holdForReviewEnabled } from './review-hold';
import { locateCandidate } from './candidate-span';
import {
  applyCorrection,
  checkCorrection,
  planReview,
  type ReviewDecisionInput,
  type StoredCorrection,
} from './review-corrections';

export interface CommitResult {
  committed: boolean;
  entityIds: string[];
  factIds: string[];
  edgeIds: string[];
  counts: {
    pending: number;
    committed: number;
    merged: number;
    rejected: number;
  };
  /**
   * Candidates now waiting for review (hold-for-review, Propria B3).
   * Present only when the commit held instead of writing, so a commit
   * with the switch off returns exactly the pre-B3 shape.
   */
  held?: number;
}

/** What a reviewed commit did (Propria B3). */
export interface ReviewedCommitResult extends CommitResult {
  decisionId: string;
  /** true = this decision id was already applied; nothing was written again. */
  replayed: boolean;
  approved: number;
  rejected: number;
  corrected: number;
  /** Entity candidates committed because an approved fact or relation needs them. */
  autoIncluded: string[];
}

interface StatusUpdate {
  id: string;
  kind: CandidateKind;
  status: 'committed' | 'merged' | 'rejected';
  statusReason?: string | undefined;
  commitRef?: string | undefined;
}

/**
 * CommitMemory — the Brain step. Takes a document's PENDING candidates
 * (possibly from several indexers), merges duplicates across indexers and
 * chunks (candidate-merge, pure), batch-embeds, and drives the merged
 * facts through the EXISTING conflict engine (fn::resolve_fact via
 * CommitWriterService). "Already known? conflict? source trusted? worth
 * remembering?" are the resolver's decisions — this service does not
 * build a second decision engine; it prepares the resolver's input and
 * records what happened back onto the candidate rows.
 *
 * Serialized per (company, document): concurrent commits of one document
 * would double-resolve the same candidates.
 */
@Injectable()
export class CandidateCommitService {
  private readonly commitLock = new KeyedMutex();

  // CommitMemory is the Brain-step orchestrator (staging reads, embedding
  // batch, graph writes, status accounting, metrics) — the dreams-service
  // mold; a further split would only add pass-through classes.
  // eslint-disable-next-line max-params
  constructor(
    private readonly candidates: CandidateStoreService,
    private readonly writer: CommitWriterService,
    private readonly factEmbedding: FactEmbeddingService,
    // 0110 episodic-plane projection; @Optional so direct unit
    // constructions of the semantic path need no stub.
    @Optional() private readonly sceneWriter?: SceneCandidateWriterService,
    @Optional() private readonly metrics?: MetricsService,
    // Hold-for-review storage (Propria B3); @Optional and last so the
    // positional unit fixtures stay valid.
    @Optional() private readonly review?: CandidateReviewService,
  ) {}

  async commitDocument(companyId: string, doc: StoredDocument): Promise<CommitResult> {
    const lockKey = `commit\x00${companyId}\x00${doc.id}`;
    return this.commitLock.run(lockKey, () =>
      traceSpan('brain.commit', () => this.commitLocked(companyId, doc)),
    );
  }

  /**
   * Async-queue variant: commit ONLY when every indexer run for the
   * document is terminal. Each finishing index job enqueues one of these;
   * all but the last defer — the last commits everything at once so the
   * cross-indexer merge sees the full candidate set.
   */
  async commitIfRunsSettled(
    companyId: string,
    doc: StoredDocument,
  ): Promise<CommitResult & { deferred: boolean }> {
    const open = await this.candidates.countNonTerminalRuns(companyId, doc.id);
    if (open > 0) {
      this.metrics?.countCommitMemory('noop');
      return { ...emptyResult(), deferred: true };
    }
    const result = await this.commitDocument(companyId, doc);
    return { ...result, deferred: false };
  }

  private async commitLocked(companyId: string, doc: StoredDocument): Promise<CommitResult> {
    const pending = await this.candidates.loadPending(companyId, doc.id);
    if (pending.length === 0) {
      this.metrics?.countCommitMemory('noop');
      return emptyResult();
    }

    // Hold-for-review (Propria B3; Claude Code · Opus 5.5 · 2026-11-16).
    // Every caller of a commit funnels here — inline sync ingest, the
    // commit_document job, the extraction batch, external submissions,
    // the admin commit route, the sweeper's re-commit, reindex, relearn
    // and the records door — so this one early return keeps all of them
    // off the graph: candidates stay pending (stamped held), nothing is
    // written, and `committed: false` keeps every caller from marking the
    // document committed. Fail closed: with the switch on and no review
    // service wired, nothing is written either.
    if (holdForReviewEnabled()) {
      const held = this.review ? await this.review.hold(companyId, doc, pending) : pending.length;
      this.metrics?.countCommitMemory('noop');
      return {
        ...emptyResult(),
        counts: { pending: pending.length, committed: 0, merged: 0, rejected: 0 },
        held,
      };
    }

    const { written, updates } = await this.writeRows(companyId, doc, { rows: pending });

    // 0110 episodic-plane projection, AFTER the semantic path settled and
    // inside the same per-(company, doc) lock: pending scene/state_delta
    // candidates (the mergers above skip them by kind) become shadow
    // memory_episode rows. Flag-gated at the call site so the flag-off
    // commit is byte-identical; the writer marks its own candidate
    // statuses and swallows its own failures (a projection error must not
    // fail a semantic commit that already landed). CommitResult counts
    // stay semantic-plane-only either way — the wire contract is
    // unchanged.
    if (packMemoryProjectionsEnabled() && this.sceneWriter) {
      const projectionRows = pending.filter((c) => c.kind === 'scene' || c.kind === 'state_delta');
      if (projectionRows.length > 0) {
        await this.sceneWriter.projectDocument(companyId, doc, projectionRows);
      }
    }

    return {
      committed: true,
      entityIds: [...written.entityIds.values()],
      factIds: written.facts.flatMap((f) => (f.factId ? [f.factId] : [])),
      edgeIds: written.relations.flatMap((r) => (r.edgeId ? [r.edgeId] : [])),
      counts: {
        pending: pending.length,
        committed: updates.filter((u) => u.status === 'committed').length,
        merged: updates.filter((u) => u.status === 'merged').length,
        rejected: updates.filter((u) => u.status === 'rejected').length,
      },
    };
  }

  /**
   * Merge rows, write them through the conflict engine, and record each
   * row's outcome — the Brain step shared by the ordinary commit and the
   * reviewed commit.
   *
   * Inputs: tenant, document, the candidate rows to write, and optionally
   * the ids whose status may change (the reviewed commit passes the held
   * ids, so an already-decided entity row pulled in as a fact's subject is
   * resolved again but not re-marked). Output: what was written and the
   * status updates applied. Side effects: graph writes, candidate status
   * updates, metrics.
   */
  private async writeRows(
    companyId: string,
    doc: StoredDocument,
    p: { rows: CandidateRow[]; markable?: Set<string> },
  ): Promise<{
    written: Awaited<ReturnType<CommitWriterService['writeMerged']>>;
    updates: StatusUpdate[];
  }> {
    const { rows, markable } = p;
    const merge = mergeCandidates(rows);
    const minConfidence = envFloat('CANDIDATE_MIN_CONFIDENCE', 0);
    const factsToWrite = merge.facts.filter((f) => f.confidence >= minConfidence);
    const lowConfidence = merge.facts.filter((f) => f.confidence < minConfidence);
    traceArtifact('brain.commit.merge', {
      docId: doc.id,
      pending: rows.length,
      entities: merge.entities.length,
      facts: merge.facts.length,
      relations: merge.relations.length,
      rejected: merge.rejected.length,
      lowConfidence: lowConfidence.length,
    });

    const embeddings = await this.embedBatch(factsToWrite);
    const written = await this.writer.writeMerged({
      companyId,
      doc,
      merge,
      factsToWrite,
      embeddings,
    });

    const all = this.buildStatusUpdates({ merge, lowConfidence, written });
    const updates = markable ? all.filter((u) => markable.has(u.id)) : all;
    await this.candidates.markStatuses(companyId, updates);
    for (const u of updates) {
      this.metrics?.countCandidate(u.kind, u.status);
    }
    this.metrics?.countCommitMemory('ok');
    return { written, updates };
  }

  /**
   * The reviewed commit — the only way held candidates reach the graph
   * (Propria B3, change 3; Claude Code · Opus 5.5 · 2026-11-16).
   *
   * Inputs: tenant, document, the reviewer's decision (approve all or a
   * listed subset, reject, corrections, a decision id) and the reviewer
   * (calling credential plus the asserted decider). Output: what was
   * committed, approved, rejected and corrected, which subject entities
   * were pulled in, and how many candidates still wait.
   *
   * Side effects, under the same per-document lock as every commit, in
   * this order: corrections are checked against the stored text and
   * applied in memory; every reviewed candidate gets a candidate_review
   * row keyed by its matchKey (BEFORE any graph write, so no fact exists
   * without its approver row; the correction is re-applied after a reindex
   * or relearn); the approved rows (plus the entity rows they need) are
   * written through the conflict engine; rejected rows are marked
   * `rejected` (reviewer_rejected); then, in one transaction, the review
   * overlays, the payloads of rows corrected but neither approved nor
   * rejected (they stay held), and appliedAt on the decision's rows. A
   * decision id already applied is answered `replayed` and nothing is
   * written again; one recorded but not applied (a failure after the
   * approver rows) is resumed: what the earlier attempt settled is
   * skipped, the rest is written, and the decision is then finished.
   * s3fix ordering: Claude Code · Opus 5.5 · 2026-11-16.
   *
   * Throws 409 when a listed candidate is not held (stale), and 400 for a
   * bad correction or a contradictory decision.
   */
  async commitReviewed(
    companyId: string,
    doc: StoredDocument,
    p: { decision: ReviewDecisionInput; reviewer: Reviewer },
  ): Promise<ReviewedCommitResult> {
    const review = this.review;
    if (!review) throw new Error('reviewed commit needs CandidateReviewService');
    const lockKey = `commit\x00${companyId}\x00${doc.id}`;
    return this.commitLock.run(lockKey, () =>
      traceSpan('brain.commit.reviewed', () =>
        this.commitReviewedLocked(companyId, doc, { ...p, review }),
      ),
    );
  }

  private async commitReviewedLocked(
    companyId: string,
    doc: StoredDocument,
    p: { decision: ReviewDecisionInput; reviewer: Reviewer; review: CandidateReviewService },
  ): Promise<ReviewedCommitResult> {
    const { review } = p;
    const prior = await review.priorDecision(companyId, doc.id, p.decision.decisionId);
    if (prior?.applied) {
      const decisionId = p.decision.decisionId;
      return replayedResult(review, { companyId, docId: doc.id, decisionId, prior });
    }
    const all = await this.candidates.listByDoc(companyId, doc.id);
    const held = all.filter((r) => r.status === 'pending' && r.heldAt !== undefined);
    const heldIds = new Set(held.map((r) => r.id));
    // A decision recorded but not finished (s3fix): ids the earlier attempt
    // already settled are no longer held — drop them from the request, so
    // a retry with the same decision id resumes instead of answering 409.
    const decision = prior ? withoutSettled(p.decision, prior, heldIds) : p.decision;
    const plan = planReview({ decision, held, all });

    // Corrections: checked against the stored text, applied in memory.
    const corrections = new Map<string, StoredCorrection>();
    if ((decision.corrections ?? []).length > 0) {
      const { chunks, docText } = await review.text(companyId, doc);
      for (const input of decision.corrections ?? []) {
        const row = held.find((r) => r.id === input.candidateId);
        if (!row) continue; // planReview already refused unknown ids
        const c = checkCorrection({ row, input, docText, docId: doc.id });
        // A field-only correction re-locates the span from the corrected
        // words, so the committed fact (and a later re-apply) still cites
        // where they are.
        const span =
          c.span ??
          locateCandidate({
            docId: doc.id,
            chunks,
            docText,
            candidate: { ...row, payload: applyCorrection(row.payload, c) },
          });
        corrections.set(row.id, { ...c, span });
      }
    }
    const corrected = (r: CandidateRow): CandidateRow => {
      const c = corrections.get(r.id);
      return c
        ? {
            ...r,
            payload: applyCorrection(r.payload, c),
            span: c.span as unknown as Record<string, unknown>,
          }
        : r;
    };

    const recordOf = (r: CandidateRow, verdict: ReviewRecord['verdict'], note?: string) => ({
      candidateId: r.id,
      kind: r.kind,
      matchKey: r.matchKey ?? '',
      verdict,
      corrections: corrections.get(r.id),
      ...(note ? { note } : {}),
    });
    const decidedIds = new Set([...plan.approved, ...plan.rejected].map((r) => r.id));
    const correctedOnly = held.filter((r) => corrections.has(r.id) && !decidedIds.has(r.id));
    const autoHeld = plan.autoIncluded.filter((r) => heldIds.has(r.id));
    const records: ReviewRecord[] = [
      ...plan.approved.map((r) => recordOf(r, 'approved', decision.note)),
      ...autoHeld.map((r) => recordOf(r, 'approved', 'subject of an approved candidate')),
      ...plan.rejected.map((r) => recordOf(r, 'rejected', decision.note)),
      ...correctedOnly.map((r) => recordOf(r, 'corrected', decision.note)),
    ];
    const reviewer = { ...p.reviewer, asserted: decision.decidedBy };
    // The approver rows go in FIRST (s3fix, 2026-11-16): the graph write
    // below can then never leave a fact without the reviewer's row behind
    // it. One transaction around both is not possible — writeMerged runs
    // the entity-resolution ladder (LLM judge calls), per-fact
    // fn::resolve_fact calls with per-fact error isolation, and turn
    // capture as many separate queries. On resume, rows the earlier
    // attempt recorded are not written twice.
    const recordedIds = new Set(prior?.rows.map((r) => r.candidateId) ?? []);
    try {
      await review.recordDecision({
        companyId,
        docId: doc.id,
        decisionId: decision.decisionId,
        reviewer,
        records: records.filter((r) => !recordedIds.has(r.candidateId)),
      });
    } catch (e) {
      if (!(e instanceof DecisionRecordedElsewhere)) throw e;
      const decisionId = decision.decisionId;
      return lostRecordRace(review, { companyId, docId: doc.id, decisionId });
    }

    const approvedRows = plan.approved.map(corrected);
    const toWrite = [...approvedRows, ...plan.autoIncluded.map(corrected)];
    const result =
      toWrite.length > 0
        ? await this.writeRows(companyId, doc, { rows: toWrite, markable: heldIds })
        : {
            written: { entityIds: new Map<string, string>(), facts: [], relations: [] },
            updates: [],
          };
    if (packMemoryProjectionsEnabled() && this.sceneWriter) {
      const projectionRows = approvedRows.filter(
        (c) => c.kind === 'scene' || c.kind === 'state_delta',
      );
      if (projectionRows.length > 0) {
        await this.sceneWriter.projectDocument(companyId, doc, projectionRows);
      }
    }
    const rejectUpdates = plan.rejected.map((r): StatusUpdate => ({
      id: r.id,
      kind: r.kind,
      status: 'rejected',
      statusReason: 'reviewer_rejected',
    }));
    await this.candidates.markStatuses(companyId, rejectUpdates);

    // Finish: overlays (the earlier attempt's rows too, on a resume), held
    // payloads and the applied stamp, in one transaction. Only after this
    // does a repeat of the decision id answer `replayed`.
    await review.finishDecision({
      companyId,
      docId: doc.id,
      decisionId: decision.decisionId,
      overlays: overlaysOf(prior, records, decidedByOf(reviewer)),
      stillHeld: correctedOnly.map((r) => {
        const c = corrections.get(r.id);
        return {
          id: r.id,
          payload: c ? applyCorrection(r.payload, c) : r.payload,
          ...(c?.span ? { span: c.span } : {}),
        };
      }),
    });
    const remaining = await review.refreshHold(companyId, doc.id);
    const { written, updates } = result;
    const allUpdates = [...updates, ...rejectUpdates];
    return {
      committed: toWrite.length > 0,
      entityIds: [...written.entityIds.values()],
      factIds: written.facts.flatMap((f) => (f.factId ? [f.factId] : [])),
      edgeIds: written.relations.flatMap((r) => (r.edgeId ? [r.edgeId] : [])),
      counts: {
        pending: held.length,
        committed: allUpdates.filter((u) => u.status === 'committed').length,
        merged: allUpdates.filter((u) => u.status === 'merged').length,
        rejected: allUpdates.filter((u) => u.status === 'rejected').length,
      },
      held: remaining,
      decisionId: decision.decisionId,
      replayed: false,
      approved: plan.approved.length,
      rejected: plan.rejected.length,
      corrected: corrections.size,
      autoIncluded: plan.autoIncluded.map((r) => r.id),
    };
  }

  private async embedBatch(facts: MergedFact[]): Promise<number[][]> {
    if (!facts.length) return [];
    try {
      // Shared index-text builder: same basis as the mention / direct paths
      // (INGEST_PREDICATE_INDEX_TEXT appends humanized predicate words; off
      // → bare `predicate: object`, byte-identical).
      return await this.factEmbedding.embedMany(
        facts.map((f) => factIndexText(f.predicate, f.object)),
      );
    } catch {
      // Same trade as the mention path: pay per-fact embed round-trips in
      // the resolver rather than fail the whole commit on an embedder
      // hiccup.
      return [];
    }
  }

  private buildStatusUpdates(p: {
    merge: MergeResult;
    lowConfidence: MergedFact[];
    written: Awaited<ReturnType<CommitWriterService['writeMerged']>>;
  }): StatusUpdate[] {
    return [
      ...p.merge.rejected.map((r): StatusUpdate => ({
        id: r.candidateId,
        kind: r.kind,
        status: 'rejected',
        statusReason: r.reason,
      })),
      ...p.lowConfidence.flatMap((f) =>
        f.contributors.map((c): StatusUpdate => ({
          id: c.candidateId,
          kind: 'fact',
          status: 'rejected',
          statusReason: 'low_confidence',
        })),
      ),
      ...entityUpdates(p.merge, p.written.entityIds),
      ...p.written.facts.flatMap(factUpdates),
      ...p.written.relations.flatMap(relationUpdates),
    ];
  }
}

function entityUpdates(merge: MergeResult, entityIds: Map<string, string>): StatusUpdate[] {
  return merge.entities.flatMap((me) => {
    const entityId = entityIds.get(me.key);
    const [leader, ...rest] = me.candidateIds;
    if (leader === undefined) return []; // no candidate ids → nothing to update
    const leaderUpdate: StatusUpdate = {
      id: leader,
      kind: 'entity',
      status: entityId ? 'committed' : 'rejected',
      statusReason: entityId ? undefined : 'entity_resolve_failed',
      commitRef: entityId,
    };
    const dupUpdates = rest.map((dup): StatusUpdate => ({
      id: dup,
      kind: 'entity',
      status: 'merged',
      statusReason: `merged_into:${leader}`,
      commitRef: entityId,
    }));
    return [leaderUpdate, ...dupUpdates];
  });
}

function factUpdates(fo: FactWriteOutcome): StatusUpdate[] {
  const ok = fo.factId !== null && fo.outcome !== 'REJECTED';
  const leaderUpdate: StatusUpdate = {
    id: fo.fact.leaderId,
    kind: 'fact',
    status: ok ? 'committed' : 'rejected',
    statusReason: ok ? (fo.outcome ?? undefined) : 'resolver_rejected',
    commitRef: fo.factId ?? undefined,
  };
  const dupUpdates = fo.fact.mergedIds.map((dup): StatusUpdate => ({
    id: dup,
    kind: 'fact',
    status: ok ? 'merged' : 'rejected',
    statusReason: ok ? `merged_into:${fo.fact.leaderId}` : 'resolver_rejected',
    commitRef: fo.factId ?? undefined,
  }));
  return [leaderUpdate, ...dupUpdates];
}

function relationUpdates(ro: RelationWriteOutcome): StatusUpdate[] {
  const ok = ro.edgeId !== null;
  const leaderUpdate: StatusUpdate = {
    id: ro.relation.leaderId,
    kind: 'relation',
    status: ok ? 'committed' : 'rejected',
    statusReason: ok ? undefined : 'edge_write_failed',
    commitRef: ro.edgeId ?? undefined,
  };
  const dupUpdates = ro.relation.mergedIds.map((dup): StatusUpdate => ({
    id: dup,
    kind: 'relation',
    status: ok ? 'merged' : 'rejected',
    statusReason: ok ? `merged_into:${ro.relation.leaderId}` : 'edge_write_failed',
    commitRef: ro.edgeId ?? undefined,
  }));
  return [leaderUpdate, ...dupUpdates];
}

/**
 * The request of a decision id that was recorded but not finished, minus
 * the candidates the earlier attempt already settled.
 *
 * Inputs: the decision as sent, what the earlier attempt recorded, and the
 * ids still held. Output: the same decision with every listed id that the
 * earlier attempt recorded and that is no longer held removed from
 * approve, reject and corrections, so the retry resumes instead of
 * answering 409 stale_review for its own work. `approve: 'all'` stays
 * 'all' (it already means "every held candidate"). Pure.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (s3fix).
 */
export function withoutSettled(
  decision: ReviewDecisionInput,
  prior: PriorDecision,
  heldIds: Set<string>,
): ReviewDecisionInput {
  const settled = new Set(prior.rows.map((r) => r.candidateId).filter((id) => !heldIds.has(id)));
  const keep = (id: string) => !settled.has(id);
  return {
    ...decision,
    approve: decision.approve === 'all' ? 'all' : decision.approve.filter(keep),
    ...(decision.reject ? { reject: decision.reject.filter(keep) } : {}),
    ...(decision.corrections
      ? { corrections: decision.corrections.filter((c) => keep(c.candidateId)) }
      : {}),
  };
}

/**
 * The review overlay for every candidate of a decision.
 *
 * Inputs: the earlier attempt's stored rows (on a resume), this attempt's
 * records and this attempt's decider. Output: one overlay per candidate;
 * a stored row wins over this attempt's record of the same candidate,
 * because the stored row is what candidate_review holds. Pure.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (s3fix).
 */
function overlaysOf(
  prior: PriorDecision | null,
  records: ReviewRecord[],
  decider: Record<string, unknown>,
): PriorDecision['rows'] {
  const out = new Map<string, PriorDecision['rows'][number]>();
  for (const r of prior?.rows ?? []) out.set(r.candidateId, r);
  for (const r of records) {
    if (!out.has(r.candidateId)) {
      out.set(r.candidateId, {
        candidateId: r.candidateId,
        verdict: r.verdict,
        decidedBy: decider,
      });
    }
  }
  return [...out.values()];
}

function envFloat(key: string, fallback: number): number {
  const v = process.env[key];
  if (v === undefined) return fallback;
  const n = Number(v);
  return Number.isFinite(n) && n >= 0 ? n : fallback;
}

/**
 * The answer to a decision id that is already applied: nothing written again.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (surrealfix: shared by the
 * replay check and the lost-race path).
 */
async function replayedResult(
  review: CandidateReviewService,
  p: { companyId: string; docId: string; decisionId: string; prior: PriorDecision },
): Promise<ReviewedCommitResult> {
  return {
    ...emptyResult(),
    decisionId: p.decisionId,
    replayed: true,
    approved: p.prior.counts['approved'] ?? 0,
    rejected: p.prior.counts['rejected'] ?? 0,
    corrected: p.prior.counts['corrected'] ?? 0,
    autoIncluded: [],
    held: await review.refreshHold(p.companyId, p.docId),
  };
}

/**
 * This request lost the race to record its decision (0177's unique index):
 * another Brain process wrote the reviewer rows first. Re-read the decision
 * once. Applied → answer `replayed`. Not applied → the other writer is most
 * likely still running its graph write; resuming here would run that write
 * twice at once, so answer a retryable 409 instead. The caller's retry then
 * takes the normal resume path, which also covers a writer that crashed
 * after recording (Surreal advisor review, 2026-11-16).
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
 */
async function lostRecordRace(
  review: CandidateReviewService,
  p: { companyId: string; docId: string; decisionId: string },
): Promise<ReviewedCommitResult> {
  const prior = await review.priorDecision(p.companyId, p.docId, p.decisionId);
  if (prior?.applied) return replayedResult(review, { ...p, prior });
  throw new ConflictException({
    code: 'decision_in_progress',
    message: `review decision ${p.decisionId} is being applied by another request; retry it`,
    retryable: true,
  });
}

function emptyResult(): CommitResult {
  return {
    committed: false,
    entityIds: [],
    factIds: [],
    edgeIds: [],
    counts: { pending: 0, committed: 0, merged: 0, rejected: 0 },
  };
}
