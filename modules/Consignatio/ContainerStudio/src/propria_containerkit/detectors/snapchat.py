"""Snapchat export detector: the export is the candidate container; each file or folder, with its dependents, is a package.

> **HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``).** 1. **Never split a file**: one file is never cut
> into several packages or turned into many files. 2. **Dependent files stay with their file**: a package is a file
> plus the files and folders that depend on it. A detector reads names and headers, recommends candidates and stops;
> Matt reshapes them at approval.

Candidate packages follow dependency boundaries, read from file and folder names only:

- **Each file in ``json/`` or ``html/``** is its own package. ``json/chat_history.json`` is ONE package: one file,
  never cut into per-counterpart record ranges.
- **An HTML page with its folder of subpages** is one package: ``html/chat_history.html`` with ``html/chat_history/``,
  ``html/snap_history.html`` with ``html/snap_history/`` (the page links them; the subpages depend on it).
- **Every other folder** (``memories/`` with ``memories.html`` and its media, ``chat_media/``) is one package.
- **A loose file** in the export root (``index.html``) is its own package; **a ZIP** is one whole package. Its directory
  and navigation indexes can be verified without extracting or opening chat records.

No JSON record is read: no usernames, friend names or record counts are stored. The account username is read from a
bounded prefix of ``json/account.json`` (export identity, not a record). The export's own HTML indexes are checked
against the files present; those completeness findings carry counts, never the username-bearing subpage names.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (S5: no record read, bounded account prefix, counts-only findings;
> S5b: one candidate package per file or folder with its dependents; version 3.0.0)._
"""
from __future__ import annotations
from pathlib import PurePosixPath
import re
from ..htmlrefs import parse_html_refs, relative_target
from ..models import Evidence, Package
from ..paths import stable_id
from .base import (RULE, archive_reference_coverage, export_root, head, is_archive, extracted_form_findings, label_of,
                   reference_coverage, unique_root, whole_members)

USERNAME_PAGE=re.compile(r'(?:^|/)(?:chat_history|snap_history)/subpage_([^/]+)\.html$',re.I)
# The 2025 export links each per-user page from a button: onclick="window.location.href = 'chat_history/subpage_x.html';"
# (Snap_Export_2025-04-25 gave 0 packages without this, 2026-11-05; Claude Code · Opus 5.5).
ONCLICK_HREF=re.compile(r"location\.href\s*=\s*[\"']([^\"']+)[\"']",re.I)
ACCOUNT_USERNAME=re.compile(rb'"Username"\s*:\s*"([^"\\]{1,100})"')
#: Export folders whose files are each their own package (one section per file).
SECTION_DIRS=('json','html')
SECTIONS={'json/chat_history.json':'chat_history_json','html/chat_history.html':'chat_history_html',
          'json/snap_history.json':'snap_history_json','html/snap_history.html':'snap_history_html',
          'memories/memories.html':'memories_html','json/memories_history.json':'memories_history_json',
          'json/account.json':'account_json','json/friends.json':'friends_json','index.html':'export_index'}
NAVIGATION_INDEXES = ('html/chat_history.html', 'html/snap_history.html', 'memories/memories.html')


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
    """Name a member's role from its path: a known export section, a subpage, Memories media, an archive or export_file."""
    for section,role in SECTIONS.items():
        if _section(path,section):return role
    if USERNAME_PAGE.search(path):return 'html_subpage'
    if '/memories/' in '/'+path.lower():return 'memory_media'
    if is_archive(path):return 'export_archive'
    return 'export_file'


def _kind(key:str)->str:
    """Package kind from the candidate's key name: chat history, snap history, Memories, or unresolved for Matt to name."""
    name=PurePosixPath(key.rstrip('/')).name.lower()
    if name.startswith('chat_history'):return 'human_conversation'
    if name.startswith('snap_history'):return 'snap_activity'
    if name.startswith('memories'):return 'media_collection'
    return 'unresolved'


def export_root_of(paths, fallback: str = '') -> str:
    """The export folder prefix, read from where the section folders sit: the folder holding ``json/`` or ``html/``
    files, or ``memories/memories.html``. ``fallback`` (``base.export_root``) when they disagree or there are none.
    Pure; names only."""
    roots=[]
    for path in paths:
        parts=path.split('/')
        if len(parts)>=2 and (parts[-2].lower() in SECTION_DIRS or
                              (parts[-2].lower()=='memories' and parts[-1].lower()=='memories.html')):
            roots.append('/'.join(parts[:-2])+('/' if len(parts)>2 else ''))
    return unique_root(roots,fallback)


def boundaries(paths, fallback_root: str = '') -> dict[str, dict]:
    """Group a Snapchat export's paths into candidate packages along dependency boundaries, from names only.

    HARD RULES (Matt, 2026-11-16 02:05): never split a file; dependent files stay with their file.

    Inputs: every member path of one candidate container and the container's export root (``base.export_root``),
    used when the section folders do not name one (``export_root_of``). Output: ``{key: {'kind', 'group',
    'paths'}}``; ``group`` is ``file`` (one file of ``json/`` or ``html/``), ``page`` (an HTML page with its
    same-named folder), ``folder``, ``loose`` or ``archive``. Every path lands in exactly one candidate. Pure: reads
    no file. Used by ``detect`` and by catalog-only discovery, so both agree.
    """
    paths=sorted(set(paths))
    root=export_root_of(paths,fallback_root)
    out: dict[str, dict] = {}
    folders={p[:i+1] for p in paths for i,ch in enumerate(p) if ch=='/'}
    # An HTML page whose same-named folder exists owns that folder (chat_history.html + chat_history/); outermost wins.
    pages={p[:-5]+'/':p for p in paths if p.lower().endswith('.html') and p[:-5]+'/' in folders}
    order=sorted(pages,key=len)
    for path in paths:
        if is_archive(path):
            out[path]={'kind':'unresolved','group':'archive','paths':[path]}
            continue
        owner=next((pages[d] for d in order if path.startswith(d)),None)
        if owner is None and path in pages.values():
            owner=path
        if owner:
            out.setdefault(owner,{'kind':_kind(owner),'group':'page','paths':[owner]})['paths'].append(path)
            continue
        base=root if root and path.startswith(root) else ''
        parts=path[len(base):].split('/')
        if len(parts)==1:
            out[path]={'kind':'unresolved','group':'loose','paths':[path]}
        elif parts[0].lower() in SECTION_DIRS and len(parts)==2:
            out[path]={'kind':_kind(path.rsplit('.',1)[0]),'group':'file','paths':[path]}
        else:
            depth=2 if parts[0].lower() in SECTION_DIRS else 1
            folder=base+'/'.join(parts[:depth])+'/'
            out.setdefault(folder,{'kind':_kind(folder),'group':'folder','paths':[]})['paths'].append(path)
    for item in out.values():
        item['paths']=sorted(set(item['paths']))
    return out


class SnapchatDetector:
    name='snapchat'
    version='3.0.0'
    capabilities={'package_kinds':['human_conversation','snap_activity','media_collection','unresolved'],
      'packages':'one_per_file_or_folder_with_its_dependents',
      'indexes':['index.html','html/chat_history.html','html/snap_history.html','memories/memories.html'],
      'reads':'names_bounded_account_prefix_zip_directory_and_export_indexes','auto_rules':False,'rule':RULE}

    def detect(self,container,reader):
        """Recommend one candidate package per Snapchat file or folder with its dependents; index coverage as findings.

        HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): never split a file; dependent files stay with
        their file. Candidates only: Matt reshapes them at approval. ``json/chat_history.json`` is one package.

        Inputs: the candidate container and a read-only reader. Output: (packages, findings). Members are whole
        files. Reads the first bytes of ``json/account.json`` for the account username and the export's HTML indexes
        for coverage findings (counts only); never a chat or snap record. Sets ``container.account_id`` when one
        username is found and ``container.metadata['index_summary']``. Writes no source.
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
                states=[_resolve_expected(t,keys) for t in sorted(expected)]
                missing=[s for s in states if s['status']=='unresolved_in_scoped_inventory']
                relocated=[s for s in states if s['status']=='found_elsewhere_candidate']
                if missing or relocated:
                    issues.append({'code':'root_index_references_unresolved','index':path,'expected_count':len(expected),
                                   'unresolved_count':len(missing),'relocated_candidates':len(relocated),'references':missing,'scoped':True})
                index_summary.append({'source':path,'kind':'root_sections','expected_count':len(expected),
                                      'present_count':len(expected)-len(missing)-len(relocated),
                                      'unresolved_count':len(missing),'relocated_candidates':len(relocated)})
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

        root=export_root_of(keys,export_root(container))
        page_findings={i.get('index'):i for i in issues if i.get('code')=='subpages_unresolved_in_scope'}
        packages=[]
        for key,group in sorted(boundaries(keys,root).items()):
            members,fingerprint=whole_members(reader,group['paths'],_role)
            rel=key[len(root):] if root and key.startswith(root) else key
            sections=sorted({m.role for m in members if m.role in SECTIONS.values()})
            fingerprint.update({'format':'snapchat_'+group['group'],'signature':'snapchat_export_section_paths',
                                'sections':sections})
            label=rel.rstrip('/')
            coverage = reference_coverage(scope='package')
            if group['group'] == 'archive':
                coverage = archive_reference_coverage(reader, key, lambda p:
                    any(_section(p, section) for section in NAVIGATION_INDEXES)
                    or (_section(p, 'index.html') and p.count('/') <= 1),
                    extra_refs=lambda body: (m.group(1) for m in ONCLICK_HREF.finditer(body)))
                if coverage['state'] != 'not_verified':
                    issues.append({'code':'snapchat_archive_reference_coverage', 'archive':key, **coverage})
            packages.append(Package(id=stable_id('pkg',container.id,'snapchat',group['group'],rel),
                container_id=container.id,kind=group['kind'],group_key=label_of(key),
                confidence='probable' if sections else 'candidate',members=members,
                representation={'file':PurePosixPath(key).suffix.lstrip('.').lower() or 'file','page':'html',
                                'folder':'folder','loose':'file','archive':'archive'}[group['group']],
                identity={'account_id':container.account_id,'export':container.export_key,
                          ('folder' if group['group']=='folder' else 'file'):label,'fingerprint':fingerprint,
                          'reference_coverage':coverage},
                stats={'files':fingerprint['files'],'bytes':fingerprint['bytes'],
                       'subpages':sum(m.role=='html_subpage' for m in members),
                       'memory_media_files':sum(m.role=='memory_media' for m in members)},
                evidence=[Evidence('snapchat_export_'+group['group'],key,label,.9 if sections else .5)],
                unresolved=[page_findings[key]] if key in page_findings else []))
        # The same section in JSON and in HTML: separate packages, linked as a candidate for later comparison.
        by_section: dict[str, list[Package]] = {}
        for p in packages:
            stem=PurePosixPath(p.group_key).stem
            if p.kind!='unresolved':by_section.setdefault(stem,[]).append(p)
        for related in by_section.values():
            for i,one in enumerate(related):
                for two in related[i+1:]:
                    if one.representation==two.representation:continue
                    one.relationships.append({'type':'SAME_SECTION_CANDIDATE','from':one.id,'to':two.id,
                        'confidence':'candidate','basis':'same section name in JSON and HTML; contents not compared'})
        issues+=extracted_form_findings(container,packages)
        return packages,issues
