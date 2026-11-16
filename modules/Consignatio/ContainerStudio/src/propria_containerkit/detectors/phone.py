"""Number-named phone exports: the ZIP, TXT, PDF and folder of one number are ONE package of dependent files.

> **HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``).** 1. **Never split a file**: one file is never cut
> into several packages or turned into many files. 2. **Dependent files stay with their file**: a package is a file
> plus the files and folders that depend on it. A detector reads names and headers, recommends candidates and stops;
> Matt reshapes them at approval.

The export tool writes one set per number (``+1906….zip``, ``.txt``, ``.pdf`` and a ``+1906… - Name/`` folder);
``grouping.py`` makes that set one candidate container and this detector recommends it as one package with every
file of the set, whole. The number comes from the file and folder names. The transcript text is never read and
ZIP entries are never listed as members: the ZIP's central directory is opened only to confirm it is a readable
archive and to count its entries.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5: no transcript read, no per-entry ZIP list, companions
> stay in the package; version 1.1.0)._
"""
from __future__ import annotations
from pathlib import PurePosixPath
from ..models import Evidence, Package
from ..paths import stable_id
from .base import RULE, whole_members

def _named(path: str, number: str, ext: str) -> bool:
    """True for <number>.<ext>, '<number> - <name>.<ext>' or a formatted '+1 (810) 353-3592 2.<ext>' (fixes 2026-11-04/05)."""
    from ..grouping import phone_of
    name = PurePosixPath(path).name
    return phone_of(name) == number and name.lower().endswith('.' + ext)


def _in_thread(path: str, number: str) -> bool:
    """True when a folder on the path names the thread's number (plain or formatted)."""
    from ..grouping import phone_of
    return number in path or any(phone_of(part) == number for part in path.split('/')[:-1])


class PhoneDetector:
    name='phone'
    version='1.1.0'
    capabilities={'kinds':['human_conversation'],'representation_types':['zip','html','txt','pdf','media'],
                  'packages':'one_per_number_set','reads':'names_and_zip_central_directory','auto_rules':False,
                  'rule':RULE}

    def detect(self,container,reader):
        """Recommend one whole package for one number's export set, from names and the ZIP header only.

        HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): never split a file; dependent files stay with
        their file. Candidates only: Matt reshapes them at approval. One number's set is one interconnected set.

        Inputs: the candidate container (one number's files) and a read-only reader. Output: ([one package] or [],
        findings). Members are every file of the container, whole; the role comes from the name (``transcript_txt``,
        ``rendering_pdf``, ``source_zip``, ``attachment``, ``html_index`` or ``companion``). No package when nothing
        is named for the number (``no_thread_anchor``). Reads only each ZIP's central directory; writes nothing.
        Choose for number-named phone exports; SMS Backup & Restore XML uses the sms_backup provider.
        """
        number=container.export_key

        def role(path):
            basename=PurePosixPath(path).name
            if _named(path,number,'txt'): return 'transcript_txt'
            if _named(path,number,'pdf'): return 'rendering_pdf'
            if _named(path,number,'zip'): return 'source_zip'
            if '/attachments/' in path.lower() and _in_thread(path,number): return 'attachment'
            if basename.lower()=='index.html' and _in_thread(path,number): return 'html_index'
            return 'companion'

        roles={path:role(path) for path in container.members}
        if not any(r!='companion' for r in roles.values()):
            return [], [{'code':'no_thread_anchor','container_id':container.id}]
        issues=[];zip_entries=0
        for path in sorted(p for p,r in roles.items() if r=='source_zip'):
            try:
                zip_entries+=len(reader.zip_members(path))
            except Exception as exc:
                issues.append({'code':'archive_not_verified','path':path,'detail':str(exc)})
        companions=sorted(p for p,r in roles.items() if r=='companion')
        if companions:
            issues.append({'code':'candidate_companions','paths':companions,
                           'classification':'in_package_unverified_role'})
        members,fingerprint=whole_members(reader,container.members,roles.__getitem__)
        fingerprint.update({'format':'phone_number_export','signature':'e164_named_file_set'})
        count=lambda r: sum(1 for x in roles.values() if x==r)
        package=Package(id=stable_id('pkg',container.id,number,'human_conversation'),container_id=container.id,
            kind='human_conversation',group_key=number,confidence='probable',members=members,
            evidence=[Evidence('phone_stem_and_representations','sibling_paths',number,.85)],
            representation='multi_representation',
            identity={'counterpart_phone':number,'verified_person':False,'fingerprint':fingerprint},
            stats={'files':fingerprint['files'],'bytes':fingerprint['bytes'],'archive_count':count('source_zip'),
                   'txt_count':count('transcript_txt'),'pdf_count':count('rendering_pdf'),
                   'attachment_files':count('attachment'),'companion_files':len(companions),
                   'zip_entries':zip_entries},
            unresolved=[i for i in issues if i['code']!='candidate_companions'])
        return [package],issues
