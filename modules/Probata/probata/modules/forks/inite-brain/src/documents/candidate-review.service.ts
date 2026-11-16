import { Injectable, Logger } from '@nestjs/common';
import { StringRecordId } from 'surrealdb';
import { SurrealService, queryFirst, queryRows } from '../db/surreal.service';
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
   * Whether a decision id was already applied to this document, and how.
   *
   * Output: null when new; else the counts by verdict of what it recorded.
   */
  async priorDecision(
    companyId: string,
    docId: string,
    decisionId: string,
  ): Promise<Record<string, number> | null> {
    const rows = await this.surreal.withCompany(companyId, (db) =>
      queryRows<{ verdict?: unknown }>(
        db,
        `SELECT verdict FROM candidate_review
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
    return counts;
  }

  /**
   * Record a decision: one candidate_review row per reviewed candidate,
   * and the review overlay (plus any corrected payload) on each row.
   *
   * Inputs: tenant, document, decision id, reviewer, the records, and the
   * corrected payloads of rows that stay held. Side effects: INSERT into
   * candidate_review; UPDATE of each candidate's `review` (and payload /
   * span where a correction left the row held).
   */
  async record(p: {
    companyId: string;
    docId: string;
    decisionId: string;
    reviewer: Reviewer;
    records: ReviewRecord[];
    stillHeld: Array<{ id: string; payload: Record<string, unknown>; span?: CandidateSpan }>;
  }): Promise<void> {
    if (p.records.length === 0) return;
    const decidedBy = {
      keyRef: p.reviewer.keyRef,
      ...(p.reviewer.actorId ? { actorId: p.reviewer.actorId } : {}),
      ...(p.reviewer.userId ? { userId: p.reviewer.userId } : {}),
      ...(p.reviewer.asserted ? { asserted: p.reviewer.asserted } : {}),
    };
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
    const overlays = p.records.map((r) => ({
      id: `candidate:${idTailOf(r.candidateId)}`,
      review: { decisionId: p.decisionId, verdict: r.verdict, decidedBy },
    }));
    const held = p.stillHeld.map((h) => ({
      id: `candidate:${idTailOf(h.id)}`,
      payload: h.payload,
      span: h.span ?? null,
    }));
    await this.surreal.withCompany(p.companyId, async (db) => {
      await db.query(
        `INSERT INTO candidate_review $rows;
         FOR $o IN $overlays { UPDATE type::record($o.id) SET review = $o.review; };
         FOR $h IN $held {
           UPDATE type::record($h.id) SET payload = $h.payload, span = $h.span ?? span;
         };`,
        { rows, overlays, held },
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
