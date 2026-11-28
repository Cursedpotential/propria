# Byline: Claude Code · Sonnet (agent) · 2026-07-20 (custody_tier added — C2 gate controls)
# Byline: Codex · GPT-5 · 2026-08-13 (review action request)
# Byline: Codex · GPT-5 · 2026-08-18 (conversation source-boundary intake)
"""Request types for Workbench run review."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class RunReviewActionRequest(BaseModel):
    """Append a human decision without replacing the recorded outcome."""

    model_config = ConfigDict(extra="forbid")

    action_type: Literal["acknowledge", "approve", "override"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    stage_seq: int | None = Field(default=None, ge=1)
    replacement: dict | None = None
