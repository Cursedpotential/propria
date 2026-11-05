"""Unity catalog integration seam for the existing detector/reassembly path."""
from .contracts import SourceScope


def discover_from_unity(scope: SourceScope) -> dict:
    """Read scoped inventory and call existing detector code.

    Input: authorized root and relative scope. Output: existing DiscoveryReport shape.
    Intended effects: catalog/source reads and a separately journaled discovery result.
    Choose for Unity-backed discovery after B1, not for normalization or relocation.
    """
    # TODO(codex) [B1]: adapt CatalogIndex callers, paged coverage, and exact-version opener.
    # Reuse propria_containerkit.reassembly.reassemble and DetectorDraft; do not copy detectors.
    raise NotImplementedError("B1: Unity reader and real detector invocation are not wired")
