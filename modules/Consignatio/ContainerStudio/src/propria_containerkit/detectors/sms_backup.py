"""Android "SMS Backup & Restore" exports: each sms-*.xml or calls-*.xml is ONE package with its dependent folders.

> **HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``).** 1. **Never split a file**: one file is never cut
> into several packages or turned into many files (C3: an SMS Backup & Restore XML is one package, not 300).
> 2. **Dependent files stay with their file**: a package is a file plus the files and folders that depend on it.
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval.

One backup XML is one package, together with its dependents beside it (Matt, 02:02: "Add a folder called attachments
right next to it. And yes, it's part of the package ... because it is dependent"):

- ``<xml>.derived/``: the engine's derived output for that backup.
- ``attachments/``: the plain attachments folder in the same folder as the XML. It joins the package when exactly
  one ``sms-*`` backup sits in that folder. When several do, the folder is shared by them: it joins none of them on
  a guess, and a ``shared_attachments_folder`` finding names the backups so Matt places it at approval.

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
> ``attachments/`` joins its backup, version 2.1.0: Claude Code · Opus 5.5 · 2026-11-16 (task S5b)._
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


def dependents(paths) -> tuple[dict[str, list[str]], list[dict]]:
    """Name each backup XML's dependent files from names only: its ``<xml>.derived/`` and a beside ``attachments/``.

    HARD RULES (Matt, 2026-11-16 02:05): never split a file; dependent files stay with their file.

    Input: every member path of one candidate container. Output: (``{xml: [dependent paths]}`` for every
    ``sms-*``/``calls-*`` XML, findings). A plain ``attachments/`` folder beside the XMLs joins the one ``sms-*`` backup
    in that folder; when several ``sms-*`` backups share the folder it joins none and a ``shared_attachments_folder``
    finding names them. Pure: reads no file. Used by ``detect`` and catalog-only discovery, so both agree.
    """
    from ..grouping import SMS_BACKUP
    paths = sorted(set(paths))
    xmls = [p for p in paths if SMS_BACKUP.match(PurePosixPath(p).name) and '.derived/' not in p]
    out = {x: sorted(p for p in paths if p.startswith(x + '.derived/')) for x in xmls}
    findings = []
    for folder in sorted({_folder(x) for x in xmls}):
        attached = [p for p in paths if p.startswith(folder + 'attachments/')]
        if not attached:
            continue
        owners = [x for x in xmls if _folder(x) == folder and PurePosixPath(x).name.lower().startswith('sms-')]
        if len(owners) == 1:
            out[owners[0]] = sorted(out[owners[0]] + attached)
        else:
            findings.append({'code': 'shared_attachments_folder', 'folder': folder + 'attachments/',
                             'files': len(attached), 'backups': [PurePosixPath(x).name for x in owners],
                             'detail': 'One attachments/ folder sits beside several SMS backups. It depends on them, '
                                       'so it is kept out of every candidate package until Matt places it.'})
    return out, findings


class SmsBackupDetector:
    name = 'sms_backup'
    version = '2.1.0'
    capabilities = {'kinds': ['human_conversation', 'call_log'], 'representation_types': ['xml'],
                    'packages': 'one_per_backup_file_with_derived_and_attachments_folders',
                    'reads': 'first_bytes_header_only', 'auto_rules': False, 'rule': RULE}

    def detect(self, container, reader):
        """Recommend one package per SMS Backup & Restore file with its dependent folders, from its first bytes only.

        HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): never split a file; dependent files stay with
        their file. Candidates only: Matt reshapes them at approval. One XML is one package, never 300.

        Inputs: the container (its members) and a read-only source reader. Output: one package per backup file
        (kind ``human_conversation`` for an ``<smses>`` root, ``call_log`` for ``<calls>``) and findings. Members are
        the XML (role ``sms_backup_xml``), every file under its ``<xml>.derived/`` folder (role ``derived_output``)
        and the beside ``attachments/`` folder when it belongs to this backup alone (role ``attachment``; see
        ``dependents``). ``identity`` carries the file name, the header's ``backup_set``/``backup_date``/``type``
        and the container's owner numbers; ``identity.fingerprint`` its size and catalog hashes. Reads at most
        ``HEAD_BYTES`` of each XML; never streams records; writes nothing.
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
        beside, shared = dependents(container.members)
        issues += shared
        packages = []

        def role(p, xml):
            """Role of one package member: the XML, its derived output or its attachments folder."""
            return 'sms_backup_xml' if p == xml else 'derived_output' if p.startswith(xml + '.derived/') else 'attachment'

        for path, header in sorted(backups.items()):
            deps = beside.get(path, [])
            derived = [m for m in deps if m.startswith(path + '.derived/')]
            members, fingerprint = whole_members(reader, [path] + deps, lambda p, xml=path: role(p, xml))
            # The XML's own fingerprint, even when derived files share the package (catalog hashes when known).
            _, own = whole_members(reader, [path], lambda p: 'sms_backup_xml')
            fingerprint.update({'format': 'callsbackuprestore_xml' if header.get('root') == 'calls'
                                else 'smsbackuprestore_xml', 'signature': 'sms_backup_restore_root_element',
                                'xml': {k: v for k, v in own.items() if k not in ('files', 'bytes')}})
            name = PurePosixPath(path).name
            packages.append(Package(
                id=stable_id('pkg', container.id, 'sms_backup', path), container_id=container.id,
                kind='call_log' if header.get('root') == 'calls' else 'human_conversation', group_key=name,
                confidence='probable', members=members, representation='xml_records',
                evidence=[Evidence('sms_backup_file', path, name, .9)],
                identity={'backup_file': name, 'owner_numbers': owners, 'verified_person': False,
                          'header': {k: v for k, v in header.items() if k != 'root'}, 'root_element': header.get('root'),
                          'fingerprint': fingerprint},
                stats={'files': fingerprint['files'], 'bytes': fingerprint['bytes'], 'derived_files': len(derived),
                       'attachment_files': len(deps) - len(derived)}))
        container.metadata['sms_backup'] = {'backups': len(backups), 'owner_numbers': owners}
        used = {m.path for p in packages for m in p.members}
        rest = [m for m in container.members if m not in used]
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
