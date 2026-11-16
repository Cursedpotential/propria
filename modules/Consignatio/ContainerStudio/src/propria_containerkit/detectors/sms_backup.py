"""Android "SMS Backup & Restore" exports: each backup XML with its dependent folders is one candidate package.

> **HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``).** 1. **Never split a file**: one file is never cut
> into several packages or turned into many files (C3: an SMS Backup & Restore XML is never 300 packages).
> 2. **Never rip apart a dependent file structure**: a package is a file plus the files and folders that depend on it.
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval, keeping every
> dependency intact.

A backup XML and its dependents beside it are one package (Matt, 02:02: "Add a folder called attachments right next
to it. And yes, it's part of the package ... because it is dependent"):

- ``<xml>.derived/``: the engine's derived output for that backup.
- ``attachments/``: the plain attachments folder in the same folder as the XML(s). With one backup in that folder it
  joins that backup's package. **Shared folder:** when several backups sit beside one ``attachments/`` folder, their
  XMLs reference files in it, stored once (Matt, 02:08: "Do not want to be duplicating"), so those XMLs, the shared
  ``attachments/`` and each ``.derived/`` are ONE dependent structure and ONE candidate package;
  ``identity.shared_attachments`` names the folder and the backups. A ``calls-*`` backup beside the folder joins too,
  the same reading as the adoption check (``membership.dependency_groups``), so the candidate is never refused there.
  Without an ``attachments/`` folder, each XML with its own ``.derived/`` is its own package.

The detector reads only the first bytes of each XML: the content signature (``<smses``/``<calls``) and the root
element's ``backup_set``, ``backup_date`` and ``type`` attributes. It never streams the records, so it stores no
contact name, counterpart number, message or call count, or date range; the root ``count`` attribute is not kept
either. Those belong to processing after Matt adopts the package. The phone owner's numbers come from the container
(``sms_sets.py`` reads them before detection), never from this detector.

``normalize_phone_number``, ``normalize_party`` and ``conversation_key`` stay here as the ported number rules
(SBV ``normalizePhoneNumber``, engine ``normalizeParty``/``ConversationKey``) that ``sms_sets.py`` and processing
reuse; the detector itself does not call them.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05; one package per file 2026-11-09; header-only detection, no
> record streaming or counterpart rows, version 2.0.0: Claude Code · Opus 5.5 · 2026-11-16 (task S5); beside
> ``attachments/`` joins its backup(s), a shared folder makes one package, version 2.1.0: Claude Code · Opus 5.5 ·
> 2026-11-16 (task S5b); export-app resource files flagged as the parse/extract key (never members) and
> ``<file>-drive-comments.html`` as its own candidate, version 2.2.0: Claude Code · Opus 5.5 · 2026-11-16 (task
> studio)._

The ``attachments/`` folder of MMS parts is written beside the XML by processing (E1 §2i, S1b), so a backup seen
before processing normally has none; its absence at detection is not a finding.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import PurePosixPath

from ..models import Evidence, Package
from ..paths import stable_id
from .base import RULE, head, whole_members

#: Root-element attributes kept as fingerprint metadata. ``count`` is deliberately absent (no message counts).
HEADER_ATTRIBUTES = ('backup_set', 'backup_date', 'type')
_ROOT = re.compile(rb'<(smses|calls)\b([^>]*)>', re.I)
_ATTR = re.compile(rb'([A-Za-z_][\w.-]*)\s*=\s*"([^"]*)"')


def normalize_phone_number(value: str) -> str:
    """SBV ``normalizePhoneNumber``: digits only; 10 digits -> +1…, 11 starting 1 -> +…, a leading + kept."""
    if not value:
        return ""
    digits = "".join(ch for ch in value if "0" <= ch <= "9")
    if not digits:
        return ""
    if not value.startswith("+"):
        if len(digits) == 10:
            return "+1" + digits
        if len(digits) == 11 and digits[0] == "1":
            return "+" + digits
        return digits
    return "+" + digits


def normalize_party(value: str) -> str:
    """Engine ``normalizeParty``: digits for numbers (NANP leading 1 dropped), a safe lower-case form otherwise."""
    value = (value or "").strip().lower()
    if value in ("", "null", "insert-address-token", "self"):
        return ""
    digits = sum(1 for ch in value if "0" <= ch <= "9")
    other = sum(1 for ch in value if not ("0" <= ch <= "9") and ch not in "+- ().")
    if other == 0 and digits > 0:
        number = "".join(ch for ch in value if ch.isascii() and ch.isdigit())
        return number[1:] if len(number) == 11 and number[0] == "1" else number
    return "".join(ch for ch in value if ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "@.-")


def conversation_key(values) -> tuple[str, list[str]]:
    """Engine ``ConversationKey``: the normalized participant set, sorted and joined; long sets become group-N-<hash>."""
    participants = sorted({p for p in (normalize_party(v) for v in values) if p})
    if not participants:
        return "unknown", []
    joined = "_".join(participants)
    if len(joined) > 80:
        joined = f"group-{len(participants)}-{hashlib.sha256(joined.encode()).hexdigest()[:12]}"
    return joined, participants


def is_sms_backup_head(head_bytes: bytes) -> bool:
    """sms_xml.py's own content check: an ``<smses>``/``<calls>`` root or ``<sms ``/``<call `` records."""
    low = head_bytes.lower()
    return any(m in low for m in (b"<smses", b"<calls", b"<sms ", b"<call "))


def backup_header(head_bytes: bytes) -> dict:
    """The root element of a backup's first bytes: ``{'root': 'smses'|'calls'|None, <HEADER_ATTRIBUTES>}``.

    Reads only the start tag found in ``head_bytes``; keeps ``backup_set``, ``backup_date`` and ``type`` when present
    and never the record ``count``. Pure; no I/O.
    """
    match = _ROOT.search(head_bytes)
    if not match:
        return {'root': None}
    attrs = {k.decode('ascii', 'replace'): v.decode('utf-8', 'replace') for k, v in _ATTR.findall(match.group(2))}
    return {'root': match.group(1).decode().lower(), **{k: attrs[k] for k in HEADER_ATTRIBUTES if k in attrs}}


def _folder(path: str) -> str:
    """The folder prefix a path sits in (``'a/b/'``, or ``''`` at the scan root)."""
    return path[:path.rfind('/') + 1]


def dependents(paths, recognized=()) -> list[dict]:
    """Group backup XMLs with their dependent files, from names only: ``<xml>.derived/`` and a beside ``attachments/``.

    HARD RULES (Matt, 2026-11-16 02:05): never split a file; never rip apart a dependent file structure.

    Input: every member path of one candidate container. Output: one dict per candidate package, ``{'key', 'xmls',
    'paths', 'shared_attachments'}``. Each XML goes with its own ``<xml>.derived/``. A plain ``attachments/`` folder
    beside the XMLs joins the backups in that folder: with one backup, that backup's package; with several, the
    folder is shared by them (the XMLs reference files in it, stored once; Matt 02:08: "Do not want to be
    duplicating"), so those XMLs, the shared folder and each ``.derived/`` are ONE candidate package and
    ``shared_attachments`` names the folder and the backups. A ``calls-*`` backup beside the folder joins too, because
    the adoption check binds every file beside a dependent folder (``membership.dependency_groups``). Pure: reads no
    file. ``recognized`` adds XMLs that ``detect`` recognized by their header although their name is not
    ``sms-*``/``calls-*``. Used by ``detect`` and catalog-only discovery (names only), so both agree.
    """
    from ..grouping import SMS_BACKUP
    paths = sorted(set(paths))
    extra = set(recognized)
    xmls = [p for p in paths if (SMS_BACKUP.match(PurePosixPath(p).name) or p in extra) and '.derived/' not in p]
    derived = {x: [p for p in paths if p.startswith(x + '.derived/')] for x in xmls}
    joined: set[str] = set()
    groups = []
    for folder in sorted({_folder(x) for x in xmls}):
        attached = [p for p in paths if p.startswith(folder + 'attachments/')]
        # Every backup XML beside the folder is bound to it, the same reading as S4's adoption check
        # (membership.dependency_groups: a dependent folder binds every file directly beside it), so a candidate
        # the detector makes is never refused at approval as dependent_files_split.
        owners = [x for x in xmls if _folder(x) == folder]
        if not attached or not owners:
            continue
        joined.update(owners)
        shared = None
        if len(owners) > 1:
            shared = {'code': 'shared_attachments_folder', 'folder': folder + 'attachments/', 'files': len(attached),
                      'backups': [PurePosixPath(x).name for x in owners],
                      'detail': 'One attachments/ folder beside several SMS backups is referenced by all of them, so '
                                'the backups, the shared folder and each .derived/ are one dependent structure.'}
        groups.append({'key': owners[0], 'xmls': owners, 'shared_attachments': shared,
                       'paths': sorted(owners + attached + [d for x in owners for d in derived[x]])})
    for x in xmls:
        if x not in joined:
            groups.append({'key': x, 'xmls': [x], 'shared_attachments': None, 'paths': sorted([x] + derived[x])})
    return sorted(groups, key=lambda g: g['key'])


class SmsBackupDetector:
    name = 'sms_backup'
    version = '2.2.0'
    capabilities = {'kinds': ['human_conversation', 'call_log'], 'representation_types': ['xml'],
                    'packages': 'one_per_backup_xml_with_its_dependents_shared_attachments_join_their_backups',
                    'reads': 'first_bytes_header_only', 'auto_rules': False, 'rule': RULE}

    def detect(self, container, reader):
        """Recommend one package per SMS Backup & Restore dependent structure, from each XML's first bytes only.

        HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): never split a file; never rip apart a dependent
        file structure. Candidates only: Matt reshapes them at approval, keeping every dependency intact. One XML is
        never cut into per-thread packages.

        Inputs: the container (its members) and a read-only source reader. Output: packages and findings. A package is
        one backup XML with its ``<xml>.derived/`` (role ``derived_output``) and, when it alone sits beside it, the
        ``attachments/`` folder (role ``attachment``); when several ``sms-*`` backups share one ``attachments/``
        folder, those XMLs, the shared folder and each ``.derived/`` are ONE package and ``identity.shared_attachments``
        (also an informational ``shared_attachments_folder`` finding) names them (see ``dependents``). Kind
        ``human_conversation`` for ``<smses>``, ``call_log`` for ``<calls>``. ``identity`` carries the file names, the
        headers' ``backup_set``/``backup_date``/``type`` and the container's owner numbers; ``identity.fingerprint``
        sizes and catalog hashes. Reads at most ``HEAD_BYTES`` of each XML; never streams records; writes nothing.
        """
        issues: list[dict] = []
        backups: dict[str, dict] = {}
        for path in container.members:
            if not path.lower().endswith('.xml') or '.derived/' in path:
                continue
            try:
                start = head(reader, path)
            except Exception as exc:
                issues.append({'code': 'sms_backup_unreadable', 'path': path, 'detail': str(exc)})
                continue
            if is_sms_backup_head(start):
                backups[path] = backup_header(start)
            else:
                issues.append({'code': 'xml_not_sms_backup', 'path': path})
        if not backups:
            return [], issues + [{'code': 'no_sms_backup_xml', 'container_id': container.id}]

        owners = sorted(container.metadata.get('sms_owner_numbers') or [])
        packages = []

        for group in dependents(container.members, backups):
            xmls = [x for x in group['xmls'] if x in backups]
            if not xmls:
                continue  # no readable backup header in this group: its files stay in the companions finding
            xml_set = set(group['xmls'])

            def role(p, xml_set=xml_set):
                """Role of one package member: a backup XML, derived output or the attachments folder."""
                return 'sms_backup_xml' if p in xml_set else 'derived_output' if '.derived/' in p else 'attachment'

            members, fingerprint = whole_members(reader, group['paths'], role)
            derived = sum(m.role == 'derived_output' for m in members)
            roots = {backups[x].get('root') for x in xmls}
            # Each XML's own fingerprint, even when its dependents share the package (catalog hashes when known).
            own = {PurePosixPath(x).name: {k: v for k, v in whole_members(reader, [x], lambda p: 'sms_backup_xml')[1]
                                           .items() if k not in ('files', 'bytes')} for x in group['xmls']}
            fingerprint.update({'format': 'callsbackuprestore_xml' if roots == {'calls'} else 'smsbackuprestore_xml',
                                'signature': 'sms_backup_restore_root_element',
                                'xml': own[PurePosixPath(group['key']).name] if len(own) == 1 else own})
            names = [PurePosixPath(x).name for x in group['xmls']]
            name = names[0] if len(names) == 1 else f"{PurePosixPath(names[0]).stem} to {PurePosixPath(names[-1]).stem}"
            headers = {PurePosixPath(x).name: {k: v for k, v in backups[x].items() if k != 'root'} for x in xmls}
            identity = {'backup_file': names[0] if len(names) == 1 else None, 'backup_files': names,
                        'owner_numbers': owners, 'verified_person': False,
                        'header': headers[names[0]] if len(names) == 1 else headers,
                        'root_element': backups[xmls[0]].get('root') if len(roots) == 1 else sorted(roots),
                        'fingerprint': fingerprint}
            if group['shared_attachments']:
                identity['shared_attachments'] = group['shared_attachments']
                issues.append({**group['shared_attachments'], 'informational': True,
                               'package_id': stable_id('pkg', container.id, 'sms_backup', group['key'])})
            packages.append(Package(
                id=stable_id('pkg', container.id, 'sms_backup', group['key']), container_id=container.id,
                kind='call_log' if roots == {'calls'} else 'human_conversation', group_key=name,
                confidence='probable', members=members, representation='xml_records',
                evidence=[Evidence('sms_backup_file', x, PurePosixPath(x).name, .9) for x in xmls],
                identity=identity,
                stats={'files': fingerprint['files'], 'bytes': fingerprint['bytes'], 'backup_files': len(names),
                       'derived_files': derived, 'attachment_files': fingerprint['files'] - derived - len(names)}))
        container.metadata['sms_backup'] = {'backups': len(backups), 'owner_numbers': owners}
        used = {m.path for p in packages for m in p.members}
        rest = [m for m in container.members if m not in used]
        # Resources and own-candidate companions (Matt 2026-11-16 11:20-11:22; resources.py, task studio): the app's
        # viewer files (sms.js, *.css, *.xsl) are the parse/extract key, recorded in one ``resource_files`` finding and
        # never a package member; a ``<file>-drive-comments.html`` is its own candidate package of one file.
        from ..resources import classify, resource_finding
        resources = [m for m in rest if (classify(m) or {}).get('role') == 'resource']
        finding = resource_finding(container.id, resources, [PurePosixPath(x).name for x in backups])
        if finding:
            issues.append(finding)
        for path in [m for m in rest if (classify(m) or {}).get('role') == 'own_candidate']:
            hit = classify(path)
            members, fingerprint = whole_members(reader, [path], lambda p: 'document')
            fingerprint['format'] = hit['format']
            packages.append(Package(
                id=stable_id('pkg', container.id, 'sms_backup', path), container_id=container.id, kind=hit['kind'],
                group_key=PurePosixPath(path).name, confidence='probable', members=members, representation='html',
                evidence=[Evidence('own_candidate_companion', path, hit['label'], .8)],
                identity={'comments_on': hit['about'], 'companion_type': hit['type'], 'fingerprint': fingerprint},
                stats={'files': fingerprint['files'], 'bytes': fingerprint['bytes']}))
        rest = [m for m in rest if classify(m) is None]
        derived_rest = [m for m in rest if '.derived/' in m]
        if derived_rest:
            issues.append({'code': 'engine_derived_output_present', 'count': len(derived_rest), 'paths': derived_rest[:50],
                           'detail': 'Media and manifests the engine derived from a backup (<xml>.derived/). Machine '
                                     'output beside the original, not a separate source.'})
        other = [m for m in rest if '.derived/' not in m]
        if other:
            issues.append({'code': 'candidate_companions', 'paths': other,
                           'classification': 'container_only_until_review'})
        return packages, issues
