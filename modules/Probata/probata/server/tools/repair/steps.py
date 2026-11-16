"""The repair tools as child steps of the Go worker: one step per ``repair.*`` tool, the tool's own code unchanged.

Byline: Claude Code · Opus 5.5 · 2026-11-16 (task steps). Matt, 2026-11-16 10:33: "Make sure that all of the repair
tools are available and callable as Activities"; 09:32-09:33: one engine, Go wraps the Python processes; 10:44: each
capability built once. Plan: docs/planning/intermediate-intelligence-20261113/REPAIR-TOOLS-INVENTORY.md.

The Go worker (engine/repairsteps) runs ``python -m server.pystep <tool id>`` as a memory-capped child for each call.
Each function here looks the tool up in the platform tool registry (``server.tools.registry``, the same registry the
tool-runtime facade serves at ``POST /tools/{id}/run``) and calls it with the payload, so the step and the facade run
the same function. For a tool that takes a source file, the Go side resolves the locator, materializes a verified
scratch copy and passes its ``path`` (toolgateway.Gateway, in process; no HTTP hop).

Write guard (NOTHING MOVES, Matt 2026-11-16 11:22): a tool whose registry ``side_effect`` is not ``read_only``
(repair.write-derived, repair.pdf-derived, repair.flag-damaged, repair.quarantine-copy) is refused with
``RepairWriteDisabled`` unless ``REPAIR_STEP_WRITES_ENABLED=on`` reaches the child. It is unset on the worker; the
tools' own ``_execution_mode="manual"`` / ``approved=true`` check still applies after it.

Errors, as the facade answered them: a missing source (its 404) is ``RepairSourceMissing``, a contract refusal (its
422, ValueError or KeyError) ``RepairToolRejected``, a missing approval ``RepairNotApproved``; all final. Anything
else is retried under its exception class name.
"""

from __future__ import annotations

import os
from typing import Any

WRITES_ENABLED_ENV = "REPAIR_STEP_WRITES_ENABLED"
# repair.preview's event list is unbounded; a step answer is capped at 4 MiB and a Temporal payload at 2 MiB, so the
# step keeps the first events and reports how many there were (the report and samples are already bounded).
MAX_EVENTS = 500

TOOL_IDS = (
    "repair.capabilities",
    "repair.detect",
    "repair.preview",
    "repair.write-derived",
    "repair.pdf-inspect",
    "repair.pdf-derived",
    "repair.flag-damaged",
    "repair.quarantine-plan",
    "repair.quarantine-copy",
    "repair.audit-verify",
    "repair.json-repair",
)


def _error(message: str, kind: str) -> Exception:
    """A final Temporal ApplicationError the step runner passes to Go with its type."""
    from temporalio.exceptions import ApplicationError

    return ApplicationError(message, type=kind, non_retryable=True)


def run_tool(tool_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Run one registered repair tool on its payload, with the write guard and the facade's error classes.

    Inputs: the tool id (one of TOOL_IDS) and the tool's payload (``path`` is the Go side's verified scratch copy for
    a source tool). Output: the tool's answer (repair.preview's ``events`` bounded, see MAX_EVENTS). Effects: those
    of the tool; a writing tool is refused unless REPAIR_STEP_WRITES_ENABLED=on.
    """
    import server.tools.repair.json_repair_text  # registers repair.json-repair
    import server.tools.repair.tools  # noqa: F401 - registers the other repair.* tools
    from server.tools.registry import registry

    if tool_id not in TOOL_IDS:
        raise _error(f"{tool_id} is not a repair step", "RepairToolRejected")
    tool = registry.get(tool_id)
    if getattr(tool, "side_effect", "read_only") != "read_only" and os.environ.get(WRITES_ENABLED_ENV) != "on":
        raise _error(
            f"{tool_id} writes ({tool.side_effect}); repair writes are off on this worker until Matt says "
            f"(set {WRITES_ENABLED_ENV}=on)",
            "RepairWriteDisabled",
        )
    try:
        out = tool.run(payload)
    except FileNotFoundError as exc:
        raise _error(f"source file not found: {exc}", "RepairSourceMissing") from None
    except PermissionError as exc:
        raise _error(str(exc), "RepairNotApproved") from None
    except (ValueError, KeyError) as exc:
        raise _error(f"{tool_id} refused the input: {exc}", "RepairToolRejected") from None
    if tool_id == "repair.preview" and isinstance(out.get("events"), list) and len(out["events"]) > MAX_EVENTS:
        out = {**out, "events_total": len(out["events"]), "events": out["events"][:MAX_EVENTS]}
    return out


def _step(tool_id: str):
    """Build the step function for one tool id (pystep calls it with the decoded JSON request)."""

    def step(payload: dict[str, Any]) -> dict[str, Any]:
        return run_tool(tool_id, payload)

    step.__name__ = step_attribute(tool_id)
    step.__doc__ = f"Run the {tool_id} repair tool as a child step of the Go worker (see run_tool)."
    return step


def step_attribute(tool_id: str) -> str:
    """The module attribute that holds a tool's step function: ``repair.write-derived`` -> ``write_derived``. Pure."""
    return tool_id.removeprefix("repair.").replace("-", "_")


capabilities = _step("repair.capabilities")
detect = _step("repair.detect")
preview = _step("repair.preview")
write_derived = _step("repair.write-derived")
pdf_inspect = _step("repair.pdf-inspect")
pdf_derived = _step("repair.pdf-derived")
flag_damaged = _step("repair.flag-damaged")
quarantine_plan = _step("repair.quarantine-plan")
quarantine_copy = _step("repair.quarantine-copy")
audit_verify = _step("repair.audit-verify")
json_repair = _step("repair.json-repair")
