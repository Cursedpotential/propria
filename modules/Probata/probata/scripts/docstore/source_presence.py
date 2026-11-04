"""Check current source eligibility at the connector's deletion boundary.

Inputs are the app's complete SourceSpecs and a stored canonical source path.
Outputs are read-only presence decisions; no cache outlives a deletion batch.
Use this for retention, not to choose a new corpus or change source identity.
"""
from __future__ import annotations

from pathlib import Path, PurePosixPath

from cdc_verify import _fold_non_bmp, _matches, decode_markdown
from source_registry import SourceSpec


class DeclaredSourcePresence:
    """Resolve a stored identity to a current, eligible nonblank source file.

    Ordinary paths require one direct read. Folded non-BMP names are not
    invertible, so only those paths require a matching-root filename walk.
    Ambiguous identities and I/O failures raise before any target mutation.
    """

    def __init__(self, sources: tuple[SourceSpec, ...]):
        self.sources = sources

    @staticmethod
    def _eligible_file(source: SourceSpec, path: Path) -> bool:
        try:
            resolved = path.resolve(strict=True)
        except FileNotFoundError:
            return False
        if not resolved.is_relative_to(source.root.resolve()):
            return False
        for item in (path, *path.parents):
            if item == source.root:
                break
            if item.is_symlink():
                return False
        if not path.is_file():
            return False
        relative = path.relative_to(source.root).as_posix()
        return _matches(relative, source)

    def __call__(self, source_path: str) -> bool:
        """Return current eligibility, raising on an ambiguous folded filename."""
        if not isinstance(source_path, str) or not source_path:
            return False
        candidates: list[Path] = []
        for source in self.sources:
            if not source_path.startswith(source.canonical_prefix):
                continue
            relative = source_path[len(source.canonical_prefix):]
            parts = PurePosixPath(relative)
            if not relative or parts.is_absolute() or '..' in parts.parts or '\\' in relative:
                continue
            # Unicode-name folding inserts colons; a literal colon may also
            # collide with a folded filename. Never guess which original wins.
            paths = source.root.rglob('*.md') if ':' in relative else (source.root / relative,)
            for path in paths:
                if not self._eligible_file(source, path):
                    continue
                canonical = _fold_non_bmp(source.canonical_prefix + path.relative_to(source.root).as_posix())
                if canonical == source_path:
                    candidates.append(path)
        if len(candidates) > 1:
            raise ValueError('Stored source path resolves to multiple current originals; re-plan before indexing')
        if not candidates:
            return False
        return bool(_fold_non_bmp(decode_markdown(candidates[0].read_bytes())).strip())
