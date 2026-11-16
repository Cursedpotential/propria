"""Facebook/Meta export detector: the whole export is ONE package, recognized from its folder and file names.

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; ``docs/OWNER-RULES.md``).
> A detector reads a file, fingerprints it, says what it is and recommends a package, then stops. It never splits
> a file, never extracts members, never stores normalized messages, parsed text or chunks. One source file or one
> export is one package.

One Facebook export (the folder or ZIP as it arrived, every thread folder, its JSON, HTML and media folders and
the account files beside them) is one package. The detector never opens a ``message_N.json`` and stores no
participant, title or message count. Thread folders are counted from their names only, as fingerprint metadata.
A thread folder that holds only media (no ``message_N`` file) is still flagged (``media_only_fragment``), from
names alone. Splitting by thread happens in processing, after Matt adopts the package.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5: one package per export, names only; replaces the
> per-thread, per-representation packages and the JSON parse of 1.0.0)._
"""
from __future__ import annotations
from collections import defaultdict
from pathlib import PurePosixPath
import re
from ..models import Evidence, Package
from ..paths import stable_id
from .base import RULE, whole_members

THREAD=re.compile(r'(^|/)(?:inbox|archived_threads|filtered_threads|message_requests)/([^/]+)/',re.I)
MESSAGE=re.compile(r'(?:message|messages)[_-]?\d*\.(json|html?)$',re.I)
MEDIA_DIRS={'photos','videos','audio','gifs','files','stickers'}


def _role(path: str) -> str:
    """Name a member's role from its path alone: transcript_json, transcript_html, attachment or export_file."""
    name=PurePosixPath(path).name
    if THREAD.search('/'+path) and MESSAGE.match(name):
        return 'transcript_json' if name.lower().endswith('.json') else 'transcript_html'
    if THREAD.search('/'+path) and any(t in path.lower().split('/') for t in MEDIA_DIRS):
        return 'attachment'
    return 'export_file'


class FacebookDetector:
    name='facebook'
    version='2.0.0'
    capabilities={'package_kinds':['human_conversation','export_collection'],'packages':'one_per_export',
                  'reads':'names_only','attachment_directories':sorted(MEDIA_DIRS),'auto_rules':False,'rule':RULE}

    def detect(self,container,reader):
        """Recommend one package holding the whole Facebook export, from file and folder names only.

        HARD RULE (Matt, 2026-11-16; ``docs/OWNER-RULES.md``): detect, fingerprint, recommend, stop. No split, no
        extraction, no stored messages, parsed text or chunks; one export is one package.

        Inputs: the candidate container (its member paths) and a read-only reader. Output: ([one package], findings).
        The package's members are every file of the container, whole, with a role named from its path. Its
        ``identity.fingerprint`` holds file and byte totals; ``stats`` counts thread folders by name. Findings flag
        thread folders that hold media but no ``message_N`` file. Reads no file content; stats each member once.
        """
        reps=defaultdict(set)
        for path in container.members:
            m=THREAD.search('/'+path)
            if not m:continue
            role=_role(path)
            reps[m.group(2)].add({'transcript_json':'json','transcript_html':'html','attachment':'media'}.get(role,'other'))
        if not container.members:
            return [],[]
        members,fingerprint=whole_members(reader,container.members,_role)
        media_only=sorted(n for n,r in reps.items() if 'media' in r and not r&{'json','html'})
        issues=[{'code':'media_only_fragment','thread_folder':n,'container_id':container.id,'scoped':True}
                for n in media_only]
        unresolved=[{'code':'transcript_not_found_in_scoped_source','thread_folder':n,'scoped':True} for n in media_only]
        seen={x for r in reps.values() for x in r}
        representation=('mixed' if {'json','html'}<=seen else 'json' if 'json' in seen else 'html' if 'html' in seen
                        else 'files')
        fingerprint.update({'format':'facebook_export','signature':'meta_export_folder_names'})
        package=Package(id=stable_id('pkg',container.id,'facebook','export'),container_id=container.id,
            kind='human_conversation' if reps else 'export_collection',group_key=container.export_key,
            confidence='probable' if reps else 'candidate',members=members,representation=representation,
            identity={'account_id':container.account_id,'export':container.export_key,'fingerprint':fingerprint},
            stats={'files':fingerprint['files'],'bytes':fingerprint['bytes'],'thread_folders':len(reps),
                   'thread_folders_with_json':sum('json' in r for r in reps.values()),
                   'thread_folders_with_html':sum('html' in r for r in reps.values()),
                   'media_only_thread_folders':len(media_only)},
            evidence=[Evidence('meta_export_folder_names',container.export_key,str(len(reps)),.85 if reps else .5)],
            unresolved=unresolved)
        return [package],issues
