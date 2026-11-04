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
        # Parts of the multipart set: expected 1..highest part number seen, per stamp and job.
        # A "(copy N)" of a part is the same part, counted once; tiny parts are flagged (one known
        # part is 174 bytes). Owner 2026-09-20 bulk-intake requirements 3, 7, 8; the account of a
        # set is confirmed by the owner, never derived from the name.
        from ..grouping import takeout_part
        parts=defaultdict(lambda: defaultdict(list))
        for path in sorted(keys):
            hit=takeout_part(PurePosixPath(path).name)
            if hit:parts[(hit[0],hit[1])][hit[2]].append(path)
        container.metadata['takeout_parts']=[]
        for (stem,series),found in sorted(parts.items()):
            top=max(found)
            missing=[n for n in range(1,top+1) if n not in found]
            fmt=lambda n,ext='zip':f"takeout-{stem}{'-'+series if series else ''}-{n:03d}.{ext}"
            sizes={}
            for n,paths in found.items():
                for path in paths:
                    try:sizes[path]=reader.store.stat(path).size
                    except Exception:sizes[path]=None
            suspect=[{'part':n,'path':p,'size':sizes[p]} for n,paths in sorted(found.items()) for p in paths
                     if sizes.get(p) is not None and sizes[p]<1_048_576]
            copies=[{'part':n,'kept':sorted(paths)[0],'copies':sorted(paths)[1:]} for n,paths in sorted(found.items()) if len(paths)>1]
            summary={'stem':stem,'job':series,'parts_found':len(found),'highest_part':top,
                     'missing_parts':[fmt(n) for n in missing],'suspect_parts':suspect,'copies':copies,
                     'bytes':sum(v for v in sizes.values() if v),'account':None,'account_confirmed':False,
                     'atomic':True,'folders':sorted({p.rpartition('/')[0] or '.' for ps in found.values() for p in ps})}
            container.metadata['takeout_parts'].append(summary)
            if missing:
                issues.append({'code':'takeout_parts_missing','stem':stem,'job':series,'highest_part':top,
                    'filenames':[fmt(n) for n in missing],'paths':[fmt(n) for n in missing],
                    'detail':f"{len(missing)} of {top} parts not in this scan; the highest part seen is {top}, "
                             "so the export may have more parts after it",'scoped':True})
            if suspect:
                issues.append({'code':'takeout_parts_suspect','stem':stem,'job':series,
                    'paths':[f"part {x['part']:03d}: {x['path']} ({x['size']} bytes)" for x in suspect],
                    'detail':'Parts under 1 MB are likely truncated or placeholder copies'})
            if copies:
                issues.append({'code':'takeout_part_copies','stem':stem,'job':series,
                    'paths':[f"part {c['part']:03d}: kept {c['kept']}; copy {x}" for c in copies for x in c['copies']],
                    'detail':'Copies of the same part are counted once; bytes not compared'})
            issues.append({'code':'takeout_account_unconfirmed','stem':stem,'job':series,
                'detail':'Confirm which Google account this export belongs to before it is accepted; '
                         'the name does not say. Email addresses seen in the index are only signals.'})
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
            if item.lower()=='takeout' and i+1<len(p):return p[i+1]
        return None
