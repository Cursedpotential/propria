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
TAKEOUT = re.compile(r"^takeout-(\d{8}T\d{6}Z)-(\d+)-(\d+)(?:\s*\(copy \d+\))?\.zip$", re.I)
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
        match = PHONE.match(part)
        if match and (part.lower().endswith(('.txt', '.pdf', '.zip', '.html', '.json')) or i < len(parts)-1):
            return '/'.join(parts[:i]), match.group(1)
    return None


def infer_provider(keys: list[str]) -> str:
    paths = [x.lower() for x in keys]
    if any(_phone_key(x) for x in keys):
        return 'phone'
    if any('archive_browser.html' in x or TAKEOUT.match(PurePosixPath(x).name) for x in paths):
        return 'google_takeout'
    if any(SNAP_ROOT.match(x.split('/')[0]) or x.startswith(('json/chat_history.json','html/chat_history.html', 'memories/')) or '/memories.html' in x for x in paths):
        return 'snapchat'
    if any('messages/inbox/' in x or 'archived_threads/' in x or re.search(r'message_\d+\.(json|html)$', x) for x in paths):
        return 'facebook'
    if any(FACE_ROOT.match(x.split('/')[0]) for x in paths):
        return 'facebook'
    return 'generic'


def group_containers(keys: list[str], *, provider: str = 'auto', source_identity: str = '') -> GroupingResult:
    """Group obvious sources, never pull in unrelated siblings by sharing a parent.

    Explicit provider assumes the supplied root is ONE source except when it has
    multiple matching phone stems or Takeout part series. The URI of the inventory
    root should be passed to source_identity to avoid cross-root ID collisions.
    """
    if provider not in ('auto','phone','google_takeout','snapchat','facebook','generic'):
        raise ValueError('Unknown provider: ' + provider)
    keys = sorted({safe_key(x) for x in keys})
    if not keys:
        return GroupingResult([], [])
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    reasons: dict[tuple[str,str], tuple[str,str]] = {}
    assigned: set[str] = set()

    def add(group: str, path: str, prov: str, reason: str, export_key: str):
        item = (prov, group)
        groups[item].append(path)
        reasons[item] = (reason, export_key)
        assigned.add(path)

    # Use exact E.164 stem and parent-context for one *whole* phone group.
    if provider in ('auto','phone','generic'):
        for path in keys:
            match = _phone_key(path)
            if match:
                parent, phone = match
                add('phone:'+parent+'/'+phone, path, 'phone', 'matching_phone_stem', phone)

    if provider in ('auto','google_takeout','generic'):
        for path in keys:
            if path in assigned: continue
            basename=PurePosixPath(path).name
            match=TAKEOUT.match(basename)
            if match:
                parent=path.rpartition('/')[0]
                date, batch, _part=match.groups()
                add('takeout-series:'+parent+':'+date+':'+batch, path, 'google_takeout', 'takeout_multipart_filename', date+'-'+batch)
            elif basename.lower() == 'archive_browser.html' or path.split('/')[0].lower().startswith('takeout'):
                prefix=path.split('/')[0] if '/' in path else 'source'
                add('takeout-extracted:'+prefix, path, 'google_takeout', 'takeout_extracted_candidate', prefix)

    if provider in ('auto','snapchat','generic'):
        for path in keys:
            if path in assigned: continue
            prefix=path.split('/')[0]
            stem=prefix[:-4] if prefix.lower().endswith('.zip') else prefix
            if SNAP_ROOT.match(stem):
                # A copy-marked source remains distinct until a later comparison.
                add('snap:'+stem.lower(), path, 'snapchat', 'snapchat_export_stem', stem)

    if provider in ('auto','facebook','generic'):
        for path in keys:
            if path in assigned: continue
            prefix=path.split('/')[0]
            low=path.lower()
            if FACE_ROOT.match(prefix):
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
    if selected in ('facebook','snapchat','google_takeout'):
        relevant_groups = [g for g in groups if g[0] == selected]
        loose = [p for p in keys if p not in assigned]
        if len(relevant_groups) == 1 and (provider != 'auto' or selected in ('facebook','snapchat')):
            group=relevant_groups[0]
            for p in loose: add(group[1],p,selected,reasons[group][0],reasons[group][1])
        elif not relevant_groups and selected in ('facebook','snapchat','google_takeout'):
            for p in loose: add(selected+':source-root',p,selected,'explicit_source_scope','source-root')
    elif provider=='generic' and not groups:
        for p in keys: add('generic:source-root',p,'generic','explicit_source_scope','source-root')

    # If explicitly passed phone-only, every unclassified file is intentionally
    # NOT co-opted into a phone group; it stays in unassigned inventory.
    containers=[]
    for (prov,group),members in sorted(groups.items()):
        why,export_key = reasons[(prov,group)]
        members = sorted(set(members))
        archives = [x for x in members if x.lower().endswith(ARCHIVES)]
        confidence = 'probable' if why in ('matching_phone_stem','takeout_multipart_filename','snapchat_export_stem') else 'candidate'
        containers.append(Container(
            id=stable_id('ctr', source_identity,prov,group), provider=prov,
            account_id=None, export_key=export_key, confidence=confidence,
            archives=archives, members=members,
            extracted_roots=sorted({x.split('/')[0] for x in members if '/' in x}),
            identity_basis=why, classification='conversation_export' if prov=='phone' else 'export_collection',
            evidence=[Evidence('group_by_'+why, 'inventory', group, .85 if confidence=='probable' else .5)],
            metadata={'source_group':group,'source_identity':source_identity,'membership_count':len(members)}
        ))
    return GroupingResult(containers, sorted(set(keys)-assigned))
