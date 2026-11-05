"""Google Takeout multipart export index and service-package discovery."""
from __future__ import annotations
from collections import defaultdict
from pathlib import PurePosixPath
import re
from ..htmlrefs import parse_html_refs,relative_target
from ..models import Evidence,Package,PackageMember
from ..paths import stable_id
from .base import uri

EMAIL=re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')

class TakeoutDetector:
    name='google_takeout'
    version='1.0.0'
    capabilities={'package_kinds':['service_collection'],'index':['archive_browser.html'],
                  'multipart_index_scope':'whole_export','auto_rules':False}

    def detect(self,container,reader):
        keys=set(container.members);issues=[];indexes=[];virtual=[]
        for path in sorted(keys):
            if path.lower().endswith('.zip'):
                try:
                    for member,size,crc in reader.zip_members(path):
                        virtual.append((path,member,size,crc))
                        if PurePosixPath(member).name.lower()=='archive_browser.html':
                            indexes.append((path,member))
                except Exception as exc:issues.append({'code':'takeout_zip_uninspected','path':path,'detail':str(exc)})
            elif PurePosixPath(path).name.lower()=='archive_browser.html':indexes.append((path,None))
        service_members=defaultdict(list);account_candidates=[];expecteds=[]
        for path,member in indexes:
            try:
                body=reader.zip_member_text(path,member) if member is not None else reader.text(path)
                if body.count('\x00')>max(10,len(body)//4):raise ValueError('NUL-filled export index')
                account_candidates += [{'email':a,'source':path,'member':member} for a in sorted(set(EMAIL.findall(body)))[:10]]
                for tag,attr,ref in parse_html_refs(body):
                    if attr!='href':continue
                    # archive_browser indexes the WHOLE export, not just the part holding it.
                    dest=relative_target(ref,base_dir='')
                    if not dest:continue
                    expecteds.append({'index':path,'index_member':member,'path':dest})
            except Exception as exc:issues.append({'code':'takeout_index_unreadable','path':path,'member':member,'detail':str(exc)})
        container.metadata['export_index_locations']=[{'file':p,'member':m,'scope':'entire_multipart_export'} for p,m in indexes]
        container.metadata['account_email_signals']=account_candidates
        container.metadata['expected_indexed_entries']=len({x['path'] for x in expecteds})
        # Account ID from ChangeHistory/SubscriberInfo, if present, is an identity signal,
        # not a globally merged account without verification.
        for path in keys:
            if re.search(r'(?:ChangeHistory|SubscriberInfo)\.html$',path,re.I):
                issues.append({'code':'google_account_identity_source_candidate','path':path})
        observed={m for _,m,_,_ in virtual}|keys
        missing=[]
        for exp in expecteds:
            p=exp['path']
            if p not in observed:
                missing.append(p)
        if missing:
            issues.append({'code':'takeout_export_index_unresolved','index_scope':'whole_export',
                'expected_count':len(set(x['path'] for x in expecteds)),
                'unresolved_count':len(set(missing)),'refs':sorted(set(missing))[:100],
                'archive_header_inspection_complete':not any(x['code']=='takeout_zip_uninspected' for x in issues),
                'scope':'supplied_containers_only'})
        # Create logical service groupings by observed root and index references.
        source_records=defaultdict(list)
        for archive,member,size,crc in virtual:
            service=self._product(member)
            if service:source_records[service].append(PackageMember(uri(reader,archive),'archive_member',archive,record_pointer='zip:/'+member,metadata={'size':size,'crc32':f'{crc:08x}'}))
        for path in keys:
            service=self._product(path)
            if service:source_records[service].append(PackageMember(uri(reader,path),'extracted_file',path))
        for exp in expecteds:
            service=self._product(exp['path'])
            if service:source_records.setdefault(service,[])
        packages=[]
        for product,members in sorted(source_records.items()):
            packages.append(Package(id=stable_id('pkg',container.id,'google_product',product),
                container_id=container.id,kind='service_collection',group_key=product,confidence='candidate',
                members=members,representation='mixed_originals',identity={'product':product,'account_candidates':account_candidates},
                stats={'observed_members':len(members)},evidence=[Evidence('takeout_service_directory','archive_and_index',product,.7)]))
        return packages,issues

    @staticmethod
    def _product(path:str)->str|None:
        p=path.replace('\\','/').split('/')
        for i,item in enumerate(p):
            # A service is a FOLDER under Takeout/; a file directly there (archive_browser.html, the export
            # index) is not a service (fix 2026-11-04, Claude Code · Opus 5.5).
            if item.lower()=='takeout' and i+2<len(p):return p[i+1]
        return None
