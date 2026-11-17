"""Conservative, provenance-scoped logical container grouping.

A container is *all associated files*, not a ZIP. Unclassified source files stay
visible as unassigned; matching names alone never prove identical bytes/accounts.
"""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath
import re
from .models import Container, Evidence
from .paths import stable_id, safe_key

PHONE = re.compile(r"^(\+\d{8,15})(?=\.|\s*[-(]|$)")
# "+1 (810) 353-3592", "+1 810-353-3592": a formatted E.164 number names the same thread as +18103533592
# (sample scan of vault-v1/Call Data, 2026-11-05; Claude Code · Opus 5.5).
PHONE_FORMATTED = re.compile(r"^\+(\d{1,3})[\s.-]*\(?(\d{3})\)?[\s.-]*(\d{3})[\s.-]*(\d{4})(?=\D|$)")


def phone_of(name: str) -> str | None:
    """The E.164 number a file or folder name starts with (+18103533592 or +1 (810) 353-3592), else None."""
    match = PHONE.match(name)
    if match:
        return match.group(1)
    match = PHONE_FORMATTED.match(name)
    return "+" + "".join(match.groups()) if match else None
# takeout-<stamp>-<job>-<part>.zip|.tgz (or takeout-<stamp>-<part>); stamp plus job names one export.
# A "(copy N)" of a part is the same part (owner, 2026-09-20 bulk-intake requirements 3, 7, 8).
TAKEOUT = re.compile(r"^takeout-(\d{8}T\d{6}Z)(?:-(\d+))?-(\d+)(?:\s*\(copy \d+\))?\.(?:zip|tgz)$", re.I)


def takeout_part(name: str) -> tuple[str, str, int] | None:
    """Return (timestamp stem, set number, part number) for a Takeout multipart ZIP name, else None."""
    m = TAKEOUT.match(name)
    if not m:
        return None
    return m.group(1), m.group(2) or "", int(m.group(3))
# SMS Backup & Restore writes sms-<stamp>.xml and calls-<stamp>.xml; the detector confirms by content
# (owner 2026-11-05: build SMS Backup XML, calls included; Claude Code · Opus 5.5).
SMS_BACKUP = re.compile(r"^(?:sms|calls)-\d{8,}.*\.xml$", re.I)
SNAP_ROOT = re.compile(r"^(mydata~\d+|snap[_ ]?export(?:[ _-].*)?|snapchat_merged|f\d+_snapchat)$", re.I)
FACE_ROOT = re.compile(r"^(?:facebook|meta)[-_].*|^facebook data$", re.I)
ARCHIVES = ('.zip', '.tar', '.tar.gz', '.tgz', '.7z', '.rar')

@dataclass
class GroupingResult:
    containers: list[Container]
    unassigned: list[str]


def _phone_key(path: str) -> tuple[str, str] | None:
    parts = path.split('/')
    for i, part in enumerate(parts):
        number = phone_of(part)
        if number and (part.lower().endswith(('.txt', '.pdf', '.zip', '.html', '.json')) or i < len(parts)-1):
            return '/'.join(parts[:i]), number
    return None


def _dir_prefix(path: str) -> str | None:
    """Return the first path segment when it names a folder or a ZIP, never a loose file.

    A provider root regex must not match a top-level file such as
    ``facebook_reels_usage_information.html`` (found live in vault/v1/Facebook Data, 2026-11-04).
    """
    prefix = path.split('/')[0]
    if '/' in path:
        return prefix
    return prefix[:-4] if prefix.lower().endswith('.zip') else None


SNAP_MARKERS = ('json/chat_history.json', 'html/chat_history.html', 'json/memories_history.json',
                'html/memories_history.html', 'memories/memories.html', 'json/snap_history.json')


def provider_for_root(root_name: str) -> str | None:
    """Name the provider implied by the scanned folder's own name, or None."""
    name = (root_name or '').strip()
    if not name:
        return None
    stem = name[:-4] if name.lower().endswith('.zip') else name
    if FACE_ROOT.match(stem):
        return 'facebook'
    if SNAP_ROOT.match(stem):
        return 'snapchat'
    if stem.lower().startswith('takeout'):
        return 'google_takeout'
    return None


def infer_provider(keys: list[str]) -> str:
    """Infer one provider for a scan from structural signatures; 'generic' when none match."""
    paths = [x.lower() for x in keys]
    # A Takeout is recognized first: phone-named or SMS backup files inside it stay part of it (2026-11-17).
    if any('archive_browser.html' in x or TAKEOUT.match(PurePosixPath(x).name) for x in paths):
        return 'google_takeout'
    if any(_phone_key(x) for x in keys):
        return 'phone'
    if any(SMS_BACKUP.match(PurePosixPath(x).name) for x in keys):
        return 'sms_backup'
    if any(((d := _dir_prefix(x)) and SNAP_ROOT.match(d)) or any(x == m or x.endswith('/' + m) for m in SNAP_MARKERS)
           for x in paths):
        return 'snapchat'
    if any('messages/inbox/' in x or 'archived_threads/' in x or re.search(r'(^|/)message_\d+\.(json|html)$', x) for x in paths):
        return 'facebook'
    if any((d := _dir_prefix(x)) and FACE_ROOT.match(d) for x in paths):
        return 'facebook'
    return 'generic'


def group_containers(keys: list[str], *, provider: str = 'auto', source_identity: str = '',
                     root_name: str = '') -> GroupingResult:
    """Group obvious sources, never pull in unrelated siblings by sharing a parent.

    Explicit provider assumes the supplied root is ONE source except when it has
    multiple matching phone stems or Takeout part series. The URI of the inventory
    root should be passed to source_identity to avoid cross-root ID collisions.
    """
    if provider not in ('auto','phone','google_takeout','snapchat','facebook','ai_chat','sms_backup','generic'):
        raise ValueError('Unknown provider: ' + provider)
    keys = sorted({safe_key(x) for x in keys})
    if not keys:
        return GroupingResult([], [])
    rooted = provider_for_root(root_name) if provider in ('auto', provider_for_root(root_name)) else None
    if rooted and not (rooted == 'google_takeout' and any(TAKEOUT.match(PurePosixPath(k).name) for k in keys)):
        return GroupingResult([_container(rooted, 'root:' + root_name.lower(), sorted(keys), 'provider_named_source_root',
                                          root_name, source_identity)], [])
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    reasons: dict[tuple[str,str], tuple[str,str]] = {}
    assigned: set[str] = set()

    def add(group: str, path: str, prov: str, reason: str, export_key: str):
        item = (prov, group)
        groups[item].append(path)
        reasons[item] = (reason, export_key)
        assigned.add(path)

    # A Takeout stays whole: its parts and its extracted tree are claimed first, so no later pass (phone, SMS
    # backup) pulls a file out of it. Claude Code · Opus · 2026-11-17.
    if provider in ('auto','google_takeout','generic'):
        for path in keys:
            basename=PurePosixPath(path).name
            match=TAKEOUT.match(basename)
            if match:
                # One export = every part sharing stamp and job, wherever in the scan it sits; the
                # folder is recorded per member, never in the key (parts were scattered across vault/v1).
                date, job = match.group(1), match.group(2) or ''
                add('takeout-series:'+date+':'+job, path, 'google_takeout', 'takeout_multipart_filename',
                    date+('-'+job if job else ''))
            elif basename.lower() == 'archive_browser.html' or path.split('/')[0].lower().startswith('takeout'):
                prefix=path.split('/')[0] if '/' in path else (root_name or 'source-root')
                add('takeout-extracted:'+prefix, path, 'google_takeout', 'takeout_extracted_candidate', prefix)

    # Use exact E.164 stem and parent-context for one *whole* phone group.
    if provider in ('auto','phone','generic'):
        for path in keys:
            if path in assigned: continue
            match = _phone_key(path)
            if match:
                parent, phone = match
                add('phone:'+parent+'/'+phone, path, 'phone', 'matching_phone_stem', phone)

    if provider in ('auto','sms_backup','generic'):
        # One container per folder of backups. A backup's one dependent folder goes with it (HARD RULES, Matt
        # 2026-11-16 02:05: never split a file; dependent files stay with their file): the attachments/ folder beside
        # the XMLs (Matt 02:02). There is no .derived/ folder (Matt 2026-11-17 05:49). Claude Code · Opus · 2026-11-17.
        backups = {path for path in keys if SMS_BACKUP.match(PurePosixPath(path).name)}
        backup_folders = {b[:b.rfind('/') + 1] for b in backups}
        for path in keys:
            if path in assigned: continue
            parent = str(PurePosixPath(path).parent)
            attached_to = next((f for f in backup_folders if path.startswith(f + 'attachments/')), None)
            if path in backups or attached_to is not None:
                folder = (attached_to.rstrip('/') or '.') if attached_to is not None else parent
                add('sms_backup:' + folder, path, 'sms_backup', 'sms_backup_filename',
                    root_name if folder == '.' and root_name else PurePosixPath(folder).name or 'source-root')

    if provider in ('auto','snapchat','generic'):
        for path in keys:
            if path in assigned: continue
            stem=_dir_prefix(path)
            if stem and SNAP_ROOT.match(stem):
                # A copy-marked source remains distinct until a later comparison.
                add('snap:'+stem.lower(), path, 'snapchat', 'snapchat_export_stem', stem)

    if provider in ('auto','facebook','generic'):
        for path in keys:
            if path in assigned: continue
            prefix=_dir_prefix(path)
            low=path.lower()
            if prefix and FACE_ROOT.match(prefix):
                add('facebook:'+prefix.lower(), path, 'facebook','facebook_export_root',prefix)
            elif '/messages/inbox/' in '/'+low or '/messages/archived_threads/' in '/'+low or '/archived_threads/' in '/'+low:
                # When scanning a single extracted export without provider root,
                # consider it one source container, not a new one per conversation.
                add('facebook:source-root', path,'facebook','message_export_structure','source-root')
            elif low.startswith(('messages/','your_facebook_activity/','messages.bak.')):
                add('facebook:source-root',path,'facebook','message_export_structure','source-root')

    # If an explicit provider root has ancillary files or a bare archive/JSON,
    # group its remaining files with that provider only when there is one group.
    selected = infer_provider(keys) if provider=='auto' else provider
    if selected in ('facebook','snapchat','google_takeout','sms_backup'):
        relevant_groups = [g for g in groups if g[0] == selected]
        loose = [p for p in keys if p not in assigned]
        if len(relevant_groups) == 1 and (provider != 'auto' or selected in ('facebook','snapchat','sms_backup')):
            group=relevant_groups[0]
            anchored = reasons[group][0] in ('snapchat_export_stem', 'facebook_export_root') and provider == 'auto'
            stem = reasons[group][1].lower()
            inside = [p for p in loose if not anchored or (_dir_prefix(p) or '').lower() == stem]
            outside = [p for p in loose if p not in inside]
            for p in inside: add(group[1],p,selected,reasons[group][0],reasons[group][1])
            # Fix 2026-11-04 (Claude Code · Opus 5.5): files beside the export folder are not part of it.
            for p in outside: add('generic:beside-export',p,'generic','no_provider_signature',root_name or 'source-root')
        elif not relevant_groups and selected in ('facebook','snapchat','google_takeout','sms_backup'):
            for p in loose: add(selected+':source-root',p,selected,'explicit_source_scope','source-root')
    elif provider=='ai_chat' and not groups:
        # AI chats are decided by content (detectors/ai_chat.py), so an explicit scan is one scope.
        for p in keys: add('ai_chat:source-root',p,'ai_chat','explicit_source_scope',root_name or 'source-root')
    elif provider=='generic' and not groups:
        for p in keys: add('generic:source-root',p,'generic','explicit_source_scope',root_name or 'source-root')
    elif provider=='auto' and not groups:
        for p in keys: add('generic:source-root',p,'generic','no_provider_signature',root_name or 'source-root')

    # If explicitly passed phone-only, every unclassified file is intentionally
    # NOT co-opted into a phone group; it stays in unassigned inventory.
    containers=[_container(prov, group, sorted(set(members)), reasons[(prov,group)][0], reasons[(prov,group)][1], source_identity)
                for (prov,group),members in sorted(groups.items())]
    return GroupingResult(containers, sorted(set(keys)-assigned))


def _container(prov: str, group: str, members: list[str], why: str, export_key: str, source_identity: str) -> Container:
    """Build one Container record for a grouped member list, with its evidence rule and confidence."""
    archives = [x for x in members if x.lower().endswith(ARCHIVES)]
    confidence = 'probable' if why in ('matching_phone_stem','takeout_multipart_filename','snapchat_export_stem',
                                       'provider_named_source_root') else 'candidate'
    return Container(
        id=stable_id('ctr', source_identity,prov,group), provider=prov,
        account_id=None, export_key=export_key, confidence=confidence,
        archives=archives, members=members,
        extracted_roots=sorted({x.split('/')[0] for x in members if '/' in x}),
        identity_basis=why, classification='conversation_export' if prov=='phone' else 'export_collection',
        evidence=[Evidence('group_by_'+why, 'inventory', group, .85 if confidence=='probable' else .5)],
        metadata={'source_group':group,'source_identity':source_identity,'membership_count':len(members)})
