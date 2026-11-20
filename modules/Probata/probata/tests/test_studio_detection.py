"""Container Studio detections started from the Platform API as Go workflows (server/studio/detection.py).

Byline: Claude Code · Opus 5.5 · 2026-11-20 (task smsflow). No Temporal server here: the workflow is tested in
``modules/engine/studioproposal`` with Temporal's test environment, and the kit route's use of the service in
Container Studio's ``tests/test_sms_sets.py``. This checks the service's own contract: one ID per folder, a refusal
named when Temporal is not configured, and reads only of its own runs.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI, HTTPException

from server.studio.detection import SMS_PREFIX, DetectionWorkflowService, register_detection_workflow, sms_workflow_id


def test_one_folder_has_one_workflow_id() -> None:
    first = sms_workflow_id("vault-v1", "Evidence/SMS")
    assert first == sms_workflow_id("vault-v1", "Evidence/SMS") and first.startswith(SMS_PREFIX)
    assert first != sms_workflow_id("vault-v1", "Evidence/SMS2")
    assert first != sms_workflow_id("casevault", "Evidence/SMS")


def test_without_temporal_configured_the_start_answers_503_naming_the_setting() -> None:
    service = DetectionWorkflowService({})
    with pytest.raises(HTTPException) as refused:
        service.start_sms("vault-v1", "Evidence/SMS")
    assert refused.value.status_code == 503 and "TEMPORAL_ADDRESS" in refused.value.detail


def test_the_read_refuses_a_workflow_it_does_not_start() -> None:
    service = DetectionWorkflowService({})
    with pytest.raises(HTTPException) as refused:
        service.status("package-process-abc")
    assert refused.value.status_code == 400


def test_registration_puts_the_service_on_the_kit_app() -> None:
    app = FastAPI()
    service = register_detection_workflow(app, {"TEMPORAL_ADDRESS": "x"})
    assert app.state.detection_workflow is service


def test_one_rescan_request_has_one_workflow_id_and_needs_temporal() -> None:
    from server.studio.detection import RESCAN_PREFIX, rescan_workflow_id

    first = rescan_workflow_id(False, ["ctr_b", "ctr_a"], True)
    assert first.startswith(RESCAN_PREFIX) and first == rescan_workflow_id(False, ["ctr_a", "ctr_b"], True)
    assert first != rescan_workflow_id(True, ["ctr_a", "ctr_b"], True)
    with pytest.raises(HTTPException) as refused:
        DetectionWorkflowService({}).start_rescan(False, [], True)
    assert refused.value.status_code == 503
