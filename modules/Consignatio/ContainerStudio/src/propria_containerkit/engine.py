"""One local-first discovery orchestrator, without mutating source files."""
from __future__ import annotations
from collections import defaultdict
from .inventory import scan_storage
from .grouping import group_containers
from .reader import SourceReader
from .models import DiscoveryReport,InventoryRow
from .detectors import detector_for
from .storage import Storage
from .catalog import CatalogIndex,CatalogQuery


def _ai_chats_in_generic(container,reader,packages,issues):
    """Sniff a no-signature container for AI chats by content (detectors/ai_chat.py, ADR-0101).

    When every member belongs to an AI conversation package, the container is an AI-chat export:
    its provider becomes ``ai_chat`` (home ``containers/ai-chats/<platform>/``). When only some do,
    it stays generic, keeps the context-only conversation packages and says the folder is mixed,
    so the owner can split it; nothing is filed under ai-chats on a guess. Auto scans only: an explicit
    ``generic`` scan stays generic.
    Byline: Claude Code · Opus 5.5 · 2026-11-04.
    """
    before=dict(container.metadata)
    ai_packages,ai_issues=detector_for('ai_chat').detect(container,reader)
    if not ai_packages:
        # The detector notes a home even when it finds nothing; a folder without chats carries no ai-chats home.
        container.metadata.clear(); container.metadata.update(before)
        return packages,issues
    covered={m.path for p in ai_packages for m in p.members}
    rest=[m for m in container.members if m not in covered]
    if not rest:
        container.provider='ai_chat'
        container.identity_basis='ai_chat_indexed_name_candidate'
        return packages+ai_packages,[i for i in issues if i.get('code')!='unclassified_source']+ai_issues
    container.metadata.pop('home',None)  # a mixed folder is not filed under ai-chats
    return packages+ai_packages,issues+ai_issues+[{'code':'ai_chats_in_mixed_folder','container_id':container.id,
        'conversations':len(ai_packages),'other_files':len(rest),'paths':rest[:200],
        'detail':f'{len(ai_packages)} candidate AI source file(s) found by name beside {len(rest)} other file(s); '
                 'AI chats are context, never evidence, and file under containers/ai-chats/<platform>/. '
                 'Split the folder or scan the chats with provider ai_chat.'}]


def discover(store:Storage, *,provider:str='auto', inspect_zip:bool=False,
             source_id:str|None=None,keep:list[str]|None=None,
             reader:SourceReader|None=None,root_name:str|None=None)->DiscoveryReport:
    """Scan one storage root read-only, group containers and run each provider detector.

    ``root_name`` defaults to the storage root's folder name and lets a provider-named
    folder (``Facebook Data``) anchor the container on itself.
    """
    rows=scan_storage(store,inspect_zip=inspect_zip)
    source_id=source_id or getattr(store,'identity','storage')
    if root_name is None:
        root_name=getattr(getattr(store,'root',None),'name','') or ''
    grouping=group_containers([r.path for r in rows if r.kind=='file'], provider=provider, source_identity=source_id,
                              root_name=root_name)
    report=DiscoveryReport(containers=grouping.containers,inventory=rows,
                           source_observations=sum(r.kind=='file' for r in rows))
    if grouping.unassigned:
        report.unresolved.append({'code':'unassigned_source_files','count':len(grouping.unassigned),'paths':grouping.unassigned})
    report.unresolved.extend({'code':r.metadata.get('code','archive_inspection_issue'),
                              'path':r.path,'archive_uri':r.archive_uri,
                              'detail':r.metadata} for r in rows if r.kind=='inspection_issue')
    reader=reader or SourceReader(store)
    normalized_keeps={s.strip().casefold() for s in (keep or []) if s.strip()}
    for container in report.containers:
        try:
            packages,issues=detector_for(container.provider).detect(container,reader)
            if container.provider=='generic' and provider=='auto':
                packages,issues=_ai_chats_in_generic(container,reader,packages,issues)
        except Exception as exc:
            report.unresolved.append({'code':'detector_failed','provider':container.provider,'container_id':container.id,'detail':str(exc)})
            continue
        for p in packages:
            names={p.group_key,p.identity.get('counterpart_phone') or ''}|counterpart_names(p)
            if {n.casefold() for n in names if n}&normalized_keeps:
                p.selection='keep'
        report.packages.extend(packages)
        report.unresolved.extend([{**x,'container_id':container.id} for x in issues])
        for p in packages:report.relationships.extend(p.relationships)
    # Same phone number in different export forms (a +number transcript set and an iMessage
    # export folder) are separate containers; link them as candidates and show it as a finding.
    by_number=defaultdict(list)
    for c in report.containers:
        if c.provider=='phone':by_number[c.export_key].append(c)
    for number,group in by_number.items():
        if len(group)<2:continue
        for c in group:
            others=[o for o in group if o.id!=c.id]
            report.relationships.extend({'type':'SAME_CONVERSATION_CANDIDATE','from':c.id,'to':o.id,
                'basis':'same phone number in another export form; contents not compared','confidence':'candidate'}
                for o in others if c.id<o.id)
            report.unresolved.append({'code':'same_number_other_container','container_id':c.id,'number':number,
                'detail':'The same number has another container in this scan (a different export form); '
                         'they may be one conversation. Contents not compared.',
                'paths':[f"{o.id}: {(o.extracted_roots or o.members[:1] or [''])[0]}" for o in others]})
    # Cross-source CONVERSATION matching by exact native thread/group key is a
    # candidate link, never identity/byte-equivalence proof.
    groups=defaultdict(list)
    for p in report.packages:
        if p.kind=='human_conversation':groups[(next(c.provider for c in report.containers if c.id==p.container_id),p.group_key.casefold())].append(p)
    known={(r.get('from'),r.get('to'),r.get('type')) for r in report.relationships}
    for variants in groups.values():
        for i,one in enumerate(variants):
            for other in variants[i+1:]:
                if one.container_id==other.container_id:continue
                rel={'from':one.id,'to':other.id,'type':'SAME_CONVERSATION_CANDIDATE',
                     'basis':'same provider native path/username; account and contents require review',
                     'confidence':'candidate'}
                if (rel['from'],rel['to'],rel['type']) not in known:report.relationships.append(rel)
    return report


def discover_from_catalog(index:CatalogIndex,query:CatalogQuery,*,provider:str='auto',source_id:str='catalog') -> DiscoveryReport:
    """Catalog-only file/filename/record-pointer classification without source reads.

    Can create reviewable package CANDIDATES when path structure suffices, but
    never asserts message contents, completeness, confirmed aliases or hashes.
    """
    from pathlib import PurePosixPath
    import re
    from .models import Package,PackageMember,Evidence
    from .paths import stable_id
    rows=list(index.scan(query))
    groups=group_containers([r.path for r in rows if r.kind=='file'],provider=provider,source_identity=source_id)
    report=DiscoveryReport(containers=groups.containers,inventory=rows,
       source_observations=len(rows),status='catalog_only_candidates')
    by_path=defaultdict(list)
    for row in rows:by_path[row.path].append(row)
    for c in report.containers:
        candidates=defaultdict(list)
        if c.provider=='phone':
            paths=[p for p in c.members if PurePosixPath(p).name in (c.export_key+'.zip',c.export_key+'.txt',c.export_key+'.pdf')]
            candidates[('human_conversation',c.export_key,'multi_representation')]=paths
        elif c.provider=='facebook':
            for path in c.members:
                match=re.search(r'(?:inbox|archived_threads|filtered_threads)/([^/]+)/',path,re.I)
                if not match:continue
                if re.search(r'message_\d+\.json$',path,re.I):rep='json'
                elif re.search(r'message_\d+\.html$',path,re.I):rep='html'
                else:rep='media_fragment'
                candidates[('human_conversation',match.group(1),rep)].append(path)
        elif c.provider=='snapchat':
            # A section index and its subpages are one package (owner 2026-11-09), as in detectors/snapchat.py.
            for path in c.members:
                for section,kind in (('chat_history','human_conversation'),('snap_history','snap_activity')):
                    if re.search(r'/'+section+r'(?:/subpage_.+)?\.html$',path,re.I):
                        candidates[(kind,section,'html')].append(path)
        for (kind,key,representation),members in candidates.items():
            if not members:continue
            report.packages.append(Package(id=stable_id('pkg','catalog_only',c.id,kind,key,representation),
              container_id=c.id,kind=kind,group_key=key,confidence='candidate',
              representation=representation,identity={'source_only':True,'content_not_inspected':True},
              members=[PackageMember(uri=r.uri,role='catalog_candidate',path=r.path,
                 record_pointer=r.record_pointer,sha256=r.sha256,metadata={'sha256_unverified':r.sha256 is None})
                 for path in members for r in by_path[path]],
              evidence=[Evidence('catalog_file_path','catalog',key,.45)],
              unresolved=[{'code':'package_content_unverified','scope':'catalog_only'}]))
    report.unresolved.append({'code':'content_not_inspected',
        'reason':'catalog-only input; byte hashes and package completeness not checked',
        'source_id':source_id})
    if groups.unassigned:report.unresolved.append({'code':'unassigned_source_files','count':len(groups.unassigned),'paths':groups.unassigned})
    return report


def counterpart_names(package) -> set[str]:
    """Names a multi-counterpart package lists in ``stats.counterparts`` (username, label, phone, thread key)."""
    names=set()
    for row in (package.stats or {}).get('counterparts') or []:
        names.update(v for v in (row.get('username'),row.get('label'),row.get('counterpart_phone'),
                                 row.get('conversation_key')) if v)
    return names


def roster(report:DiscoveryReport) -> list[dict]:
    """A row per counterpart/type; user can Keep without reading message content.

    A package holding many counterparts in one file (SMS backup, Snapchat; 2026-11-09) adds a row per entry in
    ``stats.counterparts``; any other conversation package adds one row under its group key.
    """
    people=defaultdict(lambda: {'packages':0,'containers':set(),'representations':set(),'messages':0,'unresolved':0,'selection':set(),'labels':set()})
    for p in report.packages:
        if p.kind!='human_conversation':continue
        listed=p.stats.get('counterparts') or []
        rows=[(c.get('username') or c.get('label') or c.get('conversation_key'),c.get('record_count',0),c) for c in listed] or \
             [(p.group_key,p.stats.get('record_count',p.stats.get('message_count',0)),{})]
        for key,count,row in rows:
            item=people[key]
            item['packages']+=1
            item['containers'].add(p.container_id)
            item['representations'].add(p.representation)
            item['messages']+=count or 0
            item['unresolved']+=len(p.unresolved)
            item['selection'].add(p.selection)
            item['labels'].update(n for n in (row.get('participants') or p.identity.get('participants',[])) if n)
            item['labels'].update(x['display_name'] for x in (row.get('friend_name_signals') or p.identity.get('friend_name_signals',[])) if x.get('display_name'))
    return [{'group_key':k,'package_occurrences':v['packages'],
             'container_occurrences':len(v['containers']),
             'representations':sorted(v['representations']),
             'message_records_observed':v['messages'],
             'unresolved_package_findings':v['unresolved'],
             'selection':sorted(v['selection']),
             'display_name_signals':sorted(v['labels'])}
             for k,v in sorted(people.items())]
