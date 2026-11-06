"""Android "SMS Backup & Restore" exports: sms-*.xml and calls-*.xml, one package per number or group.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05. Owner 2026-11-05 07:48 EST: build SMS Backup XML now, port Probata's
> existing SMS parsers whole, one package per conversation thread, home under messaging. 07:49: real call data is
> XML too (calls-*.xml beside sms-*.xml); one provider, messages and calls per number, as packages._

Ported, not reinvented:

* Record mapping from Probata ``server/tools/parsers/messaging/sms_xml.py``: the sms/mms/call tags, the type tables,
  ``_counterparty`` (contact name over address), ``_mms_text`` (text/plain parts), the attachment manifest without
  payload, body-less records kept and flagged, the call-block forensic flags, and the streaming ``iterparse`` with
  ``elem.clear()``, plus its sanitize-and-retry fallback for stray ampersands (small files only, as there).
* Thread identity from the engine's ``derive/smsthreads`` (``ConversationKey``/``normalizeParty``) and the SBV decoder's
  participant rule (``internal/parser.go`` ``normalizePhoneNumber``, MMS ``addrs``, ``sms_xml_importer.go``
  ``messageSourceRecord``). ``engine_thread_keys`` on each package are the exact derived thread names, so a package
  links to ``<xml>.derived/threads/<key>.NNNN.ndjson`` when the engine has derived that backup.

One deliberate difference from the engine key: the engine keeps the phone owner's own number in an MMS thread
(``2152850413_8102594380``) while the SMS thread with the same person is ``2152850413``. Owner asked for packages per
number, so the owner's number is dropped from the package key. The owner's number is read from the backup itself:
the FROM address (type 137) of a sent MMS. Calls (one engine thread, ``calls``) join the package of their number.

The detector reads each XML once, streaming. It proposes packages; it never writes or changes a source.
"""
from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import PurePosixPath

from ..models import Evidence, Package, PackageMember
from ..paths import stable_id
from .base import uri

# type -> label. The same integer means different things for sms vs call (sms_xml.py).
_SMS_TYPE = {"1": "received", "2": "sent", "3": "draft", "4": "outbox", "5": "failed", "6": "queued"}
_CALL_TYPE = {"1": "incoming", "2": "outgoing", "3": "missed", "4": "voicemail", "5": "rejected", "6": "refused_list"}
_OWNER_TYPES = ("2", "4", "5", "6")  # sent / outbox / failed / queued are owner-authored (sms_xml.py, sbv)
_NON_ATTACHMENT_CT = ("text/plain", "application/smil")
_TAGS = ("sms", "mms", "call")
SMALL_FILE_BYTES = 24_000_000  # the sanitize fallback reads the whole file, so only for files this small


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


def _counterparty(attrib: dict) -> str:
    """sms_xml.py ``_counterparty``: the contact name when it is a real name, else the address."""
    name = (attrib.get("contact_name") or "").strip()
    if name and name.lower() not in ("unknown", "(unknown)", "null"):
        return name
    return (attrib.get("address") or attrib.get("number") or attrib.get("from") or "unknown").strip()


def _mms_text(elem) -> str:
    """sms_xml.py ``_mms_text``: the MMS body lives in text/plain parts."""
    chunks = [p.attrib.get("text") or "" for p in elem.iter("part")
              if (p.attrib.get("text") or "") and ((p.attrib.get("ct") or "").lower() in ("text/plain", ""))]
    return "\n".join(c for c in chunks if c and c != "null").strip()


def _attachments(elem) -> tuple[int, int]:
    """sms_xml.py ``_attachment_parts`` reduced to counts: (attachment parts, parts whose payload is absent)."""
    total = missing = 0
    for part in elem.iter("part"):
        ct = (part.attrib.get("ct") or "").lower()
        if not ct or ct in _NON_ATTACHMENT_CT:
            continue
        total += 1
        data = part.attrib.get("data") or ""
        if not data or data == "null":
            missing += 1
    return total, missing


def _call_flags(attrib: dict) -> list[str]:
    """sms_xml.py ``_map_call`` forensic call-blocking indicators (ported from ConflictAnalysisApp)."""
    raw_type, duration = attrib.get("type") or "0", attrib.get("duration") or "0"
    flags = []
    if raw_type == "5":
        flags.append("call actively rejected")
    if raw_type == "6":
        flags.append("number on refuse/block list")
    if raw_type == "2" and duration == "0":
        flags.append("outgoing call with 0 duration - did not connect")
    return flags


def _participants(tag: str, attrib: dict, elem) -> tuple[list[str], list[str], str]:
    """SBV participant rule for one record: (record participants, normalized MMS addrs, owner number if seen).

    SMS: the address. MMS: every ``addr`` plus the primary address (the joined set when 3+, as SBV does).
    A sent MMS's FROM address (type 137) is the phone owner's own number.
    """
    if tag == "call":
        number = normalize_phone_number(attrib.get("number") or "")
        return ([number] if number else []), [], ""
    address = normalize_phone_number(attrib.get("address") or "")
    if tag == "sms":
        return ([address] if address else []), [], ""
    addrs, owner = set(), ""
    for addr in elem.iter("addr"):
        normalized = normalize_phone_number(addr.attrib.get("address") or "")
        if not normalized:
            continue
        addrs.add(normalized)
        if addr.attrib.get("type") == "137" and attrib.get("msg_box", attrib.get("type")) in _OWNER_TYPES:
            owner = normalized
    ordered = sorted(addrs)
    primary = ",".join(ordered) if len(ordered) >= 3 else address
    return ordered + ([primary] if primary else []), ordered, owner


def _when(attrib: dict) -> str | None:
    """Epoch-millisecond ``date`` as ISO-8601 UTC (sms_xml.py ``_epoch_ms_to_dt``)."""
    try:
        ms = int(attrib.get("date") or attrib.get("timestamp") or "0")
    except ValueError:
        return None
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat().replace("+00:00", "Z") if ms > 0 else None


def is_sms_backup_head(head: bytes) -> bool:
    """sms_xml.py's own content check: an ``<smses>``/``<calls>`` root or ``<sms ``/``<call `` records."""
    low = head.lower()
    return any(m in low for m in (b"<smses", b"<calls", b"<sms ", b"<call "))


def _sanitize_xml(raw: str) -> str:
    """sms_xml.py ``_sanitize_xml``: drop stray control characters and escape bare ampersands."""
    raw = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F]", "", raw)
    return re.sub(r"&(?!#\d+;|#x[0-9A-Fa-f]+;|[A-Za-z][A-Za-z0-9._-]*;)", "&amp;", raw)


class _Group:
    """What one raw participant set holds across the scanned backups."""

    def __init__(self):
        self.by_file = defaultdict(lambda: defaultdict(int))
        self.names, self.engine_keys, self.addrs = set(), set(), set()
        self.distinct, self.first, self.last = set(), None, None
        self.counts = defaultdict(int)
        self.flags = defaultdict(int)

    def add(self, path, tag, attrib, elem, when, engine_key, addrs, text):
        file_counts = self.by_file[path]
        file_counts[tag] += 1
        self.counts[tag] += 1
        name = (attrib.get("contact_name") or "").strip()
        if name and name.lower() not in ("unknown", "(unknown)", "null"):
            self.names.add(name)
        self.engine_keys.add(engine_key)
        self.addrs.update(addrs)
        if when:
            self.first = min(self.first or when, when)
            self.last = max(self.last or when, when)
        if tag == "call":
            self.counts["call_" + _CALL_TYPE.get(attrib.get("type") or "0", "unknown")] += 1
            for flag in _call_flags(attrib):
                self.flags[flag] += 1
            dedupe = (tag, attrib.get("date"), attrib.get("type"), attrib.get("number"), attrib.get("duration"))
        else:
            self.counts[_SMS_TYPE.get(attrib.get("type") or attrib.get("msg_box") or "0", "unknown")] += 1
            if tag == "mms":
                total, missing = _attachments(elem)
                self.counts["attachments"] += total
                self.counts["attachments_payload_absent"] += missing
            if not text:
                self.counts["body_absent"] += 1
            dedupe = (tag, attrib.get("date"), attrib.get("type") or attrib.get("msg_box"),
                      attrib.get("address"), hashlib.sha1(text.encode("utf-8", "replace")).hexdigest())
        self.distinct.add(dedupe)


class SmsBackupDetector:
    name = 'sms_backup'
    version = '1.0.0'
    capabilities = {'kinds': ['human_conversation', 'call_log'], 'representation_types': ['xml'],
                    'shared_export_record_pointers': True, 'auto_rules': False}

    def detect(self, container, reader):
        """Stream every SMS Backup & Restore XML in the container and propose one package per number or group.

        Inputs: the container (its members) and a read-only source reader. Output: packages (kind
        ``human_conversation`` when the number has messages, ``call_log`` when it has only calls) and findings.
        Each package's members are the backup files with a ``sms_backup:`` record pointer and per-file counts,
        plus the engine's derived thread NDJSON when present. Sets ``container.metadata['home']`` to
        ``containers/messaging/sms-backups/``. No source is written.
        """
        issues: list[dict] = []
        backups = []
        for path in container.members:
            if not path.lower().endswith('.xml') or '.derived/' in path:
                continue
            try:
                with reader.store.open(path) as handle:
                    head = handle.read(4096)
            except Exception as exc:
                issues.append({'code': 'sms_backup_unreadable', 'path': path, 'detail': str(exc)})
                continue
            if is_sms_backup_head(head):
                backups.append(path)
            else:
                issues.append({'code': 'xml_not_sms_backup', 'path': path})
        if not backups:
            return [], issues + [{'code': 'no_sms_backup_xml', 'container_id': container.id}]

        groups: dict[frozenset, _Group] = defaultdict(_Group)
        # A per-person container (sms_sets.py) names every number of its person; they are owners, never counterparts.
        owners: set[str] = set(container.metadata.get('sms_owner_numbers') or [])
        records = {}
        for path in backups:
            records[path] = self._stream(path, reader, groups, owners, issues)

        owner_parties = {normalize_party(o) for o in owners}
        merged: dict[str, list[tuple[frozenset, _Group]]] = defaultdict(list)
        for raw_set, group in groups.items():
            key, _ = conversation_key([p for p in raw_set if normalize_party(p) not in owner_parties])
            merged[key].append((raw_set, group))

        derived = {m for m in container.members if '.derived/threads/' in m and m.endswith('.ndjson')}
        packages = []
        for key, parts in sorted(merged.items()):
            packages.append(self._package(container, reader, key, parts, derived, owners))
        container.metadata['home'] = 'containers/messaging/sms-backups/'
        container.metadata['sms_backup'] = {'backups': len(backups), 'records_by_file': records,
                                            'owner_numbers': sorted(owners)}
        used = set(backups) | {m.path for p in packages for m in p.members}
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

    def _stream(self, path, reader, groups, owners, issues) -> dict:
        """Read one backup once; group each record by its raw participant set. Returns per-tag counts."""
        counts = defaultdict(int)

        def take(tag, elem):
            attrib = dict(elem.attrib)
            text = '' if tag == 'call' else ((_mms_text(elem) if tag == 'mms' else '') or attrib.get('body') or '').strip()
            if text == 'null':
                text = ''
            participants, addrs, owner = _participants(tag, attrib, elem)
            if owner:
                owners.add(owner)
            if tag != 'call' and not text and not (attrib.get('date') or attrib.get('timestamp')) \
                    and not any(participants):
                counts['dropped_empty'] += 1  # sms_xml.py drops only a record with no time and no counterparty
                return
            engine_key = 'calls' if tag == 'call' else conversation_key(participants)[0]
            raw_set = frozenset(a for a in (addrs or participants[:1]) if a) or frozenset([_counterparty(attrib)])
            groups[raw_set].add(path, tag, attrib, elem, _when(attrib), engine_key, addrs, text)
            counts[tag] += 1

        try:
            with reader.store.open(path) as handle:
                for _event, elem in ET.iterparse(handle, events=('end',)):
                    tag = elem.tag.lower()
                    if tag in _TAGS:
                        take(tag, elem)
                    if tag in _TAGS or tag in ('smses', 'calls'):
                        elem.clear()
        except ET.ParseError as exc:
            info = reader.store.stat(path)
            if info and info.size <= SMALL_FILE_BYTES and not counts:
                root = ET.fromstring(_sanitize_xml(reader.read(path).decode('utf-8', 'replace')))
                for elem in root.iter():
                    if elem.tag.lower() in _TAGS:
                        take(elem.tag.lower(), elem)
                issues.append({'code': 'sms_backup_sanitized', 'path': path, 'detail': str(exc)})
            else:
                issues.append({'code': 'sms_backup_stream_stopped', 'path': path, 'records_before_stop': dict(counts),
                               'detail': f'{exc}; records before the stop are kept, the rest of the file is not read'})
        return dict(counts)

    def _package(self, container, reader, key, parts, derived, owners) -> Package:
        """Build one package from the raw participant sets that share a key once the owner's number is dropped."""
        by_file = defaultdict(lambda: defaultdict(int))
        names, engine_keys, distinct = set(), set(), set()
        counts, flags = defaultdict(int), defaultdict(int)
        first = last = None
        for _raw, group in parts:
            for path, tag_counts in group.by_file.items():
                for tag, n in tag_counts.items():
                    by_file[path][tag] += n
            names |= group.names
            engine_keys |= group.engine_keys
            distinct |= group.distinct
            for k, n in group.counts.items():
                counts[k] += n
            for k, n in group.flags.items():
                flags[k] += n
            if group.first:
                first = min(first or group.first, group.first)
                last = max(last or group.last, group.last)
        members = [PackageMember(uri(reader, path), 'sms_backup_xml', path, record_pointer='sms_backup:thread/' + key,
                                 metadata={'records': dict(tags)}) for path, tags in sorted(by_file.items())]
        for engine_key in sorted(engine_keys - {'calls'}):
            for path in sorted(d for d in derived if PurePosixPath(d).name.startswith(engine_key + '.')):
                members.append(PackageMember(uri(reader, path), 'derived_thread_ndjson', path,
                                             metadata={'engine_thread_key': engine_key}))
        messages = counts['sms'] + counts['mms']
        number = key if key.isdigit() else None
        group_key = ('+1' + key if number and len(key) == 10 else ('+' + key if number and len(key) > 10 else key))
        kind = 'human_conversation' if messages else 'call_log'
        identity = {'conversation_key': key, 'participants': key.split('_') if key != 'unknown' else [],
                    'contact_names': sorted(names), 'engine_thread_keys': sorted(engine_keys),
                    'owner_numbers_dropped': sorted(owners), 'verified_person': False}
        if number and '_' not in key:
            identity['counterpart_phone'] = group_key
        unresolved = []
        if counts['attachments_payload_absent']:
            unresolved.append({'code': 'attachment_payload_absent', 'count': counts['attachments_payload_absent'],
                               'detail': 'The backup names these MMS parts but carries no bytes for them.'})
        if key == 'unknown':
            unresolved.append({'code': 'no_counterparty', 'detail': 'Records with no address or number.'})
        return Package(
            id=stable_id('pkg', container.id, 'sms_backup', key), container_id=container.id, kind=kind,
            group_key=group_key, confidence='probable', members=members, representation='xml_records',
            evidence=[Evidence('sms_backup_participant_set', 'xml_records', key, .85)], identity=identity,
            stats={'record_count': len(distinct), 'records_across_backups': sum(counts[t] for t in _TAGS),
                   'message_count': messages, 'sms': counts['sms'], 'mms': counts['mms'], 'calls': counts['call'],
                   'by_type': {k: n for k, n in counts.items() if k not in _TAGS},
                   'blocked_call_flags': dict(flags), 'first_occurred_at': first, 'last_occurred_at': last,
                   'backups': len(by_file)},
            unresolved=unresolved)
