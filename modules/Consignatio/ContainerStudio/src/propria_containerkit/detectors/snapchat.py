"""Snapchat export detector: the whole export (JSON, HTML, subpages, Memories, media) is ONE package.

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; ``docs/OWNER-RULES.md``).
> A detector reads a file, fingerprints it, says what it is and recommends a package, then stops. It never splits
> a file, never extracts members, never stores normalized messages, parsed text or chunks. One source file or one
> export is one package.

The export's sections (``json/chat_history.json``, ``html/chat_history.html`` and its subpages, ``snap_history``,
``memories/``) are recognized from their paths and named in the package fingerprint; they are not packages. No
JSON record is read: no usernames, friend names or record counts are stored. The account username is read from a
bounded prefix of ``json/account.json`` (export identity, not a record). The export's own HTML indexes are checked
against the files present (completeness findings that name missing or moved pages), as before.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5: one package per export; replaces one package per JSON
> file, per HTML section and for Memories, and the per-username counterpart rows; version 2.0.0)._
"""
from __future__ import annotations
from pathlib import PurePosixPath
import re
from ..htmlrefs import parse_html_refs, relative_target
from ..models import Evidence, Package
from ..paths import stable_id
from .base import RULE, head, whole_members

USERNAME_PAGE=re.compile(r'(?:^|/)(?:chat_history|snap_history)/subpage_([^/]+)\.html$',re.I)
# The 2025 export links each per-user page from a button: onclick="window.location.href = 'chat_history/subpage_x.html';"
# (Snap_Export_2025-04-25 gave 0 packages without this, 2026-11-05; Claude Code · Opus 5.5).
ONCLICK_HREF=re.compile(r"location\.href\s*=\s*[\"']([^\"']+)[\"']",re.I)
ACCOUNT_USERNAME=re.compile(rb'"Username"\s*:\s*"([^"\\]{1,100})"')
SECTIONS={'json/chat_history.json':'chat_history_json','html/chat_history.html':'chat_history_html',
          'json/snap_history.json':'snap_history_json','html/snap_history.html':'snap_history_html',
          'memories/memories.html':'memories_html','json/memories_history.json':'memories_history_json',
          'json/account.json':'account_json','json/friends.json':'friends_json','index.html':'export_index'}


def _links(body:str):
    """Every href in a page, plus the targets of onclick location.href buttons."""
    for tag,attr,ref in parse_html_refs(body):
        if attr=='href':yield ref
    for match in ONCLICK_HREF.finditer(body):
        yield match.group(1)


def _section(path:str, section:str)->bool:
    """True when ``path`` is the export file ``section`` (``json/chat_history.json``), at any depth."""
    return path.lower().endswith('/'+section.lower()) or path.lower()==section.lower()


def _resolve_expected(target:str,keys:set[str])->dict:
    """Say whether a page the export's index links is present, present elsewhere in scope, or missing."""
    if target in keys: return {'status':'verified_path_present','target':target,'observed_path':target}
    basename=PurePosixPath(target).name
    elsewhere=[k for k in keys if PurePosixPath(k).name==basename]
    if elsewhere:
        return {'status':'found_elsewhere_candidate','target':target,'candidates':elsewhere[:15]}
    return {'status':'unresolved_in_scoped_inventory','target':target,'scoped':True}


def _role(path:str)->str:
    """Name a member's role from its path: a known export section, a subpage, Memories media or export_file."""
    for section,role in SECTIONS.items():
        if _section(path,section):return role
    if USERNAME_PAGE.search(path):return 'html_subpage'
    if '/memories/' in '/'+path.lower():return 'memory_media'
    return 'export_file'


class SnapchatDetector:
    name='snapchat'
    version='2.0.0'
    capabilities={'package_kinds':['human_conversation','export_collection'],'packages':'one_per_export',
      'indexes':['index.html','html/chat_history.html','html/snap_history.html','memories/memories.html'],
      'reads':'names_bounded_account_prefix_and_export_indexes','auto_rules':False,'rule':RULE}

    def detect(self,container,reader):
        """Recommend one package holding the whole Snapchat export; sections and index coverage are metadata only.

        HARD RULE (Matt, 2026-11-16; ``docs/OWNER-RULES.md``): detect, fingerprint, recommend, stop. No split, no
        extraction, no stored messages, parsed text or chunks; one export is one package.

        Inputs: the candidate container and a read-only reader. Output: ([one package], findings). Members are every
        file of the container, whole. ``identity.fingerprint.sections`` names the export sections present. Reads the
        first bytes of ``json/account.json`` for the account username and the export's HTML indexes for coverage
        findings; never a chat or snap record. Sets ``container.account_id`` when one username is found.
        """
        keys=set(container.members);issues=[];accounts=set()
        if not keys:
            return [],[]
        for path in sorted(k for k in keys if _section(k,'json/account.json')):
            try:
                found=ACCOUNT_USERNAME.search(head(reader,path))
                if found:accounts.add(found.group(1).decode('utf-8','replace'))
            except Exception as exc:issues.append({'code':'account_json_unreadable','path':path,'detail':str(exc)})
        if len(accounts)==1:
            container.account_id=next(iter(accounts))
            container.identity_basis='account.json username (bounded prefix)'
        elif accounts:
            issues.append({'code':'conflicting_account_ids','candidates':sorted(accounts)})
        if accounts:container.metadata['account_candidates']=sorted(accounts)

        index_summary=[]
        # The export-level index catalogs expected section docs, not actual source bytes.
        for path in sorted(k for k in keys if PurePosixPath(k).name.lower()=='index.html' and len(PurePosixPath(k).parts)<=3):
            try:
                body=reader.text(path)
                if body.count('\x00')>max(10,len(body)//4):raise ValueError('NUL-filled HTML')
                base=path.rpartition('/')[0]
                expected=set()
                for _tag,attr,ref in parse_html_refs(body):
                    if attr!='href':continue
                    target=relative_target(ref,base_dir=base)
                    if target and '/html/' in '/'+target:expected.add(target)
                missing=[s for s in (_resolve_expected(t,keys) for t in sorted(expected)) if s['status']=='unresolved_in_scoped_inventory']
                if missing:issues.append({'code':'root_index_references_unresolved','index':path,'expected_count':len(expected),'unresolved_count':len(missing),'references':missing,'scoped':True})
                index_summary.append({'source':path,'kind':'root_sections','expected_count':len(expected),'unresolved_count':len(missing)})
            except Exception as exc:issues.append({'code':'root_index_unreadable','path':path,'detail':str(exc)})

        # Each chat_history or snap_history HTML index links its subpages; a missing subpage is a finding.
        for path in sorted(keys):
            for section in ('chat_history','snap_history'):
                if not _section(path,'html/'+section+'.html'):continue
                try:
                    body=reader.text(path)
                    if body.count('\x00')>max(10,len(body)//4):raise ValueError('NUL-filled HTML')
                    base=path.rpartition('/')[0]
                    expected=set()
                    for ref in _links(body):
                        p=relative_target(ref,base_dir=base)
                        if p and USERNAME_PAGE.search(p) and '/'+section.lower()+'/' in '/'+p.lower():expected.add(p)
                    states=[_resolve_expected(t,keys) for t in sorted(expected)]
                    missing=[s for s in states if s['status']=='unresolved_in_scoped_inventory']
                    relocated=[s for s in states if s['status']=='found_elsewhere_candidate']
                    index_summary.append({'source':path,'kind':section,'expected_count':len(expected),'present_count':len(expected)-len(missing)-len(relocated),'unresolved_count':len(missing),'relocated_candidates':len(relocated)})
                    if missing or relocated:
                        # Counts only: subpage file names carry usernames, which the detector must not store.
                        issues.append({'code':'subpages_unresolved_in_scope','index':path,'kind':section,'expected_count':len(expected),'unresolved_count':len(missing),'relocated_candidates':len(relocated),'scoped':True})
                except Exception as exc:issues.append({'code':'subpage_index_unreadable','source':path,'detail':str(exc)})

        # Memories index coverage: how many linked media files are present in scope.
        for path in sorted(k for k in keys if _section(k,'memories/memories.html')):
            try:
                body=reader.text(path)
                if body.count('\x00')>max(10,len(body)//4):raise ValueError('NUL-filled HTML (potential corruption)')
                base=path.rpartition('/')[0]
                expected=[]
                for tag,attr,ref in parse_html_refs(body):
                    if tag in ('img','video','source') and attr=='src':
                        target=relative_target(ref,base_dir=base)
                        if target and target not in expected:expected.append(target)
                states=[_resolve_expected(t,keys) for t in expected]
                missing=[s for s in states if s['status']=='unresolved_in_scoped_inventory']
                relocated=[s for s in states if s['status']=='found_elsewhere_candidate']
                physical=sum(s['status']=='verified_path_present' for s in states)
                issues.append({'code':'memories_index_coverage','index':path,'expected_count':len(expected),'present_count':physical,'unresolved_count':len(missing),'relocated_candidates':len(relocated),'references':missing,'relocated':relocated,'scoped':True})
                index_summary.append({'source':path,'kind':'memories','expected_count':len(expected),'present_count':physical,'unresolved_count':len(missing)})
            except Exception as exc:issues.append({'code':'memories_index_unreadable','path':path,'detail':str(exc),'integrity_state':'malformed_or_unreadable'})
        if index_summary:container.metadata['index_summary']=index_summary

        members,fingerprint=whole_members(reader,keys,_role)
        sections=sorted({m.role for m in members if m.role in SECTIONS.values()})
        fingerprint.update({'format':'snapchat_export','signature':'snapchat_export_section_paths','sections':sections})
        chats=any(s.startswith('chat_history') for s in sections)
        package=Package(id=stable_id('pkg',container.id,'snapchat','export'),container_id=container.id,
            kind='human_conversation' if chats else 'export_collection',group_key=container.export_key,
            confidence='probable' if sections else 'candidate',members=members,representation='mixed',
            identity={'account_id':container.account_id,'export':container.export_key,'fingerprint':fingerprint},
            stats={'files':fingerprint['files'],'bytes':fingerprint['bytes'],'sections':len(sections),
                   'subpages':sum(m.role=='html_subpage' for m in members),
                   'memory_media_files':sum(m.role=='memory_media' for m in members)},
            evidence=[Evidence('snapchat_export_section_paths',container.export_key,','.join(sections),.9 if sections else .5)],
            unresolved=[i for i in issues if i.get('code') in ('subpages_unresolved_in_scope','root_index_references_unresolved')])
        return [package],issues
