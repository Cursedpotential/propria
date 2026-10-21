"""Preserve structured-only tool results in the pinned ContextForge 1.0.4 transport.

Inputs: exact upstream transport source. Output: the same source with two guards
corrected. Effects: build-time replacement only; no runtime state or auth changes.
Byline: Codex, GPT-6, 2026-10-21.
"""
import hashlib
from pathlib import Path
import sys

SOURCE_SHA256 = 'd18a9b1f57ae1920b8903181e5ff7caf4925da372bae33cb02d48b78d52b64e3'


def patch_source(source: str) -> str:
    """Check the exact upstream bytes and preserve structured results, including empty objects."""
    if hashlib.sha256(source.encode()).hexdigest() != SOURCE_SHA256:
        raise ValueError('ContextForge transport differs from reviewed 1.0.4 source')
    old = '            if not result or not result.content:\n'
    if source.count(old) != 1:
        raise ValueError('Expected one normal result guard')
    source = source.replace(old, '            if result is None:\n', 1)
    # Patch only the normal invocation return, leaving affinity handling intact.
    old = '            if structured:\n                return (unstructured, structured)\n'
    if source.count(old) != 1:
        raise ValueError('Expected one normal structured return guard')
    return source.replace(old, '            if structured is not None:\n                return (unstructured, structured)\n', 1)


def main() -> None:
    """Apply the reviewed patch to the supplied image file; reject a different upstream version."""
    path = Path(sys.argv[1])
    path.write_text(patch_source(path.read_text()))


if __name__ == '__main__':
    main()
