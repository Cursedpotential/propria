"""The processing queue's schedule service (server/studio/queue.py).

Byline: Claude Code · Opus 5.5 · 2026-11-20 (task queuebuild). No Temporal server here (as test_studio_detection.py):
this checks the service's own contract: the schedule is created switched off, every 15 minutes with overlap SKIP, it
names the Go workflow, and every call needs Temporal configured. The names are checked against the Go constants by
modules/engine/agent/queue_test.go.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, HTTPException

from server.studio.queue import (
    EVERY,
    SCHEDULE_ID,
    WORKFLOW,
    WORKFLOW_ID_PREFIX,
    QueueScheduleService,
    queue_workflow_id,
    register_queue_schedule,
)


def test_the_schedule_is_created_off_every_15_minutes_and_never_overlaps() -> None:
    from temporalio.client import ScheduleOverlapPolicy

    schedule = QueueScheduleService({"PROPRIA_WORKSPACE_WORKFLOW_QUEUE": "proffer-v1"}).schedule()
    assert schedule.state.paused is True
    assert schedule.spec.intervals[0].every == EVERY and EVERY.total_seconds() == 900
    assert schedule.policy.overlap == ScheduleOverlapPolicy.SKIP
    assert schedule.action.workflow == WORKFLOW and schedule.action.id == WORKFLOW_ID_PREFIX
    assert schedule.action.task_queue == "proffer-v1" and SCHEDULE_ID == "agent-processing-queue"


@pytest.mark.parametrize("call", ["ensure", "status", "enable", "disable", "run_now"])
def test_without_temporal_configured_every_call_answers_503_naming_the_setting(call: str) -> None:
    service = QueueScheduleService({})
    with pytest.raises(HTTPException) as refused:
        getattr(service, call)(*(["matt-uid"] if call in ("enable", "disable", "run_now") else []))
    assert refused.value.status_code == 503 and "TEMPORAL_ADDRESS" in refused.value.detail


def test_registration_puts_the_service_on_the_kit_app() -> None:
    app = FastAPI()
    service = register_queue_schedule(app, {"TEMPORAL_ADDRESS": "x"})
    assert app.state.processing_queue_schedule is service
    assert app.state.processing_queue_workflow_id is queue_workflow_id


def test_queue_link_preserves_the_exact_database_timestamp() -> None:
    package_process = pytest.importorskip("casebible_index.investigation.package_process")

    mark = "2026-11-21T05:01:02.012345678Z"
    assert queue_workflow_id("pkg-a", mark) == package_process.workflow_id("pkg-a", "processing-queue:" + mark)
    assert queue_workflow_id("pkg-a", mark) != queue_workflow_id("pkg-a", "2026-11-21T05:01:02.012Z")
