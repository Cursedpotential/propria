"""Google Takeout detector: one export (every part of a multipart series, or one extracted folder) is ONE package.

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; ``docs/OWNER-RULES.md``).
> A detector reads a file, fingerprints it, says what it is and recommends a package, then stops. It never splits
> a file, never extracts members, never stores normalized messages, parsed text or chunks. One source file or one
> export is one package.

Members are the export's whole files: each ``takeout-…-NNN.zip`` part, or each file of an extracted ``Takeout/``
folder. ZIP entries are never members and get no record pointers. The Google products in the export are named
from folder names (``Takeout/<product>/``) read from each ZIP's central directory, as fingerprint metadata. The
``archive_browser.html`` export index is still checked against the observed names (a completeness finding) and
gives the account e-mail signals.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5: one package per export, replaces one package per Google
> product with ``zip:/`` pointers into the parts; version 2.0.0)._
"""
from __future__ import annotations
from pathlib import PurePosixPath
import re
from ..htmlrefs import parse_html_refs,relative_target
from ..models import Evidence,Package
from ..paths import stable_id
from .base import RULE, whole_members

EMAIL=re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
PART=re.compile(r'\.(?:zip|tgz)$',re.I)

class TakeoutDetector:
    name='google_takeout'
    version='2.0.0'
    capabilities={'package_kinds':['service_collection'],'index':['archive_browser.html'],'packages':'one_per_export',
                  'multipart_index_scope':'whole_export','reads':'names_zip_central_directory_and_export_index',
                  'auto_rules':False,'rule':RULE}

    def detect(self,container,reader):
        """Recommend one package holding the whole Takeout export, with its products named as fingerprint metadata.

        HARD RULE (Matt, 2026-11-16; ``docs/OWNER-RULES.md``): detect, fingerprint, recommend, stop. No split, no
        extraction, no stored messages, parsed text or chunks; one export is one package.

        Inputs: the candidate container (the parts or the extracted files) and a read-only reader. Output: ([one
        package], findings). Reads each ZIP's central directory (names, sizes) and the export index; never a data
        file. ``identity.products`` lists the product folder names; findings flag an unreadable part or index and
        index entries not observed in the supplied scope. Writes only the container's discovery metadata.
        """
        keys=set(container.members);issues=[];indexes=[];entry_names=set()
        if not keys:
            return [],[]
        for path in sorted(keys):
            if path.lower().endswith('.zip'):
                try:
                    for member,_size,_crc in reader.zip_members(path):
                        entry_names.add(member)
                        if PurePosixPath(member).name.lower()=='archive_browser.html':
                            indexes.append((path,member))
                except Exception as exc:issues.append({'code':'takeout_zip_uninspected','path':path,'detail':str(exc)})
            elif PurePosixPath(path).name.lower()=='archive_browser.html':indexes.append((path,None))
        account_candidates=[];expecteds=set()
        for path,member in indexes:
            try:
                body=reader.zip_member_text(path,member) if member is not None else reader.text(path)
                if body.count('\x00')>max(10,len(body)//4):raise ValueError('NUL-filled export index')
                account_candidates += [{'email':a,'source':path,'member':member} for a in sorted(set(EMAIL.findall(body)))[:10]]
                for _tag,attr,ref in parse_html_refs(body):
                    if attr!='href':continue
                    # archive_browser indexes the WHOLE export, not just the part holding it.
                    dest=relative_target(ref,base_dir='')
                    if dest:expecteds.add(dest)
            except Exception as exc:issues.append({'code':'takeout_index_unreadable','path':path,'member':member,'detail':str(exc)})
        container.metadata['export_index_locations']=[{'file':p,'member':m,'scope':'entire_multipart_export'} for p,m in indexes]
        container.metadata['account_email_signals']=account_candidates
        container.metadata['expected_indexed_entries']=len(expecteds)
        for path in keys:
            if re.search(r'(?:ChangeHistory|SubscriberInfo)\.html$',path,re.I):
                issues.append({'code':'google_account_identity_source_candidate','path':path})
        missing=sorted(expecteds-(entry_names|keys))
        if missing:
            issues.append({'code':'takeout_export_index_unresolved','index_scope':'whole_export',
                'expected_count':len(expecteds),'unresolved_count':len(missing),'refs':missing[:100],
                'archive_header_inspection_complete':not any(x['code']=='takeout_zip_uninspected' for x in issues),
                'scope':'supplied_containers_only'})
        products=sorted({p for p in (self._product(x) for x in entry_names|keys) if p})
        members,fingerprint=whole_members(reader,keys,lambda p:'takeout_part' if PART.search(p) else 'export_file')
        fingerprint.update({'format':'google_takeout_export','signature':'takeout_part_names_or_folder',
                            'zip_entries':len(entry_names)})
        package=Package(id=stable_id('pkg',container.id,'google_takeout','export'),
            container_id=container.id,kind='service_collection',group_key=container.export_key,confidence='candidate',
            members=members,representation='mixed_originals',
            identity={'products':products,'account_candidates':account_candidates,'fingerprint':fingerprint},
            stats={'files':fingerprint['files'],'bytes':fingerprint['bytes'],'products':len(products),
                   'parts':sum(1 for p in keys if PART.search(p))},
            evidence=[Evidence('takeout_export','archive_and_index',container.export_key,.7)])
        return [package],issues

    @staticmethod
    def _product(path:str)->str|None:
        """The Google product folder a path sits in (``Takeout/<product>/…``), or None for the index and loose files."""
        p=path.replace('\\','/').split('/')
        for i,item in enumerate(p):
            # A service is a FOLDER under Takeout/; a file directly there (archive_browser.html, the export
            # index) is not a service (fix 2026-11-04, Claude Code · Opus 5.5).
            if item.lower()=='takeout' and i+2<len(p):return p[i+1]
        return None
