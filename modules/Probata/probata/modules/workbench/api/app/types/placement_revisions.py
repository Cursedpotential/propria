"""Preserve exact placement revisions at the browser JSON boundary.

Inputs: known placement DTO fields. Outputs: decimal strings to browsers and exact
integers to Go. Effects: none; unrelated source/provider metadata is never traversed.
"""

import re
from copy import deepcopy


def revision_input(value: object) -> int:
    """Decode canonical positive int64 text or a safe legacy JSON integer.

    Inputs: browser revision field. Output: exact integer for the existing Go DTO.
    Effects: none; defaults, positive bounds and optional nulls belong to each model.
    """
    if type(value) is int and 0 <= value <= 2**53 - 1:
        return value
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,18}", value):
        parsed = int(value)
        if parsed <= 2**63 - 1:
            return parsed
    raise ValueError("revision must be canonical int64 text or a safe legacy integer")


def placement_browser_record(path: str, record: dict) -> dict:
    """Serialize only the revision positions defined by the selected placement route.

    Inputs: engine route and exact Python JSON record. Output: copied browser DTO.
    Effects: none; source bytes, provider metadata, IDs and unrelated revision keys remain unchanged.
    """
    out = deepcopy(record)

    def fields(node, names):
        if not isinstance(node, dict):
            raise ValueError("invalid placement record")  # noqa: TRY004 -- normalized upstream payload error
        for name in names:
            if name in node:
                value = node[name]
                if type(value) is not int or not 0 <= value <= 2**63 - 1:
                    raise ValueError("invalid engine revision")
                node[name] = str(value)

    if path == "/units" or path.startswith("/units/"):
        fields(out, ("revision", "member_revision"))
    elif path == "/plans" or path.startswith("/operations/"):
        fields(out, ("revision",))
        plan = out.get("plan", {})
        fields(plan.get("unit", {}), ("revision", "member_revision"))
        fields(plan.get("request", {}), ("member_revision", "expected_revision"))
    elif path.startswith("/receipts/"):
        fields(out, ("member_revision",))
    elif path == "/admission":
        fields(out.get("receipt", {}), ("member_revision",))
    else:
        raise ValueError("unknown placement response route")
    return out
