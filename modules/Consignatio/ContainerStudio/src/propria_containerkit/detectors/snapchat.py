"""Snapchat per-user record packages and independent HTML, Snap and Memories indexes.

A giant shared JSON file is never split physically. Separate HTML and JSON
occurrences remain separate representation packages and can be compared later.
"""
from __future__ import annotations
from collections import defaultdict
from pathlib import PurePosixPath
import json
import re
from ..htmlrefs import parse_html_refs, relative_target
from ..models import Evidence, Package, PackageMember
from ..paths import stable_id
from .base import uri

USERNAME_PAGE=re.compile(r'(?:^|/)(?:chat_history|snap_history)/subpage_([^/]+)\.html$',re.I)
# The 2025 export links each per-user page from a button: onclick="window.location.href = 'chat_history/subpage_x.html';"
# (Snap_Export_2025-04-25 gave 0 packages without this, 2026-11-05; Claude Code · Opus 5.5).
ONCLICK_HREF=re.compile(r"location\.href\s*=\s*[\"']([^\"']+)[\"']",re.I)


def _links(body:str):
    """Every href in a page, plus the targets of onclick location.href buttons."""
    for tag,attr,ref in parse_html_refs(body):
        if attr=='href':yield ref
    for match in ONCLICK_HREF.finditer(body):
        yield match.group(1)


def _section(path:str, section:str)->bool:
    return path.lower().endswith('/'+section.lower()) or path.lower()==section.lower()


def _resolve_expected(target:str,keys:set[str])->dict:
    if target in keys: return {'status':'verified_path_present','target':target,'observed_path':target}
    basename=PurePosixPath(target).name
    elsewhere=[k for k in keys if PurePosixPath(k).name==basename]
    if elsewhere:
        return {'status':'found_elsewhere_candidate','target':target,'candidates':elsewhere[:15]}
    return {'status':'unresolved_in_scoped_inventory','target':target,'scoped':True}


class SnapchatDetector:
    name='snapchat'
    version='1.0.0'
    capabilities={'package_kinds':['human_conversation','snap_activity','media_collection'],
      'indexes':['index.html','html/chat_history.html','html/snap_history.html','memories/memories.html'],
      'shared_json_record_pointers':True,'html_json_separate':True, 'auto_rules':False}

    def detect(self,container,reader):
        keys=set(container.members);packages=[];issues=[];account_candidates=[]
        for path in sorted(keys):
            if _section(path,'json/account.json'):
                try:
                    obj=reader.json(path)
                    account=(obj.get('Basic Information') or {})
                    ident=account.get('Username')
                    if ident:account_candidates.append({'username':ident,'name':account.get('Name'), 'source':path})
                except Exception as exc:issues.append({'code':'account_json_unreadable','path':path,'detail':str(exc)})
        if account_candidates:
            names={v['username'] for v in account_candidates}
            if len(names)==1:
                container.account_id=next(iter(names))
                container.identity_basis='account.json username'
            else:
                issues.append({'code':'conflicting_account_ids','candidates':account_candidates})
            container.metadata['account_candidates']=account_candidates

        # A friend-list entry alone is NOT a conversation and NOT proof of identity equivalence.
        friend_names={}
        for path in sorted(keys):
            if _section(path,'json/friends.json'):
                try:
                    data=reader.json(path)
                    for section in ('Friends','Deleted Friends','Blocked Users','Friend Requests Sent'):
                        for item in (data.get(section) or []):
                            user=item.get('Username')
                            if user and item.get('Display Name'):
                                friend_names.setdefault(user,[]).append({'display_name':item['Display Name'],'source':path,'section':section})
                except Exception as exc:issues.append({'code':'friends_unreadable','path':path,'detail':str(exc)})

        # Shared username-keyed JSON: make *one inner package per username*, per representation.
        for path in sorted(keys):
            kind=None
            if _section(path,'json/chat_history.json'):kind='human_conversation'
            if _section(path,'json/snap_history.json'):kind='snap_activity'
            if kind is None:continue
            try:
                doc=reader.json(path)
                if not isinstance(doc,dict):raise ValueError('expected username-keyed JSON object')
                for username,records in doc.items():
                    if not isinstance(records,list):
                        issues.append({'code':'unexpected_records_type','source':path,'group_key':username})
                        continue
                    pointer='/'+str(username).replace('~','~0').replace('/','~1')
                    member=PackageMember(uri(reader,path),'json_record_group',path,record_pointer='json:'+pointer,
                                         metadata={'record_count':len(records)})
                    packages.append(Package(id=stable_id('pkg',container.id,kind,username,'json',path),
                       container_id=container.id,kind=kind,group_key=username,confidence='probable',
                       members=[member],representation='json',
                       identity={'counterpart_username':username,'friend_name_signals':friend_names.get(username,[]),'account_id':container.account_id},
                       stats={'record_count':len(records),'timestamp_first':min((r.get('Created(microseconds)') for r in records if isinstance(r,dict) and r.get('Created(microseconds)') is not None),default=None),
                              'timestamp_last':max((r.get('Created(microseconds)') for r in records if isinstance(r,dict) and r.get('Created(microseconds)') is not None),default=None)},
                       evidence=[Evidence('username_keyed_export_json',path,username,.9)]))
            except Exception as exc: issues.append({'code':'json_unreadable_or_too_large','path':path,'detail':str(exc),'needs_streaming_or_recovery':True})

        # The export-level index catalogs expected section docs, not actual source bytes.
        for path in sorted(keys):
            if PurePosixPath(path).name.lower()!='index.html':continue
            # only index at export root, not nested unrelated HTML index
            if len(PurePosixPath(path).parts)>3:continue
            try:
                body=reader.text(path)
                if body.count('\x00')>max(10,len(body)//4):raise ValueError('NUL-filled HTML')
                base=path.rpartition('/')[0]
                expected=set()
                for tag,attr,ref in parse_html_refs(body):
                    if attr!='href':continue
                    target=relative_target(ref,base_dir=base)
                    if target and '/html/' in '/'+target:expected.add(target)
                statuses=[_resolve_expected(t,keys) for t in sorted(expected)]
                missing=[s for s in statuses if s['status']=='unresolved_in_scoped_inventory']
                if missing:issues.append({'code':'root_index_references_unresolved','index':path,'expected_count':len(expected),'unresolved_count':len(missing),'references':missing,'scoped':True})
                container.metadata.setdefault('index_summary',[]).append({'source':path,'kind':'root_sections','expected_count':len(expected),'unresolved_count':len(missing)})
            except Exception as exc:issues.append({'code':'root_index_unreadable','path':path,'detail':str(exc)})

        # Each chat_history or snap_history HTML index points to per-user pages.
        for path in sorted(keys):
            for section, kind in [('chat_history','human_conversation'),('snap_history','snap_activity')]:
                if not _section(path,'html/'+section+'.html'):continue
                try:
                    body=reader.text(path)
                    if body.count('\x00')>max(10,len(body)//4):raise ValueError('NUL-filled HTML')
                    base=path.rpartition('/')[0]
                    expected={}
                    for ref in _links(body):
                        p=relative_target(ref,base_dir=base)
                        if not p:continue
                        m=USERNAME_PAGE.search(p)
                        if m and '/'+section.lower()+'/' in '/'+p.lower(): expected[p]=m.group(1)
                    missing=[];relocated=[]
                    for target,username in sorted(expected.items()):
                        state=_resolve_expected(target,keys)
                        if state['status']=='unresolved_in_scoped_inventory':
                            missing.append(state)
                        elif state['status']=='found_elsewhere_candidate':relocated.append(state)
                        if target in keys:
                            packages.append(Package(id=stable_id('pkg',container.id,kind,username,'html',target),
                              container_id=container.id,kind=kind,group_key=username,confidence='probable',
                              members=[PackageMember(uri(reader,target),'html_conversation_page' if kind=='human_conversation' else 'html_activity_page',target)],
                              representation='html',identity={'counterpart_username':username,'friend_name_signals':friend_names.get(username,[]),'account_id':container.account_id},
                              evidence=[Evidence('subpage_href',path,target,.95)]))
                    container.metadata.setdefault('index_summary',[]).append({'source':path,'kind':section,'expected_count':len(expected),'present_count':len(expected)-len(missing)-len(relocated),'unresolved_count':len(missing),'relocated_candidates':len(relocated)})
                    if missing or relocated:
                        issues.append({'code':'subpages_unresolved_in_scope','index':path,'kind':section,'expected_count':len(expected),'unresolved_count':len(missing),'relocated_candidates':len(relocated),'references':missing,'relocated':relocated,'scoped':True})
                except Exception as exc:issues.append({'code':'subpage_index_unreadable','source':path,'detail':str(exc)})

        # Memories is a separate media_collection, not automatically a human conversation.
        for path in sorted(keys):
            if not _section(path,'memories/memories.html'):continue
            try:
                body=reader.text(path)
                if body.count('\x00')>max(10,len(body)//4):raise ValueError('NUL-filled HTML (potential corruption)')
                base=path.rpartition('/')[0]
                expected=[]
                for tag,attr,ref in parse_html_refs(body):
                    if (tag in ('img','video','source') and attr=='src'):
                        target=relative_target(ref,base_dir=base)
                        if target and target not in expected:expected.append(target)
                members=[PackageMember(uri(reader,path),'memories_index',path)]
                missing=[];relocated=[];physical=0
                for target in expected:
                    state=_resolve_expected(target,keys)
                    if state['status']=='verified_path_present':
                        physical+=1;members.append(PackageMember(uri(reader,target),'memory_media',target))
                    elif state['status']=='found_elsewhere_candidate':
                        relocated.append(state)
                    else:missing.append(state)
                issues.append({'code':'memories_index_coverage','index':path,'expected_count':len(expected),'present_count':physical,'unresolved_count':len(missing),'relocated_candidates':len(relocated),'references':missing,'relocated':relocated,'scoped':True})
                packages.append(Package(id=stable_id('pkg',container.id,'memories',path),container_id=container.id,
                  kind='media_collection',group_key='memories',confidence='probable',members=members,representation='html_indexed_media',
                  identity={'account_id':container.account_id},stats={'expected_count':len(expected),'present_in_scope':physical,'unresolved_in_scope':len(missing),'found_elsewhere_candidates':len(relocated)},
                  evidence=[Evidence('memories_html_img_video_src',path,str(len(expected)),.95)],unresolved=missing+relocated))
            except Exception as exc:issues.append({'code':'memories_index_unreadable','path':path,'detail':str(exc),'integrity_state':'malformed_or_unreadable'})

        # Connect same counterpart/type in separate HTML and JSON representations
        groups=defaultdict(list)
        for pkg in packages:groups[(pkg.kind,pkg.group_key)].append(pkg)
        for related in groups.values():
            for i,one in enumerate(related):
                for two in related[i+1:]:
                    if one.representation==two.representation:continue
                    rel={'type':'SAME_CONVERSATION' if one.kind=='human_conversation' else 'SAME_ACTIVITY_GROUP',
                         'from':one.id,'to':two.id,'confidence':'candidate',
                         'basis':'same_username_and_source_container; record_content_not_yet_compared'}
                    one.relationships.append(rel)
        return packages,issues
