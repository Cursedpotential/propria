"""Unknown files are cataloged, never force-classified.

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; ``docs/OWNER-RULES.md``).
> A detector reads a file, fingerprints it, says what it is and recommends a package, then stops. It never splits
> a file, never extracts members, never stores normalized messages, parsed text or chunks. One source file or one
> export is one package.

> _Byline: rule text and docstrings, Claude Code · Opus 5.5 · 2026-11-16 (task S5)._
"""
from .base import RULE


class UnknownDetector:
    name='unknown'
    version='1.0.0'
    capabilities={'kinds':[],'confidence':'needs_review','auto_rules':False,'rule':RULE}

    def detect(self,container,reader):
        """Recommend nothing for files no detector recognizes; report how many there are for review.

        HARD RULE (Matt, 2026-11-16; ``docs/OWNER-RULES.md``): detect, fingerprint, recommend, stop. No split, no
        extraction, no stored messages, parsed text or chunks; one export is one package.

        Inputs: the candidate container and a reader (unused). Output: ([], [one ``unclassified_source`` finding
        with the file count]). Reads nothing; writes nothing.
        """
        return [],[{'code':'unclassified_source','container_id':container.id,'count':len(container.members)}]
