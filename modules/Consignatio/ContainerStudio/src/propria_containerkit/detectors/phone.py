"""One E.164-named logical group (ZIP+TXT+PDF+folder) with an inner conversation package."""
from __future__ import annotations
from pathlib import PurePosixPath
import re
from ..models import Evidence, Package, PackageMember
from ..paths import stable_id
from ..reader import ReadLimit
from .base import uri

def _named(path: str, number: str, ext: str) -> bool:
    """True for <number>.<ext>, '<number> - <name>.<ext>' or a formatted '+1 (810) 353-3592 2.<ext>' (fixes 2026-11-04/05)."""
    from ..grouping import phone_of
    name = PurePosixPath(path).name
    return phone_of(name) == number and name.lower().endswith('.' + ext)


def _in_thread(path: str, number: str) -> bool:
    """True when a folder on the path names the thread's number (plain or formatted)."""
    from ..grouping import phone_of
    return number in path or any(phone_of(part) == number for part in path.split('/')[:-1])


class PhoneDetector:
    name='phone'
    version='1.0.1'
    capabilities={'kinds':['human_conversation'],'representation_types':['zip','html','txt','pdf','media'], 'auto_rules':False}

    def detect(self,container,reader):
        """Suggest one whole-file phone package and retain ZIP-entry observations as metadata.

        Inputs: the grouped source files and their read-only reader. Outputs: candidate packages and findings.
        Reads transcripts and archive headers without changing sources, creating containers or adopting files.
        Choose for number-named phone exports; SMS Backup XML uses the sms_backup provider.
        """
        number=container.export_key
        detected=[];issues=[]
        for path in container.members:
            basename=PurePosixPath(path).name
            suffix=PurePosixPath(path).suffix.lower()
            if _named(path,number,'txt'): role='transcript_txt'
            elif _named(path,number,'pdf'): role='rendering_pdf'
            elif _named(path,number,'zip'): role='source_zip'
            elif '/attachments/' in path.lower() and _in_thread(path,number): role='attachment'
            elif basename.lower()=='index.html' and _in_thread(path,number): role='html_index'
            else: role='unverified_companion'
            if role!='unverified_companion':
                detected.append(PackageMember(uri(reader,path),role,path))
        archives=[x for x in container.members if _named(x,number,'zip')]
        archive_attachments={}
        for path in archives:
            try:
                entries=reader.zip_members(path)
                archive_members=[]
                for member,size,crc in entries:
                    role='archive_attachment' if member.lower().startswith('attachments/') else ('archive_html' if member.lower().endswith('.html') else 'archive_member')
                    archive_attachments[PurePosixPath(member).name]=(size,crc)
                    archive_members.append({'entry':member,'role':role,'record_pointer':'zip:/'+member,
                                            'uncompressed_size':size,'crc32':f'{crc:08x}'})
                # Membership adopts the complete ZIP, never its internal records (owner's whole-file rule).
                # Keep the entry locators for inspection without making them additional package members.
                source=next(m for m in detected if m.path==path and m.role=='source_zip')
                source.metadata['archive_members']=archive_members
            except Exception as exc:
                issues.append({'code':'archive_not_verified','path':path,'detail':str(exc)})
        txt=[x for x in container.members if _named(x,number,'txt')]
        refnames=[]
        for name in txt:
            try:
                body=reader.text(name)
                for text in re.findall(r'\[Attachment\(s\):\s*([^\]]+)\]',body,re.I|re.S):
                    refnames.extend(t.strip() for t in text.split(',') if t.strip())
            except Exception as exc:issues.append({'code':'transcript_unreadable','path':name,'detail':str(exc)})
        extracted={PurePosixPath(x.path).name:x for x in detected if x.role=='attachment'}
        missing=[n for n in set(refnames) if n not in extracted and n not in archive_attachments]
        if missing: issues.append({'code':'attachment_unresolved_in_scope','reference_source':txt,'filenames':sorted(missing),'scoped':True})
        matching_size=sum(1 for n,m in extracted.items() if n in archive_attachments and (reader.store.stat(m.path) and reader.store.stat(m.path).size==archive_attachments[n][0]))
        if not (txt or archives or any(_named(x,number,'pdf') for x in container.members)
                or any(m.role=='html_index' for m in detected)):
            return [], [{'code':'no_thread_anchor','container_id':container.id}]
        companions=[x for x in container.members if x not in {m.path for m in detected}]
        if companions:issues.append({'code':'candidate_companions','paths':companions,'classification':'container_only_until_review'})
        package=Package(id=stable_id('pkg',container.id,number,'human_conversation'),container_id=container.id,kind='human_conversation',group_key=number,confidence='probable',members=detected,
            evidence=[Evidence('phone_stem_and_representations','sibling_paths',number,.85)],
            representation='multi_representation',identity={'counterpart_phone':number,'verified_person':False},
            stats={'archive_count':len(archives),'txt_count':len(txt),'pdf_count':sum(m.role=='rendering_pdf' for m in detected),'extracted_attachments':len(extracted),'zip_filename_size_matches':matching_size,'attachments_referenced_by_txt':len(refnames)},
            unresolved=issues.copy())
        return [package],issues
