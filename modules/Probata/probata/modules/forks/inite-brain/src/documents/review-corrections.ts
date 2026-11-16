/**
 * The pure half of review: target identity, correction checks, and which
 * rows a reviewed commit must carry (Propria B3, changes 3 and 4).
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 *
 * A reviewer's correction must survive a re-extraction (gotcha S-11): a
 * reindex or relearn deletes and recreates candidate rows, so a
 * correction keyed by candidate id would be lost. It is keyed instead by
 * `matchKey` = sha256(document, target identity, span), computed from the
 * payload AS EXTRACTED. The same extraction of the same words yields the
 * same key, and the stored correction is applied to the new row.
 *
 * Brain facts must match the source word for word (P3 rule: words are
 * re-selected, never typed in), so a corrected name or value is
 * re-grounded against the stored text and a corrected span is taken from
 * the stored text itself.
 *
 * Pure module — no I/O. Throws Nest HTTP exceptions for bad input.
 */
import { createHash } from 'node:crypto';
import { BadRequestException, ConflictException } from '@nestjs/common';
import {
  isGroundedSpan,
  normalizeEntityType,
  normalizeForGrounding,
} from '../ai/extractor-internals/grounding';
import { spanAt, type CandidateSpan } from './candidate-span';

/** The fields of a candidate row review reads. */
export interface ReviewRow {
  id: string;
  runId: string;
  chunkSeq: number;
  kind: string;
  status: string;
  payload: Record<string, unknown>;
  /** Set when the commit step held the row for review (0175). */
  heldAt?: string | undefined;
}

/** One correction as the reviewer sends it. */
export interface ReviewCorrectionInput {
  candidateId: string;
  /** Field → corrected value; the allowed fields depend on the kind. */
  set?: Record<string, unknown>;
  /** A re-selected span: UTF-16 offsets into the stored document text. */
  span?: { charStart: number; charEnd: number };
  note?: string;
}

/** A correction as it is stored and re-applied: the fields it sets, and the span. */
export interface StoredCorrection {
  set: Record<string, unknown>;
  span?: CandidateSpan;
}

/** Correctable fields per candidate kind, with their length caps. */
const CORRECTABLE: Record<string, Record<string, number>> = {
  entity: { name: 256, type: 64, canonical: 256 },
  fact: { predicate: 128, object: 2_000, clause: 2_000, eventTime: 10, endTime: 10 },
  relation: { kind: 128, clause: 2_000, eventTime: 10, endTime: 10 },
};

/** Fields whose value must appear in the stored document text. */
const GROUNDED_FIELDS = new Set(['name', 'object']);

const DAY = /^\d{4}-\d{2}-\d{2}$/;

/** Fold a value the way the grounding gate does, for identity keys. */
function fold(v: unknown): string {
  return typeof v === 'string' ? normalizeForGrounding(v) : '';
}

function scopeRef(runId: string, chunkSeq: number, entityIndex: unknown): string {
  return `${runId}\x00${chunkSeq}\x00${String(entityIndex)}`;
}

/**
 * Index entity candidates by their batch-local reference.
 *
 * Inputs: candidate rows (any status). Output: (run, chunk, entityIndex) →
 * entity row, the lookup facts and relations use for their subject.
 */
export function entityIndexOf<R extends ReviewRow>(rows: R[]): Map<string, R> {
  const out = new Map<string, R>();
  for (const r of rows) {
    if (r.kind !== 'entity') continue;
    out.set(scopeRef(r.runId, r.chunkSeq, r.payload.entityIndex), r);
  }
  return out;
}

/** The entity rows a fact or relation refers to, in its own (run, chunk). */
export function referencedEntities<R extends ReviewRow>(
  row: ReviewRow,
  entities: Map<string, R>,
): R[] {
  const refs =
    row.kind === 'fact'
      ? [row.payload.entityIndex]
      : row.kind === 'relation'
        ? [row.payload.fromEntityIndex, row.payload.toEntityIndex]
        : [];
  return refs.flatMap((ix) => {
    const e = entities.get(scopeRef(row.runId, row.chunkSeq, ix));
    return e ? [e] : [];
  });
}

/**
 * The target identity of a candidate, independent of its row id.
 *
 * Inputs: the row and the entity lookup. Output: a string naming what the
 * candidate claims — entity: name and type; fact: subject, predicate and
 * value; relation: both ends and the kind; other kinds: their label text.
 */
export function candidateIdentity(row: ReviewRow, entities: Map<string, ReviewRow>): string {
  const p = row.payload;
  const nameOf = (ix: unknown) =>
    fold(entities.get(scopeRef(row.runId, row.chunkSeq, ix))?.payload.name);
  switch (row.kind) {
    case 'entity':
      return `entity|${fold(p.name)}|${fold(p.type)}`;
    case 'fact':
      return `fact|${nameOf(p.entityIndex)}|${String(p.predicate ?? '')}|${fold(p.object)}`;
    case 'relation':
      return `relation|${nameOf(p.fromEntityIndex)}|${String(p.kind ?? '')}|${nameOf(p.toEntityIndex)}`;
    default:
      return `${row.kind}|${fold(p.label)}|${fold(p.subject)}|${fold(p.to)}`;
  }
}

/**
 * The correction key of a candidate: document + identity + span.
 *
 * Inputs: the document id, the identity string and the span. Output: a
 * sha256 hex digest. An exact span keys on its UTF-16 offsets; a chunk
 * locator keys on the chunk.
 */
export function matchKeyOf(docId: string, identity: string, span: CandidateSpan): string {
  const where = span.exact ? `${span.charStart}:${span.charEnd}` : `chunk:${span.chunkSeq}`;
  return createHash('sha256').update(`${docId}\x1f${identity}\x1f${where}`).digest('hex');
}

/**
 * Check one reviewer correction and turn it into the stored form.
 *
 * Inputs: the held row it targets, the correction, the stored document
 * text (empty when the document has no stored content) and its id.
 * Output: the fields to set and the re-selected span. Throws 400 for a
 * field the kind does not allow, a value over its cap, a malformed date,
 * a name or value that does not appear in the source, a span outside the
 * text, or a fact span that does not contain the fact's value.
 */
export function checkCorrection(p: {
  row: ReviewRow;
  input: ReviewCorrectionInput;
  docText: string;
  docId: string;
}): StoredCorrection {
  const { row, input } = p;
  const allowed = CORRECTABLE[row.kind];
  if (!allowed) {
    throw new BadRequestException(`candidate ${row.id}: kind '${row.kind}' cannot be corrected`);
  }
  const set: Record<string, unknown> = {};
  for (const [field, value] of Object.entries(input.set ?? {})) {
    set[field] = checkField(row, allowed, [field, value]);
  }
  const span = input.span ? spanOf(p, input.span) : undefined;
  if (span) applySpan(row, set, p.docText.slice(span.charStart, span.charEnd).trim());
  assertGrounded(row, set, p.docText);
  if (Object.keys(set).length === 0 && !span) {
    throw new BadRequestException(`candidate ${row.id}: a correction must set a field or a span`);
  }
  return { set, ...(span ? { span } : {}) };
}

/** One corrected field: allowed for the kind, a bounded string, a well-formed date. */
function checkField(
  row: ReviewRow,
  allowed: Record<string, number>,
  [field, value]: [string, unknown],
): unknown {
  const cap = allowed[field];
  if (cap === undefined) {
    throw new BadRequestException(
      `candidate ${row.id}: '${field}' is not a correctable field of a ${row.kind} ` +
        `(allowed: ${Object.keys(allowed).join(', ')})`,
    );
  }
  if (typeof value !== 'string' || value.length === 0 || value.length > cap) {
    throw new BadRequestException(
      `candidate ${row.id}: '${field}' must be a non-empty string of at most ${cap} characters`,
    );
  }
  if ((field === 'eventTime' || field === 'endTime') && !DAY.test(value)) {
    throw new BadRequestException(`candidate ${row.id}: '${field}' must be YYYY-MM-DD`);
  }
  return field === 'type' ? normalizeEntityType(value) : value;
}

/** A re-selected span sets an entity's name or a fact's or relation's clause from the source. */
function applySpan(row: ReviewRow, set: Record<string, unknown>, quote: string): void {
  if (row.kind === 'entity') set.name = quote;
  else set.clause = quote;
  if (row.kind !== 'fact') return;
  const value = (set.object ?? row.payload.object) as unknown;
  if (!isGroundedSpan(normalizeForGrounding(quote), fold(value))) {
    throw new BadRequestException(
      `candidate ${row.id}: the selected span does not contain the fact's value`,
    );
  }
}

/** A corrected name or value must appear in the stored text — words are selected, never typed in. */
function assertGrounded(row: ReviewRow, set: Record<string, unknown>, docText: string): void {
  for (const field of Object.keys(set)) {
    if (!GROUNDED_FIELDS.has(field)) continue;
    if (!docText) {
      throw new BadRequestException(
        `candidate ${row.id}: '${field}' cannot be corrected — the document has no stored text to check it against`,
      );
    }
    if (!isGroundedSpan(normalizeForGrounding(docText), fold(set[field]))) {
      throw new BadRequestException(
        `candidate ${row.id}: corrected '${field}' does not appear in the source text; select the words in the source instead`,
      );
    }
  }
}

function spanOf(
  p: { row: ReviewRow; docText: string; docId: string },
  s: { charStart: number; charEnd: number },
): CandidateSpan {
  const ok =
    Number.isInteger(s.charStart) &&
    Number.isInteger(s.charEnd) &&
    s.charStart >= 0 &&
    s.charStart < s.charEnd &&
    s.charEnd <= p.docText.length;
  if (!ok) {
    throw new BadRequestException(
      `candidate ${p.row.id}: span must be integer UTF-16 offsets with 0 <= charStart < charEnd <= ${p.docText.length}`,
    );
  }
  return spanAt({
    docText: p.docText,
    docId: p.docId,
    chunkSeq: p.row.chunkSeq,
    charStart: s.charStart,
    charEnd: s.charEnd,
    exact: true,
  });
}

/**
 * Apply a stored correction to a candidate payload.
 *
 * Inputs: the payload as extracted and the correction. Output: a new
 * payload with the corrected fields set; the input is not changed.
 */
export function applyCorrection(
  payload: Record<string, unknown>,
  correction: StoredCorrection,
): Record<string, unknown> {
  return { ...payload, ...correction.set };
}

/** A reviewer's decision on one document, as the route receives it. */
export interface ReviewDecisionInput {
  decisionId: string;
  /** 'all' = every held candidate not rejected; else the listed ids. */
  approve: 'all' | string[];
  reject?: string[];
  corrections?: ReviewCorrectionInput[];
  /** Who decided, as the calling service asserts it (stored as asserted). */
  decidedBy?: string;
  note?: string;
}

/** The entity rows an approved row needs; 409 when one no longer exists. */
function subjectsOf<R extends ReviewRow>(row: ReviewRow, entities: Map<string, R>): R[] {
  const subjects = referencedEntities(row, entities);
  const needed = row.kind === 'fact' ? 1 : row.kind === 'relation' ? 2 : 0;
  if (subjects.length < needed) {
    throw new ConflictException({
      error: 'subject_missing',
      message: `candidate ${row.id} refers to an entity candidate that no longer exists`,
      candidateIds: [row.id],
    });
  }
  return subjects;
}

/**
 * A subject entity may come along with an approved fact only if the
 * reviewer can see it (held) or it is already in the graph (committed, or
 * merged into a committed one). One this decision rejects is a 400; one
 * rejected or expired earlier, or not yet held, is a 409 — never written.
 */
function assertSubjectUsable(row: ReviewRow, e: ReviewRow, rejectIds: Set<string>): void {
  if (rejectIds.has(e.id)) {
    throw new BadRequestException(
      `candidate ${row.id} is approved but its entity ${e.id} is rejected`,
    );
  }
  const held = e.status === 'pending' && e.heldAt !== undefined;
  if (held || e.status === 'committed' || e.status === 'merged') return;
  throw new ConflictException({
    error: 'subject_not_reviewable',
    message: `candidate ${row.id} needs entity ${e.id}, which is ${e.status}${e.status === 'pending' ? ' and not yet held' : ''}`,
    candidateIds: [row.id, e.id],
  });
}

/** What a reviewed commit will do, before it touches the graph. */
export interface ReviewPlan<R extends ReviewRow = ReviewRow> {
  approved: R[];
  rejected: R[];
  /** Entity rows pulled in because an approved fact or relation needs them. */
  autoIncluded: R[];
}

/**
 * Work out which held rows a decision approves and rejects.
 *
 * Inputs: the decision, the document's held rows, and every candidate row
 * of the document (for subject entities already decided earlier).
 * Output: the plan. Throws 409 when a listed id is not a held candidate
 * of this document (stale or unknown), and 400 when an id is both
 * approved and rejected or an approved fact needs an entity the same
 * decision rejects.
 */
export function planReview<R extends ReviewRow>(p: {
  decision: ReviewDecisionInput;
  held: R[];
  all: R[];
}): ReviewPlan<R> {
  const heldById = new Map(p.held.map((r) => [r.id, r]));
  const listed = [
    ...(p.decision.approve === 'all' ? [] : p.decision.approve),
    ...(p.decision.reject ?? []),
    ...(p.decision.corrections ?? []).map((c) => c.candidateId),
  ];
  const unknown = [...new Set(listed.filter((id) => !heldById.has(id)))];
  if (unknown.length > 0) {
    throw new ConflictException({
      error: 'stale_review',
      message: `not held candidates of this document (decided already, re-extracted, or unknown): ${unknown.join(', ')}`,
      candidateIds: unknown,
    });
  }
  const rejectIds = new Set(p.decision.reject ?? []);
  const approveIds =
    p.decision.approve === 'all'
      ? new Set(p.held.filter((r) => !rejectIds.has(r.id)).map((r) => r.id))
      : new Set(p.decision.approve);
  const both = [...approveIds].filter((id) => rejectIds.has(id));
  if (both.length > 0) {
    throw new BadRequestException(`approved and rejected at once: ${both.join(', ')}`);
  }
  const approved = p.held.filter((r) => approveIds.has(r.id));
  const entities = entityIndexOf(p.all);
  const autoIncluded = new Map<string, R>();
  for (const row of approved) {
    for (const e of subjectsOf(row, entities)) {
      // approve ∩ reject was refused above, so an approved subject is fine.
      if (approveIds.has(e.id)) continue;
      assertSubjectUsable(row, e, rejectIds);
      autoIncluded.set(e.id, e);
    }
  }
  return {
    approved,
    rejected: p.held.filter((r) => rejectIds.has(r.id)),
    autoIncluded: [...autoIncluded.values()],
  };
}
