/**
 * Another writer recorded this review decision's reviewer rows first:
 * 0177's candidate_review_decision_candidate unique index refused this
 * one's INSERT, so none of its rows landed. The reviewed commit answers
 * `replayed` when the other writer finished, else a retryable 409.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix).
 */
export class DecisionRecordedElsewhere extends Error {
  constructor(readonly decisionId: string) {
    super(`review decision ${decisionId} was recorded by another writer`);
    this.name = 'DecisionRecordedElsewhere';
  }
}
