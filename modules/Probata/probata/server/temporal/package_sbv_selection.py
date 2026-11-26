"""Persist one owner-approved SBV conversation selection in analysis/main."""

from __future__ import annotations

from typing import Any

from temporalio.exceptions import ApplicationError

_STORE = """
BEGIN TRANSACTION;
LET $prior = (SELECT * FROM ONLY review_decision WHERE request_key = $request_key LIMIT 1);
LET $device = type::record('device', $device_id);
LET $known = (SELECT VALUE line.normalized_value FROM ONLY $device);
IF $known = NONE OR $known NOTINSIDE $payload.own_lines {
    THROW 'The SBV device-side numbers do not include the approved line';
};
LET $target = type::record('thread', [$device, 'sms', $anchor.conversation]);
IF $prior != NONE {
    IF $prior.target != $target OR $prior.target_field != 'selection'
        OR $prior.surface != 'sbv_preview' OR $prior.verdict != $verdict
        OR $prior.anchor != $anchor OR $prior.decided_value.v != $payload {
        THROW 'This request key already names a different SBV selection';
    };
} ELSE {
    LET $at = time::now();
    CREATE type::record('review_decision', [$target, 'selection', $at]) SET
        target = $target, target_field = 'selection', verdict = $verdict,
        decided_value = {v: $payload}, anchor = $anchor, surface = 'sbv_preview',
        request_key = $request_key, decided_by = 'matt', decided_at = $at;
};
COMMIT TRANSACTION;
"""


async def package_store_sbv_selection_activity(argument: dict[str, Any]) -> dict[str, str]:
    """Store exact selection pins supplied by the authorized Workbench review handler."""
    from server.temporal.package_selected_messages import analysis_query, open_analysis

    anchor, payload = argument.get("anchor"), argument.get("payload")
    request_key, device_id = argument.get("request_key"), argument.get("device_id")
    verdict = argument.get("verdict")
    if (
        not isinstance(anchor, dict)
        or not isinstance(payload, dict)
        or verdict not in {"select", "noise"}
        or not isinstance(request_key, str)
        or not request_key.startswith("sbv-selection:")
        or not isinstance(device_id, str)
        or not device_id
    ):
        raise ApplicationError("Invalid stored SBV selection input", non_retryable=True)
    async with open_analysis() as db:
        await analysis_query(
            db,
            _STORE,
            {"anchor": anchor, "payload": payload, "request_key": request_key, "device_id": device_id, "verdict": verdict},
        )
    return {"request_key": request_key, "verdict": verdict}
