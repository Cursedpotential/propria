import {
  BadRequestException,
  Body,
  Controller,
  Get,
  NotFoundException,
  Param,
  Post,
  Query,
  Req,
  UseGuards,
} from '@nestjs/common';
import { SkipThrottle } from '@nestjs/throttler';
import { ApiKeyGuard, RequireScopes } from '../auth/api-key.guard';
import { PolicyAction } from '../policy/action-registry';
import type { AuthenticatedRequest } from '../auth/api-key.types';
import { getPolicyContext } from '../common/request-context';
import { DocumentStoreService } from './document-store.service';
import { CandidateCommitService } from './candidate-commit.service';
import { CandidateReviewService } from './candidate-review.service';
import type { CandidateRow } from './candidate-store.service';
import { assertDocumentIngestEnabled } from './documents-gate';
import { assertDocVisibleToCaller, redactGatedCandidates } from './documents.controller';
import { OBJECT_META_FILTER_KEYS } from './document-object-meta';
import { holdForReviewEnabled } from './review-hold';
import { pinUserScope } from '../auth/user-scope';
import type { ReviewCorrectionInput, ReviewDecisionInput } from './review-corrections';

const MAX_PAGE = 200;
const MAX_LISTED = 2_000;

/** Parse `start`/`limit` query strings into a bounded page. */
function page(start?: string, limit?: string): { start: number; limit: number } {
  const s = start === undefined ? 0 : Number(start);
  const l = limit === undefined ? 50 : Number(limit);
  if (!Number.isInteger(s) || s < 0 || !Number.isInteger(l) || l < 1 || l > MAX_PAGE) {
    throw new BadRequestException(`start must be >= 0 and limit 1..${MAX_PAGE}`);
  }
  return { start: s, limit: l };
}

function idList(v: unknown, field: string): string[] {
  if (v === undefined) return [];
  if (
    !Array.isArray(v) ||
    v.length > MAX_LISTED ||
    v.some((x) => typeof x !== 'string' || x.length === 0 || x.length > 256)
  ) {
    throw new BadRequestException(`${field} must be an array of candidate ids`);
  }
  return v as string[];
}

/**
 * Validate the review body's shape (field values are checked per kind in
 * review-corrections.ts).
 */
function parseDecision(body: Record<string, unknown> | undefined): ReviewDecisionInput {
  const b = body ?? {};
  const decisionId = b['decisionId'];
  if (typeof decisionId !== 'string' || !decisionId || decisionId.length > 128) {
    throw new BadRequestException('decisionId is required (a string of at most 128 characters)');
  }
  const approveRaw = b['approve'];
  const approve = approveRaw === 'all' ? 'all' : idList(approveRaw ?? [], 'approve');
  const reject = idList(b['reject'], 'reject');
  const correctionsRaw = b['corrections'] ?? [];
  if (!Array.isArray(correctionsRaw) || correctionsRaw.length > MAX_LISTED) {
    throw new BadRequestException('corrections must be an array');
  }
  const corrections = correctionsRaw.map((c: unknown, i): ReviewCorrectionInput => {
    if (
      typeof c !== 'object' ||
      c === null ||
      typeof (c as { candidateId?: unknown }).candidateId !== 'string'
    ) {
      throw new BadRequestException(`corrections[${i}].candidateId is required`);
    }
    const o = c as Record<string, unknown>;
    const set = o['set'];
    if (set !== undefined && (typeof set !== 'object' || set === null || Array.isArray(set))) {
      throw new BadRequestException(`corrections[${i}].set must be an object`);
    }
    const span = o['span'] as { charStart?: unknown; charEnd?: unknown } | undefined;
    if (span !== undefined && (typeof span !== 'object' || span === null)) {
      throw new BadRequestException(`corrections[${i}].span must be { charStart, charEnd }`);
    }
    return {
      candidateId: o['candidateId'] as string,
      ...(set ? { set: set as Record<string, unknown> } : {}),
      ...(span
        ? { span: { charStart: Number(span.charStart), charEnd: Number(span.charEnd) } }
        : {}),
    };
  });
  const decidedBy = b['decidedBy'];
  if (decidedBy !== undefined && (typeof decidedBy !== 'string' || decidedBy.length > 256)) {
    throw new BadRequestException('decidedBy must be a string of at most 256 characters');
  }
  const note = b['note'];
  if (note !== undefined && (typeof note !== 'string' || note.length > 2_000)) {
    throw new BadRequestException('note must be a string of at most 2000 characters');
  }
  if (
    approve !== 'all' &&
    approve.length === 0 &&
    reject.length === 0 &&
    corrections.length === 0
  ) {
    throw new BadRequestException('a decision must approve, reject or correct something');
  }
  return {
    decisionId,
    approve,
    reject,
    corrections,
    ...(decidedBy ? { decidedBy } : {}),
    ...(note ? { note } : {}),
  };
}

/**
 * Hold-for-review surface (Propria B3, P3). Byline: Claude Code · Opus
 * 5.5 · 2026-11-16.
 *
 * Reading what waits is `brain:read` (with the same predicate/ABAC
 * redaction and per-user fence as the candidate audit view; the quoted
 * source words only with `brain:read_pii`). Deciding is `brain:admin`:
 * the Propria owner key holds it and the operator agents' key does not,
 * so an agent can list what waits but never approve it — and no new
 * scope, which would change the Triad token contract, is needed.
 */
@Controller('v1')
@UseGuards(ApiKeyGuard)
export class ReviewController {
  constructor(
    private readonly store: DocumentStoreService,
    private readonly commit: CandidateCommitService,
    private readonly review: CandidateReviewService,
  ) {}

  /**
   * List one document's held candidates, paged, with spans.
   *
   * GET /v1/documents/:id/held?start=0&limit=50 (brain:read). Output: the
   * document's objectMeta and hold, the page of held candidates (span in
   * UTF-16 and code points, correction overlay, prior verdict), `total`
   * and `next` (null on the last page). Read-only.
   */
  // eslint-disable-next-line max-params -- decorated route handler: @Req/@Param/@Query bindings
  // A read of stored rows, no model call: the per-credential 'expensive' bucket (10/min) is for model-backed
  // routes. Without this skip a 63-document P3 batch read waited ~7 minutes on 429s (Propria TASK-22, 2026-11-30).
  @SkipThrottle({ expensive: true })
  @Get('documents/:id/held')
  @RequireScopes('brain:read')
  @PolicyAction('rest.documents.held')
  async listHeld(
    @Req() req: AuthenticatedRequest,
    @Param('id') id: string,
    @Query('start') start?: string,
    @Query('limit') limit?: string,
  ) {
    assertDocumentIngestEnabled();
    const companyId = req.brainAuth.companyId;
    const doc = await this.store.getById(companyId, id);
    if (!doc) throw new NotFoundException('document not found');
    assertDocVisibleToCaller(doc);
    const scopes = req.brainAuth.scopes;
    const result = await this.review.listHeld({
      companyId,
      doc,
      ...page(start, limit),
      withQuote: scopes.includes('brain:read_pii'),
    });
    // The quote is stripped before the redaction gate and put back only on
    // rows the gate left whole: a redacted fact's quote is the same words
    // its object and clause were redacted for.
    const bare: CandidateRow[] = result.candidates.map(({ quote: _quote, ...row }) => row);
    const redacted = redactGatedCandidates(bare, scopes, getPolicyContext() ?? null);
    return {
      ...result,
      candidates: redacted.map((c, i) => {
        const quote = result.candidates[i]?.quote;
        return c.payload['redacted'] === true || quote === undefined ? c : { ...c, quote };
      }),
    };
  }

  /**
   * List documents with candidates waiting, filtered on objectMeta.
   *
   * GET /v1/review/held?container_id=…&package_id=…&generation_id=…&
   * conversation_id=…&source_party=…&start=0&limit=50 (brain:read).
   * Output: documents (id, title, kind, occurredAt, status, objectMeta,
   * reviewHold), oldest hold first, with `total` and `next`. Read-only.
   */
  @Get('review/held')
  @RequireScopes('brain:read')
  @PolicyAction('rest.review.held')
  async listHeldDocuments(
    @Req() req: AuthenticatedRequest,
    @Query() query: Record<string, string | undefined>,
  ) {
    assertDocumentIngestEnabled();
    const filters: Record<string, string> = {};
    for (const key of OBJECT_META_FILTER_KEYS) {
      const v = query[key];
      if (typeof v === 'string' && v.length > 0) filters[key] = v;
    }
    const scopeUser = pinUserScope(undefined);
    return this.review.listHeldDocuments({
      companyId: req.brainAuth.companyId,
      filters,
      ...page(query['start'], query['limit']),
      ...(scopeUser !== undefined ? { scopeUser } : {}),
    });
  }

  /**
   * Report whether the commit step holds candidates for review.
   *
   * GET /v1/review/hold (brain:read). Output: `{ holdForReview }`, read at
   * call time from CANDIDATE_HOLD_FOR_REVIEW. Read-only. A submitter that
   * must never have its text committed unreviewed (Propria's package run,
   * Phase 2; Claude Code · Opus 5.5 · 2026-11-22) reads this before it
   * sends source text and refuses while it is false. Answers 503 like the
   * other document routes while DOCUMENT_INGEST_ENABLED is off.
   */
  @Get('review/hold')
  @RequireScopes('brain:read')
  @PolicyAction('rest.review.hold')
  holdStatus(): { holdForReview: boolean } {
    assertDocumentIngestEnabled();
    return { holdForReview: holdForReviewEnabled() };
  }

  /**
   * Commit exactly what a reviewer approved — the only way held
   * candidates reach the graph.
   *
   * POST /v1/documents/:id/review (brain:admin). Body: { decisionId,
   * approve: 'all' | [ids], reject?: [ids], corrections?: [{ candidateId,
   * set?: {field: value}, span?: {charStart, charEnd} }], decidedBy?, note? }.
   * Output: the commit result plus decisionId, replayed, approved,
   * rejected, corrected, autoIncluded and the count still held. Side
   * effects: graph writes for the approved rows, candidate statuses,
   * candidate_review rows naming the calling credential (key hash
   * reference, actor, user) and the asserted decider; the document is
   * marked committed when anything was written. 409 when a listed
   * candidate is no longer held; 400 for a bad body or correction.
   */
  @Post('documents/:id/review')
  @RequireScopes('brain:admin')
  @PolicyAction('rest.documents.review')
  async commitReview(
    @Req() req: AuthenticatedRequest,
    @Param('id') id: string,
    @Body() body: Record<string, unknown>,
  ) {
    assertDocumentIngestEnabled();
    const decision = parseDecision(body);
    const companyId = req.brainAuth.companyId;
    const doc = await this.store.getById(companyId, id);
    if (!doc) throw new NotFoundException('document not found');
    assertDocVisibleToCaller(doc);
    const auth = req.brainAuth;
    const result = await this.commit.commitReviewed(companyId, doc, {
      decision,
      reviewer: {
        // 16 hex characters of the key's hash: enough to tell keys apart in
        // the record, never the key itself.
        keyRef: auth.keyHash.replace(/^sha256:/, '').slice(0, 16),
        ...(auth.actorId ? { actorId: auth.actorId } : {}),
        ...(auth.userId ? { userId: auth.userId } : {}),
      },
    });
    if (result.committed) {
      await this.store.setStatus({ companyId, docId: doc.id, status: 'committed' });
    }
    return result;
  }
}
