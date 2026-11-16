"""Android "SMS Backup & Restore" exports: each sms-*.xml or calls-*.xml file is ONE whole package.

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; ``docs/OWNER-RULES.md``).
> A detector reads a file, fingerprints it, says what it is and recommends a package, then stops. It never splits
> a file, never extracts members, never stores normalized messages, parsed text or chunks. One source file or one
> export is one package. Matt, C3: an SMS Backup & Restore XML is one package, not 300.

The detector reads only the first bytes of each XML: the content signature (``<smses``/``<calls``) and the root
element's ``backup_set``, ``backup_date`` and ``type`` attributes. It never streams the records, so it stores no
contact name, counterpart number, message or call count, or date range; the root ``count`` attribute is not kept
either. Those belong to processing after Matt adopts the package. The engine's derived output beside a backup
(``<xml>.derived/``) depends on it and joins its package. The phone owner's numbers come from the container
(``sms_sets.py`` reads them before detection), never from this detector.

``normalize_phone_number``, ``normalize_party`` and ``conversation_key`` stay here as the ported number rules
(SBV ``normalizePhoneNumber``, engine ``normalizeParty``/``ConversationKey``) that ``sms_sets.py`` and processing
reuse; the detector itself does not call them.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05; one package per file 2026-11-09; header-only detection, no
> record streaming or counterpart rows, version 2.0.0: Claude Code · Opus 5.5 · 2026-11-16 (task S5)._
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


class SmsBackupDetector:
    name = 'sms_backup'
    version = '2.0.0'
    capabilities = {'kinds': ['human_conversation', 'call_log'], 'representation_types': ['xml'],
                    'packages': 'one_per_backup_file', 'reads': 'first_bytes_header_only', 'auto_rules': False,
                    'rule': RULE}

    def detect(self, container, reader):
        """Recommend one whole package per SMS Backup & Restore file, from its first bytes only.

        HARD RULE (Matt, 2026-11-16; ``docs/OWNER-RULES.md``): detect, fingerprint, recommend, stop. No split, no
        extraction, no stored messages, parsed text or chunks; one source file is one package.

        Inputs: the container (its members) and a read-only source reader. Output: one package per backup file
        (kind ``human_conversation`` for an ``<smses>`` root, ``call_log`` for ``<calls>``) and findings. Members are
        the XML (role ``sms_backup_xml``) and every file under its ``<xml>.derived/`` folder (role
        ``derived_output``). ``identity`` carries the file name, the header's ``backup_set``/``backup_date``/``type``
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
        packages = []
        for path, header in sorted(backups.items()):
            derived = sorted(m for m in container.members if m.startswith(path + '.derived/'))
            members, fingerprint = whole_members(
                reader, [path] + derived, lambda p, xml=path: 'sms_backup_xml' if p == xml else 'derived_output')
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
                stats={'files': fingerprint['files'], 'bytes': fingerprint['bytes'], 'derived_files': len(derived)}))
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
