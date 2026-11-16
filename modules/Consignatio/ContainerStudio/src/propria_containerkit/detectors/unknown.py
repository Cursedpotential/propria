"""Unknown files are cataloged, never force-classified.

> **HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``).** 1. **Never split a file**: one file is never cut
> into several packages or turned into many files. 2. **Dependent files stay with their file**: a package is a file
> plus the files and folders that depend on it. A detector reads names and headers, recommends candidates and stops;
> Matt reshapes them at approval.

> _Byline: rule text and docstrings, Claude Code · Opus 5.5 · 2026-11-16 (S5; two hard rules, S5b)._
"""
from .base import RULE


class UnknownDetector:
    name='unknown'
    version='1.0.0'
    capabilities={'kinds':[],'confidence':'needs_review','auto_rules':False,'rule':RULE}

    def detect(self,container,reader):
        """Recommend nothing for files no detector recognizes; report how many there are for review.

        HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): never split a file; dependent files stay with
        their file. Candidates only: Matt reshapes them at approval.

        Inputs: the candidate container and a reader (unused). Output: ([], [one ``unclassified_source`` finding
        with the file count]). Reads nothing; writes nothing.
        """
        return [],[{'code':'unclassified_source','container_id':container.id,'count':len(container.members)}]
