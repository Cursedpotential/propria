"""Declare import-light reference payloads shared by Go and Python execution.

Inputs/outputs: source pins, operation identity and exact unit IDs. Effects: none.
Choose for Activity registration without loading file readers or extractor code.
"""

from dataclasses import dataclass, field


@dataclass
class RetainedSourceRef:
    """Pin a materialized portable closure without carrying source content.

    Inputs/outputs: root-relative locator and trusted manifest identity. Effects:
    none. Choose instead of normalized generation IDs for retained AI sources.
    This is an optional post-storage extraction pin, never an intake/search gate.
    """

    closure: str = ""
    master_id: str = ""
    generation: int = 0
    manifest_sha256: str = ""
    manifest_bytes: int = 0


@dataclass
class RetainedPageRequest:
    """Select exact units for one independently retryable tool invocation.

    Inputs/outputs: stable request ID, source pin, selector and bounded unit IDs.
    Effects: none. Choose for direct, Temporal and n8n reference-only boundaries.
    """

    request_id: str = ""
    source: RetainedSourceRef = field(default_factory=RetainedSourceRef)
    extractor: str = "semantica"
    unit_ids: list[str] = field(default_factory=list)
    operating_mode: str = ""
