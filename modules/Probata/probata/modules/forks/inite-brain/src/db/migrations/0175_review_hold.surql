-- 0175_review_hold — hold-for-review (Propria B3, owner E4 2026-11-16).
-- Byline: Claude Code · Opus 5.5 · 2026-11-16.
--
-- Under CANDIDATE_HOLD_FOR_REVIEW (off in code, forced on by the Propria
-- launcher) the commit step stops before the graph: a document's pending
-- candidates stay status 'pending' and are stamped `heldAt`, and only the
-- reviewed commit (POST /v1/documents/:id/review) writes them. Additive
-- only; every field is option<…> so rows written before 0175 stay valid.
--
--   * candidate.heldAt   — when the commit step held the row. Held rows are
--     skipped by the sweeper's pending-TTL expiry and by the re-commit
--     reconciler (findDocsNeedingCommit), so review never times out and a
--     held document is not re-enqueued every night.
--   * candidate.span     — where the candidate sits in the stored (trimmed,
--     normalized) document text: { docId, chunkSeq, charStart, charEnd
--     (UTF-16), cpStart, cpEnd (code points), exact, matched }. exact=false
--     means only the chunk could be named (chunk locator).
--   * candidate.matchKey — sha256 of document + kind + target identity +
--     span, computed from the payload as extracted. A re-extraction of the
--     same target yields the same key, which is how a reviewer's correction
--     finds the new row after a reindex or relearn.
--   * candidate.review   — the review overlay on the row (re-applied
--     correction id, prior verdict, decision that settled it).
--   * source_document.objectMeta — the caller's typed object metadata
--     (record locator, container, package, source party, three clocks…),
--     validated in document-object-meta.ts. Kept apart from `meta`, which
--     is ABAC vocabulary projected onto fact source.meta.
--   * source_document.reviewHold — { heldAt, held } while candidates wait.
--   * candidate_review   — one row per reviewed candidate per decision: the
--     verdict, the reviewer's corrections, who decided. Keyed by matchKey,
--     never by candidate id (re-extraction recreates candidate rows), so
--     corrections survive reindex and relearn. Erased with its document by
--     the forget cascades (document-purge.util, entity-forget).
DEFINE FIELD IF NOT EXISTS heldAt   ON candidate TYPE option<datetime>;
DEFINE FIELD IF NOT EXISTS span     ON candidate TYPE option<object> FLEXIBLE;
DEFINE FIELD IF NOT EXISTS matchKey ON candidate TYPE option<string>;
DEFINE FIELD IF NOT EXISTS review   ON candidate TYPE option<object> FLEXIBLE;

DEFINE FIELD IF NOT EXISTS objectMeta ON source_document TYPE option<object> FLEXIBLE;
DEFINE FIELD IF NOT EXISTS reviewHold ON source_document TYPE option<object> FLEXIBLE;

DEFINE TABLE IF NOT EXISTS candidate_review SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS docId       ON candidate_review TYPE record<source_document>;
DEFINE FIELD IF NOT EXISTS candidateId ON candidate_review TYPE string;
DEFINE FIELD IF NOT EXISTS kind        ON candidate_review TYPE string;
DEFINE FIELD IF NOT EXISTS matchKey    ON candidate_review TYPE string;
DEFINE FIELD IF NOT EXISTS verdict     ON candidate_review TYPE string
  ASSERT $value INSIDE ['approved', 'rejected', 'corrected'];
DEFINE FIELD IF NOT EXISTS corrections ON candidate_review TYPE option<object> FLEXIBLE;
DEFINE FIELD IF NOT EXISTS decisionId  ON candidate_review TYPE string;
DEFINE FIELD IF NOT EXISTS decidedBy   ON candidate_review TYPE object FLEXIBLE;
DEFINE FIELD IF NOT EXISTS note        ON candidate_review TYPE option<string>;
DEFINE FIELD IF NOT EXISTS createdAt   ON candidate_review TYPE datetime DEFAULT time::now();

DEFINE INDEX IF NOT EXISTS candidate_review_match_idx ON candidate_review FIELDS docId, matchKey;
DEFINE INDEX IF NOT EXISTS candidate_review_decision_idx ON candidate_review FIELDS docId, decisionId;
-- Deliberately NO new index on candidate or source_document: held reads
-- ride candidate_doc_idx (docId, status), and a new compound index there
-- could change how the sweeper's existing UPDATE … WHERE is planned (the
-- 3.2.4 compound-index trap, document-purge.util.ts). candidate_review is
-- only ever SELECTed by these indexes and deleted by explicit ids.
