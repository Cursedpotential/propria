-- Container Studio workspace store: Matt's processing queue mark on an adopted package (DDL PROPOSAL).
-- _Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild; Matt 2026-11-20 16:42-16:43, option A: "the queue
-- mark is a field on the adopted package record, set only by his action")_
--
-- Target: surreal-analysis (SurrealDB 4.0.1), namespace container_studio, database workspace, table `package` (the
-- adopted-package documents; workspace.DOCUMENT_DDL). A candidate lives only in cs_package and has no `package`
-- document, so it can never carry the mark.
--
-- NOT APPLIED. Not run by any commit, deploy or connect: SurrealWorkspace.connect() does not run these statements
-- (processing_queue.QUEUE_DDL is a separate tuple on purpose). It goes to the Surreal adviser and Matt first. Until it
-- is applied the queue routes answer 503 queue_not_defined and the engine's queue read answers an empty queue.
--
-- Clearing (Matt 2026-11-20 23:40, "Yes, automatically"): when a queued package's run COMPLETES, the engine's queue
-- loop clears the mark through MembershipStore.clear_finished_from_queue, the system's only write to it. It needs two
-- more fields, defined below: processing_cleared_by_run (the run's workflow ID) and processing_cleared_at. A failed or
-- cancelled run keeps the mark. The clear is guarded on the queue time, so a mark Matt set again later is left alone,
-- and it writes a cs_audit row with actor system:<workflow ID>.
-- Last closed run (technical default, coordinator 2026-11-21): every closed run of a queued package (completed,
-- completed_with_issues, failed, cancelled, or a Temporal close) is recorded on the mark as processing_last_run_id,
-- processing_last_status and processing_last_closed_at (same queue-time guard, cs_audit row), so the loop never starts
-- that package again for the same queue time even after Temporal's 30-day history retention forgets the run.
--
-- Column order: identifiers first (who queued it, its place), then the time.
-- The three fields are all set or all NONE (set by MembershipStore.queue_for_processing, cleared by
-- unqueue_from_processing; both need Matt's identity at the route). They are not in documents.PACKAGE_FIELDS, so a
-- membership commit, rename or rescan never clears them; releasing a package deletes its document and the mark.
--
-- Proven on the embedded engine the SDK pin ships (SurrealDB 3.2.4, tests/test_processing_queue.py): the asserts
-- refuse a one-field partial mark and a cleared field of a set mark, and accept setting or clearing all three. Every
-- ASSERT passes NONE explicitly ($value = NONE OR ...), so clearing works whether or not an engine runs an ASSERT on
-- NONE (Surreal adviser review, 2026-11-21). Step 1 rehearsed on surreal-analysis 4.0.1 inside a cancelled
-- transaction, 2026-11-21 (see the queuebuild report).
--
-- Rehearse first: run steps 1-2 inside BEGIN TRANSACTION ... CANCEL TRANSACTION and read the results.

-- Step 0 (read-only): the table exists and holds no field of these names yet.
INFO FOR TABLE package;

-- Step 1 (DDL). Same text as processing_queue.QUEUE_DDL. Each field that is set asserts the other two are set too;
-- every ASSERT passes NONE explicitly, so clearing all three together passes.
DEFINE FIELD OVERWRITE processing_queued_by ON package TYPE option<string>
    ASSERT $value = NONE OR (string::len($value) > 0 AND $this.processing_queue_order != NONE AND $this.processing_queued_at != NONE);
DEFINE FIELD OVERWRITE processing_queue_order ON package TYPE option<int>
    ASSERT $value = NONE OR ($value >= 1 AND $this.processing_queued_by != NONE AND $this.processing_queued_at != NONE);
DEFINE FIELD OVERWRITE processing_queued_at ON package TYPE option<datetime>
    ASSERT $value = NONE OR ($this.processing_queued_by != NONE AND $this.processing_queue_order != NONE);
DEFINE FIELD OVERWRITE processing_cleared_by_run ON package TYPE option<string>
    ASSERT $value = NONE OR string::starts_with($value, 'package-process-');
DEFINE FIELD OVERWRITE processing_cleared_at ON package TYPE option<datetime>;
DEFINE FIELD OVERWRITE processing_last_run_id ON package TYPE option<string>
    ASSERT $value = NONE OR string::starts_with($value, 'package-process-');
DEFINE FIELD OVERWRITE processing_last_status ON package TYPE option<string> ASSERT $value = NONE OR string::len($value) > 0;
DEFINE FIELD OVERWRITE processing_last_closed_at ON package TYPE option<datetime>;
DEFINE INDEX IF NOT EXISTS package_processing_queue ON package FIELDS processing_queue_order;

-- Step 2 (read-only readback): the three fields and the index are defined; no package is queued yet.
INFO FOR TABLE package;
SELECT count() AS queued FROM package WHERE processing_queued_at != NONE GROUP ALL;
