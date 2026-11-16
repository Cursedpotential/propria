/**
 * Hold-for-review switch (Propria B3; owner E4, 2026-11-16: ingest closed
 * until review exists). Byline: Claude Code · Opus 5.5 · 2026-11-16.
 *
 * With CANDIDATE_HOLD_FOR_REVIEW on, nothing an extractor proposes reaches
 * the graph on its own: the commit step (CandidateCommitService) leaves a
 * document's candidates pending and stamps them held, and the only way
 * they become facts is the reviewed commit (POST /v1/documents/:id/review,
 * brain:admin). The direct writers that never stage candidates — the
 * IngestService facade behind POST /v1/ingest/fact|mention|link, the MCP
 * record_fact / link_entities tools, the source doors' turns, the admin
 * scenarios and POST /v1/admin/maintenance/derive — are refused while it
 * is on, because they would put facts in the graph that nobody reviewed.
 * Background passes that write derived facts on their own (compaction
 * promotion, the insight composer, dreams, the window deriver's job path)
 * are NOT gated here; in Propria they run only when the job workers run,
 * and the launcher keeps the workers paused.
 *
 * Off by default in code, so upstream behaviour and its specs are
 * unchanged; the Propria launcher (deploy/docker/tool-runtime/brain_start.py)
 * forces it on. Read at call time, so an operator flip takes effect on the
 * next commit without a restart.
 */
import { ConflictException } from '@nestjs/common';
import { envFlagEnabled } from '../common/env-validation';

/**
 * Whether the commit step must hold candidates for review.
 *
 * Inputs: the CANDIDATE_HOLD_FOR_REVIEW environment variable (1/true/yes/on).
 * Output: true when holding is on. No side effects.
 */
export function holdForReviewEnabled(): boolean {
  return envFlagEnabled(process.env.CANDIDATE_HOLD_FOR_REVIEW);
}

/** The direct writers the hold closes, named in the refusal. */
export type DirectWritePath = 'fact' | 'mention' | 'link' | 'derive';

/**
 * Refuse a write that would bypass the candidate layer while holding is on.
 *
 * Inputs: which direct path is asking. Output: none when holding is off.
 * Side effect: throws 409 `held_for_review`, naming the reviewed route,
 * when holding is on. The reviewed commit never calls this — it writes
 * through CommitWriterService, not through the ingest facade.
 */
export function assertDirectWritesOpen(path: DirectWritePath): void {
  if (!holdForReviewEnabled()) return;
  throw new ConflictException({
    error: 'held_for_review',
    message:
      `Direct ${path} writes are closed while CANDIDATE_HOLD_FOR_REVIEW is on: ` +
      'facts reach the graph only through a reviewed commit ' +
      '(POST /v1/documents/:id/review). Submit the text as a document instead.',
  });
}
