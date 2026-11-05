"""Intake (casebible_index) routes served by the Platform API (one Probata backend, plan D7, phase CP step 3).

Byline: Claude Code · Opus 5.5 · 2026-11-04.
"""

from server.intake.mount import INTAKE_OPEN_PREFIXES, register_intake

__all__ = ["INTAKE_OPEN_PREFIXES", "register_intake"]
