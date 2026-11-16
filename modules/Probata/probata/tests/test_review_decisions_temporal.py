"""The review API's one Temporal client against a real Temporal dev server (temporalio's test environment).

Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S2)

Proves the SDK call shape, not the Go workflow: a stand-in workflow registered as ``PackageProcessWorkflow`` has a
``metadata_decision`` Update whose validator refuses a stale revision, and a ``pending_reviews`` query. Checked: an
applied Update returns the run's answer and run ID; a validator refusal becomes SendError("rejected"); the same
Update ID sent twice is applied once (Temporal's dedupe, which makes resends idempotent); an unknown run is
SendError("not_found"); a run with no worker polling becomes SendError("unavailable") within the bound.

The dev server is downloaded by temporalio into ``REVIEW_TEMPORAL_DOWNLOAD_DIR`` (default: the system temp dir);
when it cannot be started the module is skipped with the reason (``pytest -rs`` shows it).
"""

from __future__ import annotations

import os
import uuid
from datetime import timedelta

import pytest
from temporalio import workflow
from temporalio.exceptions import ApplicationError

from server.review.temporal_client import SendError, TemporalReviewClient

testing = pytest.importorskip("temporalio.testing")
worker_mod = pytest.importorskip("temporalio.worker")


@workflow.defn(name="PackageProcessWorkflow")
class StandInPackageRun:
    """A package run waiting at P1 for one file at revision 3 (stand-in for task S1's Go workflow)."""

    def __init__(self) -> None:
        """Wait at P1 revision 3 with nothing applied."""
        self.revision = 3
        self.applied: list[str] = []
        self.done = False

    @workflow.run
    async def run(self) -> list[str]:
        """Wait until ``finish``; return the decision IDs applied, in order."""
        await workflow.wait_condition(lambda: self.done)
        return self.applied

    @workflow.update(name="metadata_decision")
    async def metadata_decision(self, payload: dict) -> dict:
        """Apply one P1 decision: record it, move the revision on, answer how many were applied."""
        self.applied.append(payload["decision_id"])
        self.revision += 1
        return {"accepted": payload["decision_id"], "times_applied": len(self.applied)}

    @metadata_decision.validator
    def validate(self, payload: dict) -> None:
        """Refuse a decision whose revision is not the one waiting (ReviewStale, as S1's validator)."""
        if payload.get("revision") != self.revision:
            raise ApplicationError(f"stale revision {payload.get('revision')}, now {self.revision}", type="ReviewStale")

    @workflow.query(name="pending_reviews")
    def pending_reviews(self) -> dict:
        """List the one file waiting at P1 and its current revision."""
        return {"reviews": [{"file_key": "f1", "pause": "P1", "revision": self.revision}]}

    @workflow.signal
    def finish(self) -> None:
        """End the run."""
        self.done = True


@pytest.fixture
async def env():
    """Start a local Temporal dev server for one test, or skip with the reason."""
    try:
        environment = await testing.WorkflowEnvironment.start_local(
            download_dest_dir=os.environ.get("REVIEW_TEMPORAL_DOWNLOAD_DIR") or None,
            dev_server_log_level="error",
        )
    except Exception as exc:  # download or startup failure
        pytest.skip(f"Temporal dev server unavailable: {exc}")
    yield environment
    await environment.shutdown()


async def test_update_round_trip_rejection_dedupe_and_query(env):
    """Applied, deduped resend, stale refusal, query and unknown run, through the real client."""
    queue = "review-test-" + uuid.uuid4().hex[:8]
    wid = "package-process-test-" + uuid.uuid4().hex[:8]
    client = TemporalReviewClient(env={"REVIEW_UPDATE_TIMEOUT_SECONDS": "15"}, client=env.client)
    async with worker_mod.Worker(
        env.client,
        task_queue=queue,
        workflows=[StandInPackageRun],
        workflow_runner=worker_mod.UnsandboxedWorkflowRunner(),
    ):
        handle = await env.client.start_workflow(StandInPackageRun.run, id=wid, task_queue=queue)
        pending = await client.pending(wid)
        assert pending.pending == {"reviews": [{"file_key": "f1", "pause": "P1", "revision": 3}]}

        payload = {"decision_id": "dec_" + "a" * 32, "file_key": "f1", "revision": 3}
        result = await client.send_decision(wid, "metadata_decision", payload, payload["decision_id"])
        assert result.outcome == {"accepted": payload["decision_id"], "times_applied": 1}
        assert result.run_id == handle.result_run_id

        # The same Update ID again (a resend): Temporal returns the first outcome and the handler does not run again,
        # although the revision has moved on and a new decision with revision 3 would now be refused.
        again = await client.send_decision(wid, "metadata_decision", payload, payload["decision_id"])
        assert again.outcome == {"accepted": payload["decision_id"], "times_applied": 1}

        stale = {"decision_id": "dec_" + "b" * 32, "file_key": "f1", "revision": 3}
        with pytest.raises(SendError) as refused:
            await client.send_decision(wid, "metadata_decision", stale, stale["decision_id"])
        assert refused.value.kind == "rejected" and "stale revision 3" in refused.value.message

        listing = await client.pending_all(10)  # call shape only: the dev server's visibility may lag
        assert not listing.truncated and all(run.error is None for run in listing.runs)

        await handle.signal(StandInPackageRun.finish)
        assert await handle.result() == [payload["decision_id"]]

    with pytest.raises(SendError) as missing:
        await client.send_decision("package-process-nope", "metadata_decision", payload, "dec_" + "c" * 32)
    assert missing.value.kind == "not_found"


async def test_no_worker_polling_is_a_bounded_failed_send(env):
    """A run nobody serves: the Update gives up at the bound as ``unavailable``, never hangs."""
    wid = "package-process-idle-" + uuid.uuid4().hex[:8]
    await env.client.start_workflow(
        "PackageProcessWorkflow",
        id=wid,
        task_queue="nobody-polls-" + uuid.uuid4().hex[:8],
        execution_timeout=timedelta(minutes=5),
    )
    client = TemporalReviewClient(env={"REVIEW_UPDATE_TIMEOUT_SECONDS": "3"}, client=env.client)
    payload = {"decision_id": "dec_" + "d" * 32, "file_key": "f1", "revision": 3}
    with pytest.raises(SendError) as failed:
        await client.send_decision(wid, "metadata_decision", payload, payload["decision_id"])
    assert failed.value.kind == "unavailable"
