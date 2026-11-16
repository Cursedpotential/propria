import { Injectable, Logger } from '@nestjs/common';
import { StringRecordId } from 'surrealdb';
import { SurrealService, queryFirst, queryRows, runTransaction } from '../db/surreal.service';
import { isUniqueViolation } from '../db/surreal-retry';
import { DecisionRecordedElsewhere } from './decision-recorded-elsewhere';

export { DecisionRecordedElsewhere };
import { idTailOf } from '../ingest/ingest-utils';
import type { CandidateRow } from './candidate-store.service';
import { DocumentStoreService, type StoredDocument } from './document-store.service';
import type { DocumentChunk } from './chunker';
import { documentTextFromChunks, locateCandidate, type CandidateSpan } from './candidate-span';
import {
  applyCorrection,
  candidateIdentity,
  entityIndexOf,
  matchKeyOf,
  type StoredCorrection,
} from './review-corrections';

/** The unique index that makes one decision's reviewer rows unique per candidate (0177). */
export const DECISION_INDEX = 'candidate_review_decision_candidate';

/** A stored candidate_review row, as the re-apply step reads it. */
interface ReviewDbRow {
  id: unknown;
  matchKey?: unknown;
  verdict?: unknown;
  corrections?: StoredCorrection;
  decisionId?: unknown;
  createdAt?: unknown;
}

/** One reviewed candidate, as the reviewed commit records it. */
export interface ReviewRecord {
  candidateId: string;
  kind: string;
  matchKey: string;
  verdict: 'approved' | 'rejected' | 'corrected';
  corrections?: StoredCorrection | undefined;
  note?: string | undefined;
}

/** Who decided: the credential that called, plus who the caller says decided. */
export interface Reviewer {
  /** First 16 hex characters of the calling key's hash — a reference, never the key. */
  keyRef: string;
  actorId?: string | undefined;
  userId?: string | undefined;
  /** The deciding person as the calling service asserts it (e.g. Matt's Keycloak subject). */
  asserted?: string | undefined;
}

/**
 * What an earlier call with the same decision id left behind (s3fix).
 * `applied` is false when its approver rows exist but the commit did not
 * finish, which the reviewed commit resumes rather than replays.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 */
export interface PriorDecision {
  counts: Record<string, number>;
  applied: boolean;
  rows: Array<{
    candidateId: string;
    verdict: ReviewRecord['verdict'];
    decidedBy: Record<string, unknown>;
  }>;
}

/** A page of held candidates for the review list (P3). */
export interface HeldPage {
  documentId: string;
  objectMeta?: Record<string, unknown> | undefined;
  reviewHold?: Record<string, unknown> | undefined;
  total: number;
  start: number;
  next: number | null;
  candidates: Array<CandidateRow & { quote?: string }>;
}

/**
 * The storage half of hold-for-review (Propria B3).
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 *
 * `hold` is what the commit step does instead of committing when
 * CANDIDATE_HOLD_FOR_REVIEW is on: it stamps each newly pending candidate
 * with heldAt, its span and its correction key, re-applies any correction
 * a reviewer already made to the same target (so a reindex or relearn
 * never loses one), and marks the document as waiting. It never writes
 * the graph. The reviewed commit itself lives in CandidateCommitService,
 * under the same per-document lock as every other commit.
 */
@Injectable()
export class CandidateReviewService {
  private readonly logger = new Logger(CandidateReviewService.name);

  constructor(
    private readonly surreal: SurrealService,
    private readonly store: DocumentStoreService,
  ) {}

  /**
   * The stored text of a document and its chunks.
   *
   * Inputs: tenant and document. Output: chunks (empty for a document
   * stored without content) and the rebuilt text. Read-only.
   */
  async text(
    companyId: string,
    doc: StoredDocument,
  ): Promise<{ chunks: DocumentChunk[]; docText: string }> {
    const chunks = doc.hasContent ? await this.store.getChunks(companyId, doc.id) : [];
    return { chunks, docText: documentTextFromChunks(chunks) };
  }

  /**
   * Hold a document's pending candidates for review instead of committing.
   *
   * Inputs: tenant, document, and its pending candidate rows (held or
   * not). Output: how many candidates now wait. Side effects: each row not
   * yet held gets heldAt, span, matchKey and — when a reviewer corrected
   * the same target before — the corrected payload and a review overlay
   * naming the correction and the prior verdict; the document's
   * reviewHold is refreshed. Never touches the graph and never decides.
   */
  async hold(companyId: string, doc: StoredDocument, pending: CandidateRow[]): Promise<number> {
    const fresh = pending.filter((r) => !r.heldAt);
    if (fresh.length > 0) {
      const { chunks, docText } = await this.text(companyId, doc);
      const entities = entityIndexOf(pending);
      const prepared = fresh.map((row) => {
        const span = locateCandidate({ docId: doc.id, chunks, docText, candidate: row });
        const key = matchKeyOf(doc.id, candidateIdentity(row, entities), span);
        return { row, span, key };
      });
      const prior = await this.latestReviews(
        companyId,
        doc.id,
        prepared.map((p) => p.key),
      );
      const updates = prepared.map(({ row, span, key }) => {
        const reviews = prior.get(key) ?? [];
        const correction = reviews.find((r) => r.corrections);
        const verdict = reviews[0];
        const corrected = correction?.corrections;
        const review: Record<string, string> = {};
        if (correction) review.reappliedFrom = String(correction.id);
        if (verdict) {
          review.priorVerdict = String(verdict.verdict);
          review.priorDecisionId = String(verdict.decisionId);
        }
        return {
          id: `candidate:${idTailOf(row.id)}`,
          key,
          span: corrected?.span ?? span,
          payload: corrected ? applyCorrection(row.payload, corrected) : row.payload,
          review: Object.keys(review).length > 0 ? review : null,
        };
      });
      await this.surreal.withCompany(companyId, async (db) => {
        await db.query(
          `FOR $u IN $updates {
             UPDATE type::record($u.id) SET
               heldAt = time::now(),
               span = $u.span,
               matchKey = $u.key,
               payload = $u.payload,
               review = $u.review ?? NONE;
           };`,
          { updates },
        );
      });
      const reapplied = updates.filter((u) => u.review?.reappliedFrom).length;
      if (reapplied > 0) {
        this.logger.log(`review hold doc=${doc.id}: re-applied ${reapplied} correction(s)`);
      }
    }
    return this.refreshHold(companyId, doc.id);
  }

  /**
   * Recount what still waits on a document and stamp its header.
   *
   * Output: the number of held pending candidates. Side effect:
   * `reviewHold` = { heldAt, held } while any wait, NONE when none do.
   */
  async refreshHold(companyId: string, docId: string): Promise<number> {
    return this.surreal.withCompany(companyId, async (db) => {
      const row = await queryFirst<{ c?: number }>(
        db,
        `SELECT count() AS c FROM candidate
           WHERE docId = type::record('source_document', $doc)
             AND status = 'pending' AND heldAt != NONE GROUP ALL`,
        { doc: idTailOf(docId) },
      );
      const held = Number(row?.c ?? 0);
      await db.query(
        held > 0
          ? `UPDATE type::record('source_document', $doc)
               SET reviewHold = { heldAt: reviewHold.heldAt ?? time::now(), held: $held } RETURN NONE`
          : `UPDATE type::record('source_document', $doc) SET reviewHold = NONE RETURN NONE`,
        { doc: idTailOf(docId), held },
      );
      return held;
    });
  }

  /**
   * The newest reviews per correction key on one document, newest first.
   *
   * Inputs: tenant, document, keys. Output: key → its review rows.
   */
  async latestReviews(
    companyId: string,
    docId: string,
    keys: string[],
  ): Promise<Map<string, ReviewDbRow[]>> {
    const out = new Map<string, ReviewDbRow[]>();
    if (keys.length === 0) return out;
    const rows = await this.surreal.withCompany(companyId, (db) =>
      queryRows<ReviewDbRow>(
        db,
        `SELECT * FROM candidate_review
           WHERE docId = type::record('source_document', $doc) AND matchKey IN $keys
           ORDER BY createdAt DESC`,
        { doc: idTailOf(docId), keys: [...new Set(keys)] },
      ),
    );
    for (const r of rows) {
      const key = String(r.matchKey);
      out.set(key, [...(out.get(key) ?? []), r]);
    }
    return out;
  }

  /**
   * What an earlier call with this decision id left on this document.
   *
   * Inputs: tenant, document, decision id. Output: null when the id is
   * new; else its rows (candidate, verdict, decider), the counts by
   * verdict, and `applied` — true only when the reviewed commit finished
   * (every row carries appliedAt, 0176). A decision whose approver rows
   * were written but whose graph write or finish step failed reads
   * `applied: false`, and the reviewed commit resumes it instead of
   * answering `replayed`. Read-only.
   * Byline: Claude Code · Opus 5.5 · 2026-11-16 (s3fix: recorded vs applied).
   */
  async priorDecision(
    companyId: string,
    docId: string,
    decisionId: string,
  ): Promise<PriorDecision | null> {
    const rows = await this.surreal.withCompany(companyId, (db) =>
      queryRows<{
        candidateId?: unknown;
        verdict?: unknown;
        decidedBy?: Record<string, unknown>;
        appliedAt?: unknown;
      }>(
        db,
        `SELECT candidateId, verdict, decidedBy, appliedAt FROM candidate_review
           WHERE docId = type::record('source_document', $doc) AND decisionId = $d`,
        { doc: idTailOf(docId), d: decisionId },
      ),
    );
    if (rows.length === 0) return null;
    const counts: Record<string, number> = {};
    for (const r of rows) {
      const v = String(r.verdict);
      counts[v] = (counts[v] ?? 0) + 1;
    }
    return {
      counts,
      applied: rows.every((r) => r.appliedAt !== undefined && r.appliedAt !== null),
      rows: rows.map((r) => ({
        candidateId: String(r.candidateId),
        verdict: String(r.verdict) as ReviewRecord['verdict'],
        decidedBy: r.decidedBy ?? {},
      })),
    };
  }

  /**
   * Write a decision's approver rows — BEFORE anything reaches the graph.
   *
   * Inputs: tenant, document, decision id, reviewer and the records (one
   * per reviewed candidate). Output: none. Side effect: one INSERT into
   * candidate_review (a single statement, so all rows or none) with
   * appliedAt unset. The reviewed commit calls this first, so a graph
   * write can never exist without the reviewer's row behind it; a failure
   * after it leaves a recorded-but-unapplied decision that a retry with
   * the same decision id resumes (see priorDecision / finishDecision).
   * Throws DecisionRecordedElsewhere when 0177's unique index shows
   * another writer recorded the same decision first.
   * Byline: Claude Code · Opus 5.5 · 2026-11-16 (s3fix: approver row first;
   * surrealfix: the unique index is the authority across processes).
   */
  async recordDecision(p: {
    companyId: string;
    docId: string;
    decisionId: string;
    reviewer: Reviewer;
    records: ReviewRecord[];
  }): Promise<void> {
    if (p.records.length === 0) return;
    const decidedBy = decidedByOf(p.reviewer);
    const docRef = new StringRecordId(`source_document:${idTailOf(p.docId)}`);
    const rows = p.records.map((r) => ({
      docId: docRef,
      candidateId: r.candidateId,
      kind: r.kind,
      matchKey: r.matchKey,
      verdict: r.verdict,
      ...(r.corrections ? { corrections: r.corrections } : {}),
      decisionId: p.decisionId,
      decidedBy,
      ...(r.note ? { note: r.note } : {}),
    }));
    try {
      await this.surreal.withCompany(p.companyId, async (db) => {
        await db.query(`INSERT INTO candidate_review $rows RETURN NONE;`, { rows });
      });
    } catch (e) {
      // 0177's candidate_review_decision_candidate index: another writer
      // (another Brain process — the commit lock is per process) recorded
      // this decision first. The INSERT is one statement, so none of these
      // rows landed; the caller decides between replayed and "retry".
      if (isUniqueViolation(e) && String((e as Error).message).includes(DECISION_INDEX)) {
        throw new DecisionRecordedElsewhere(p.decisionId);
      }
      throw e;
    }
  }

  /**
   * Finish a decision after its graph write: overlays, held payloads and
   * the applied stamp, in one transaction.
   *
   * Inputs: tenant, document, decision id, the review overlay per
   * candidate (verdict and decider), and the corrected payloads of rows
   * that stay held. Output: none. Side effects, all or nothing (BEGIN …
   * COMMIT): each candidate's `review` overlay; payload/span of rows a
   * correction left held; appliedAt on every candidate_review row of the
   * decision, which is what turns a later call with the same id into a
   * `replayed` answer.
   * Byline: Claude Code · Opus 5.5 · 2026-11-16 (s3fix).
   */
  async finishDecision(p: {
    companyId: string;
    docId: string;
    decisionId: string;
    overlays: Array<{
      candidateId: string;
      verdict: ReviewRecord['verdict'];
      decidedBy: Record<string, unknown>;
    }>;
    stillHeld: Array<{ id: string; payload: Record<string, unknown>; span?: CandidateSpan }>;
  }): Promise<void> {
    const overlays = p.overlays.map((o) => ({
      id: `candidate:${idTailOf(o.candidateId)}`,
      review: { decisionId: p.decisionId, verdict: o.verdict, decidedBy: o.decidedBy },
    }));
    const held = p.stillHeld.map((h) => ({
      id: `candidate:${idTailOf(h.id)}`,
      payload: h.payload,
      span: h.span ?? null,
    }));
    await this.surreal.withCompany(p.companyId, async (db) => {
      await runTransaction(db, (tx) =>
        tx
          .add(`FOR $o IN $overlays { UPDATE type::record($o.id) SET review = $o.review; }`)
          .add(
            `FOR $h IN $held {
               UPDATE type::record($h.id) SET payload = $h.payload, span = $h.span ?? span;
             }`,
          )
          // LET-select-ids → UPDATE $ids, not UPDATE … WHERE: the WHERE would be
          // planned through a compound index ((docId, decisionId), and 0177's
          // (docId, decisionId, candidateId)), the 3.2.4 trap in
          // document-purge.util.ts where a write can silently match nothing
          // (surrealfix, Claude Code · Opus 5.5 · 2026-11-16).
          .add(
            `LET $reviewIds = (SELECT VALUE id FROM candidate_review
               WHERE docId = type::record('source_document', $doc)
                 AND decisionId = $d AND appliedAt = NONE)`,
          )
          .add(`UPDATE $reviewIds SET appliedAt = time::now() RETURN NONE`)
          .add('RETURN true')
          .bind('overlays', overlays)
          .bind('held', held)
          .bind('doc', idTailOf(p.docId))
          .bind('d', p.decisionId),
      );
    });
  }

  /**
   * One page of a document's held candidates for review (P3).
   *
   * Inputs: tenant, document, page start and size, and whether the caller
   * may read source text. Output: the page with each row's span, review
   * overlay and — when `withQuote` — the quoted source words; spans are
   * computed for any row held before they were stamped. Read-only.
   */
  async listHeld(p: {
    companyId: string;
    doc: StoredDocument;
    start: number;
    limit: number;
    withQuote: boolean;
  }): Promise<HeldPage> {
    const { companyId, doc } = p;
    const [total, rows] = await this.surreal.withCompany(companyId, async (db) => {
      const count = await queryFirst<{ c?: number }>(
        db,
        `SELECT count() AS c FROM candidate
           WHERE docId = type::record('source_document', $doc)
             AND status = 'pending' AND heldAt != NONE GROUP ALL`,
        { doc: idTailOf(doc.id) },
      );
      const page = await queryRows<Record<string, unknown>>(
        db,
        `SELECT * FROM candidate
           WHERE docId = type::record('source_document', $doc)
             AND status = 'pending' AND heldAt != NONE
           ORDER BY chunkSeq ASC, id ASC LIMIT $limit START $start`,
        { doc: idTailOf(doc.id), start: p.start, limit: p.limit },
      );
      return [Number(count?.c ?? 0), page] as const;
    });
    const needText = p.withQuote || rows.some((r) => !r.span);
    const { chunks, docText } = needText
      ? await this.text(companyId, doc)
      : { chunks: [], docText: '' };
    const candidates = rows.map((r) => {
      const row = toCandidateRow(r);
      const s =
        (row.span as unknown as CandidateSpan | undefined) ??
        locateCandidate({ docId: doc.id, chunks, docText, candidate: row });
      return {
        ...row,
        span: s as unknown as Record<string, unknown>,
        ...(p.withQuote && s.exact ? { quote: docText.slice(s.charStart, s.charEnd) } : {}),
      };
    });
    const next = p.start + rows.length < total ? p.start + rows.length : null;
    return {
      documentId: doc.id,
      ...(doc.objectMeta ? { objectMeta: doc.objectMeta } : {}),
      ...(doc.reviewHold ? { reviewHold: doc.reviewHold } : {}),
      total,
      start: p.start,
      next,
      candidates,
    };
  }

  /**
   * Documents with candidates waiting for review, oldest hold first,
   * filtered on objectMeta (P3's queue).
   *
   * Inputs: tenant, equality filters on objectMeta keys, page start and
   * size. Output: document ids with title, objectMeta and reviewHold, the
   * total and the next start. Read-only.
   */
  async listHeldDocuments(p: {
    companyId: string;
    filters: Record<string, string>;
    start: number;
    limit: number;
    /**
     * The per-user scope fence (0128, fork ground rule 2): a user-bound
     * caller sees tenant-global documents and its own user's, never
     * another user's. Undefined (M2M credential) = tenant-wide.
     */
    scopeUser?: string | undefined;
  }): Promise<{ total: number; start: number; next: number | null; documents: unknown[] }> {
    const clauses = Object.keys(p.filters).map((k, i) => `objectMeta.${k} = $f${i}`);
    if (p.scopeUser !== undefined) clauses.push('(userId = NONE OR userId = $scopeUser)');
    const where = ['reviewHold != NONE', ...clauses].join(' AND ');
    const vars: Record<string, unknown> = {
      start: p.start,
      limit: p.limit,
      ...(p.scopeUser !== undefined ? { scopeUser: p.scopeUser } : {}),
    };
    Object.values(p.filters).forEach((v, i) => (vars[`f${i}`] = v));
    return this.surreal.withCompany(p.companyId, async (db) => {
      const count = await queryFirst<{ c?: number }>(
        db,
        `SELECT count() AS c FROM source_document WHERE ${where} GROUP ALL`,
        vars,
      );
      const documents = await queryRows<Record<string, unknown>>(
        db,
        `SELECT id, title, kind, occurredAt, status, objectMeta, reviewHold,
                reviewHold.heldAt AS heldAt
           FROM source_document WHERE ${where}
           ORDER BY heldAt ASC, id ASC LIMIT $limit START $start`,
        vars,
      );
      const total = Number(count?.c ?? 0);
      const next = p.start + documents.length < total ? p.start + documents.length : null;
      return {
        total,
        start: p.start,
        next,
        documents: documents.map((d) => ({ ...d, id: String(d.id) })),
      };
    });
  }
}

/**
 * The decider object stored on candidate_review rows and overlays.
 *
 * Input: the reviewer (calling key reference plus the asserted decider).
 * Output: only the fields that are set. Pure.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (s3fix: shared by record and finish).
 */
export function decidedByOf(reviewer: Reviewer): Record<string, unknown> {
  return {
    keyRef: reviewer.keyRef,
    ...(reviewer.actorId ? { actorId: reviewer.actorId } : {}),
    ...(reviewer.userId ? { userId: reviewer.userId } : {}),
    ...(reviewer.asserted ? { asserted: reviewer.asserted } : {}),
  };
}

/** A raw candidate row → CandidateRow (the store's mapping, for the review list). */
function toCandidateRow(r: Record<string, unknown>): CandidateRow {
  return {
    id: String(r.id),
    runId: String(r.runId),
    chunkSeq: Number(r.chunkSeq),
    kind: r.kind as CandidateRow['kind'],
    confidence: Number(r.confidence),
    status: String(r.status),
    payload: (r.payload as Record<string, unknown>) ?? {},
    ...(r.heldAt ? { heldAt: String(r.heldAt) } : {}),
    ...(r.span ? { span: r.span as Record<string, unknown> } : {}),
    ...(r.matchKey ? { matchKey: String(r.matchKey) } : {}),
    ...(r.review ? { review: r.review as Record<string, unknown> } : {}),
  };
}
