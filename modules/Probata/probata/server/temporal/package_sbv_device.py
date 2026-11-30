"""Write the P1-approved device and its holder into analysis/main before an SBV selection is stored.

Byline: Claude Code · Opus 5.5 · 2026-11-30 (Stele TASK-21).

The device is ``device:<P1 device_id>``; its ``line`` is the existing phone identifier (``fn::sbr_identifier``) of the
first device-side number. The holder is the one person that identifier ``identifies`` (the loaded registry aliases),
resolved by number, never by name. ``holder_of`` has a fixed ID ``[person, device]`` so a retry writes nothing new.
The step fails loudly when the aliases are missing or name more than one person.
"""

from __future__ import annotations

from typing import Any

from temporalio.exceptions import ApplicationError

_WRITE = """
BEGIN TRANSACTION;
LET $line = fn::sbr_identifier($line_value);
LET $people = array::distinct(SELECT VALUE out FROM identifies WHERE in = $line);
IF (SELECT VALUE id FROM ONLY $line) = NONE {
    THROW 'The device line is not in the loaded aliases; run scripts/identity_registry_to_surreal.py first';
};
IF array::len($people) != 1 {
    THROW 'The device line must identify exactly one person in the loaded aliases';
};
LET $device = type::record('device', $device_id);
UPSERT $device MERGE {kind: 'phone', native_key: $device_id, line: $line, third_party_device: $third_party};
INSERT RELATION INTO holder_of {
    id: [$people[0], $device], in: $people[0], out: $device, basis: $basis
} ON DUPLICATE KEY UPDATE basis = $input.basis;
COMMIT TRANSACTION;
RETURN {device: $device, line: $line, holder: $people[0]};
"""


async def package_sbv_device_record_activity(argument: dict[str, Any]) -> dict[str, Any]:
    """Create or confirm ``device:<device_id>`` and its ``holder_of`` edge from one stored SBV selection."""
    from server.temporal.package_selected_messages import analysis_query, open_analysis

    device_id = argument.get("device_id")
    payload = argument.get("payload")
    own_lines = payload.get("own_lines") if isinstance(payload, dict) else None
    if (
        not isinstance(device_id, str)
        or not device_id
        or not isinstance(own_lines, list)
        or not own_lines
        or not isinstance(own_lines[0], str)
    ):
        raise ApplicationError("Invalid SBV device input", non_retryable=True)
    async with open_analysis() as db:
        result = await analysis_query(
            db,
            _WRITE,
            {
                "device_id": device_id,
                "line_value": own_lines[0],
                "third_party": bool(payload.get("third_party_device", False)),
                "basis": f"P1 device_id {device_id}, approved for Matt; holder by line {own_lines[0]}",
            },
        )
    last = result[-1] if isinstance(result, list) and result else result
    return {"device_id": device_id, "line": str(own_lines[0]), "result": str(last)[:500]}
