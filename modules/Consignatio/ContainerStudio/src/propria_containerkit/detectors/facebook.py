"""Facebook/Meta export detector: the export is the candidate container; each thread folder with its media is a package.

> **HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``).** 1. **Never split a file**: one file is never cut
> into several packages or turned into many files. 2. **Dependent files stay with their file**: a package is a file
> plus the files and folders that depend on it. A detector reads names and headers, recommends candidates and stops;
> Matt reshapes them at approval.

Candidate packages follow dependency boundaries, read from file and folder names only (owner 2026-11-01: the export
is the container, each thread folder with its media is a package):

- **Thread folder** (``…/inbox|archived_threads|filtered_threads|message_requests/<thread>/``): one package with
  every file in it, its ``message_N.json`` and ``message_N.html`` and its ``photos/``, ``videos/``, ``audio/``,
  ``gifs/``, ``files/`` and ``stickers/`` folders together. A thread folder that holds only media is still its own
  package and is flagged ``media_only_fragment``.
- **Activity folder**: every other file goes with the shallowest folder on its path that directly holds a file
  (``your_facebook_activity/posts/`` with its ``media/``; ``personal_information/profile_information/``). A wrapper
  folder holding only folders is looked through.
- **Loose file** in the export root (``index.html``, ``start_here.html``): its own package.
- **ZIP**: an export (or part) that arrived as a ZIP is one package, whole; it is never opened or cut up.

The detector never opens a ``message_N.json`` and stores no participant, title or message count. It can read the
export's navigation index (loose or in a ZIP) to report reference coverage; it never unpacks an archive.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (S5: names only, no JSON parse; S5b: one candidate package per
> thread folder, activity folder, loose file or ZIP; version 3.0.0)._
"""
from __future__ import annotations
from pathlib import PurePosixPath
import re
from ..models import Evidence, Package
from ..paths import stable_id
from .base import (RULE, archive_reference_coverage, check_html_indexes, export_root, is_archive, extracted_form_findings,
                   label_of, reference_coverage, shallowest_file_folder, unique_root, whole_members)

THREAD=re.compile(r'(^|/)(?:inbox|archived_threads|filtered_threads|message_requests)/([^/]+)/',re.I)
MESSAGE=re.compile(r'(?:message|messages)[_-]?\d*\.(json|html?)$',re.I)
MEDIA_DIRS={'photos','videos','audio','gifs','files','stickers'}
NAVIGATION_INDEXES = {'index.html', 'start_here.html'}


def _role(path: str) -> str:
    """Name a member's role from its path alone: transcript_json, transcript_html, attachment, export_archive or export_file."""
    name=PurePosixPath(path).name
    if is_archive(path) and not THREAD.search('/'+path):
        return 'export_archive'
    if THREAD.search('/'+path) and MESSAGE.match(name):
        return 'transcript_json' if name.lower().endswith('.json') else 'transcript_html'
    if THREAD.search('/'+path) and any(t in path.lower().split('/') for t in MEDIA_DIRS):
        return 'attachment'
    return 'export_file'


def export_root_of(paths, fallback: str = '') -> str:
    """The export folder prefix, read from where the thread folders sit: the folder above ``messages/`` (or above
    ``your_facebook_activity/messages/``). ``fallback`` (``base.export_root``) when the thread paths disagree or there
    are none. Pure; names only."""
    roots=[]
    for path in paths:
        parts=path.split('/')
        for i,part in enumerate(parts[:-1]):
            if part.lower() in ('inbox','archived_threads','filtered_threads','message_requests') and i>=1:
                top=i-1
                if top>=1 and parts[top-1].lower()=='your_facebook_activity':top-=1
                roots.append('/'.join(parts[:top])+('/' if top else ''))
                break
    return unique_root(roots,fallback)


def boundaries(paths, fallback_root: str = '') -> dict[str, dict]:
    """Group a Facebook export's paths into candidate packages along dependency boundaries, from names only.

    HARD RULES (Matt, 2026-11-16 02:05): never split a file; dependent files stay with their file.

    Inputs: every member path of one candidate container and the container's export root (``base.export_root``),
    used when the thread folders do not name one (``export_root_of``). Output: ``{key: {'kind', 'group', 'paths'}}``
    where ``group`` is ``thread``, ``activity``, ``loose`` or ``archive`` and ``key`` is the thread folder path, the
    activity folder path, the loose file or the ZIP. Every path lands in exactly one candidate. Pure: reads no file.
    Used by ``detect`` and by catalog-only discovery (``engine.discover_from_catalog``), so both agree.
    """
    paths=sorted(set(paths))
    root=export_root_of(paths,fallback_root)
    out: dict[str, dict] = {}
    rest=[]
    for path in paths:
        m=THREAD.search('/'+path)
        if m:
            key=('/'+path)[:m.end()].lstrip('/')
            out.setdefault(key,{'kind':'human_conversation','group':'thread','paths':[]})['paths'].append(path)
        elif is_archive(path):
            out[path]={'kind':'unresolved','group':'archive','paths':[path]}
        else:
            rest.append(path)
    folders=shallowest_file_folder(rest,root)
    for path in rest:
        folder=folders.get(path,'')
        if folder:
            out.setdefault(folder,{'kind':'unresolved','group':'activity','paths':[]})['paths'].append(path)
        else:
            out[path]={'kind':'unresolved','group':'loose','paths':[path]}
    return out


class FacebookDetector:
    name='facebook'
    version='3.0.0'
    capabilities={'package_kinds':['human_conversation','unresolved'],
                  'packages':'one_per_thread_folder_activity_folder_loose_file_or_zip',
                  'reads':'names_and_bounded_export_navigation_indexes','attachment_directories':sorted(MEDIA_DIRS),
                  'auto_rules':False,'rule':RULE}

    def detect(self,container,reader):
        """Recommend one candidate package per thread folder (with its media), activity folder, loose file or ZIP.

        HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): never split a file; dependent files stay with
        their file. Candidates only: Matt reshapes them at approval.

        Inputs: the candidate container (the export's member paths) and a read-only reader. Output: (packages,
        findings). Each package's members are whole files with a role named from the path; ``identity`` names the
        thread folder or activity folder; ``identity.fingerprint`` holds file and byte totals. Findings flag thread
        folders that hold media but no ``message_N`` file. Checks links in the export navigation index, never in message bodies.
        """
        if not container.members:
            return [],[]
        root=export_root_of(container.members,export_root(container))
        packages=[];issues=[]
        indexes = [p for p in container.members if root + PurePosixPath(p).name == p
                   and PurePosixPath(p).name.lower() in NAVIGATION_INDEXES]
        coverage, _unreadable = check_html_indexes(
            (p for p in container.members if p.startswith(root) and not is_archive(p)), indexes, reader.text,
            scope='extracted_export')
        container.metadata['reference_coverage'] = coverage
        if coverage['state'] != 'not_verified':
            issues.append({'code':'facebook_index_reference_coverage', **coverage})
        for key,group in sorted(boundaries(container.members,root).items()):
            members,fingerprint=whole_members(reader,group['paths'],_role)
            roles={m.role for m in members}
            rel=key[len(root):] if key.startswith(root) else key
            if group['group']=='thread':
                name=PurePosixPath(key.rstrip('/')).name
                media_only='transcript_json' not in roles and 'transcript_html' not in roles
                representation=('media_fragment' if media_only else 'mixed' if {'transcript_json','transcript_html'}<=roles
                                else 'json' if 'transcript_json' in roles else 'html')
                unresolved=[]
                if media_only:
                    issues.append({'code':'media_only_fragment','thread_folder':name,'container_id':container.id,'scoped':True})
                    unresolved=[{'code':'transcript_not_found_in_scoped_source','thread_folder':name,'scoped':True}]
                fingerprint.update({'format':'facebook_thread_folder','signature':'meta_thread_folder_names'})
                packages.append(Package(id=stable_id('pkg',container.id,'facebook','thread',rel),
                    container_id=container.id,kind='human_conversation',group_key=name,
                    confidence='candidate' if media_only else 'probable',members=members,representation=representation,
                    identity={'thread_folder':name,'thread_path':rel.rstrip('/'),'account_id':container.account_id,
                              'export':container.export_key,'fingerprint':fingerprint,
                              'reference_coverage': reference_coverage(scope='thread', expected=1, unresolved=1)
                              if media_only else reference_coverage(scope='thread')},
                    stats={'files':fingerprint['files'],'bytes':fingerprint['bytes'],
                           'transcript_json_files':sum(m.role=='transcript_json' for m in members),
                           'transcript_html_files':sum(m.role=='transcript_html' for m in members),
                           'media_files':sum(m.role=='attachment' for m in members)},
                    evidence=[Evidence('native_messenger_thread_folder',key,name,.6 if media_only else .9)],
                    unresolved=unresolved))
                continue
            fingerprint.update({'format':'facebook_'+group['group'],'signature':'meta_export_folder_names'})
            path_rel=rel.rstrip('/')
            package_coverage = reference_coverage(scope='package')
            if group['group'] == 'archive':
                package_coverage = archive_reference_coverage(reader, key, lambda p:
                    PurePosixPath(p).name.lower() in NAVIGATION_INDEXES and p.count('/') <= 1)
                if package_coverage['state'] != 'not_verified':
                    issues.append({'code':'facebook_archive_reference_coverage', 'archive':key, **package_coverage})
            packages.append(Package(id=stable_id('pkg',container.id,'facebook',group['group'],rel),
                container_id=container.id,kind=group['kind'],group_key=label_of(key),confidence='candidate',
                members=members,representation={'archive':'archive','loose':'file'}.get(group['group'],'files'),
                identity={'folder' if group['group']=='activity' else 'file':path_rel,'account_id':container.account_id,
                          'export':container.export_key,'fingerprint':fingerprint,'reference_coverage': package_coverage},
                stats={'files':fingerprint['files'],'bytes':fingerprint['bytes']},
                evidence=[Evidence('meta_export_'+group['group'],key,path_rel,.5)]))
        issues+=extracted_form_findings(container,packages)
        return packages,issues
