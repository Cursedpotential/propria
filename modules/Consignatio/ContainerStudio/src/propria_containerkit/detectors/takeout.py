"""Google Takeout detector: the parts of one Takeout are one candidate container; each ZIP part or product folder is a package.

> **HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``).** 1. **Never split a file**: one file is never cut
> into several packages or turned into many files. 2. **Dependent files stay with their file**: a package is a file
> plus the files and folders that depend on it. A detector reads names and headers, recommends candidates and stops;
> Matt reshapes them at approval.

Candidate packages follow dependency boundaries (owner 2026-09-20: stitch the parts, no byte-joining; 2026-11-09:
files and directories, for example a product folder, become packages; 2026-11-16 02:06: "one directory or one zip"):

- **Each ZIP or TGZ part** (``takeout-<stamp>-<job>-NNN.zip``) is ONE package, the whole part. A ZIP is a file, so it
  is never cut up, extracted or pointed into. The Google products inside it are named from the ZIP's central
  directory (names only) as package metadata (``identity.products``).
- **An extracted tree** (a ``Takeout/`` folder, a copy-named ``Takeout (1)/`` or a scan from inside it): one package
  per product folder (``<product>/`` with everything under it); a loose file such as ``archive_browser.html`` is its
  own package.
- The parts are stitched by ``grouping.py`` into one candidate container per export (same stamp and job, wherever
  each part sits). The ``archive_browser.html`` export index is checked against the observed names (a completeness
  finding) and gives the account e-mail signals.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (S5: no zip:/ pointers; S5b: one candidate package per ZIP part or
> extracted product folder, products as metadata; version 3.0.0)._
"""
from __future__ import annotations
from pathlib import PurePosixPath
import re
from ..htmlrefs import parse_html_refs,relative_target
from ..models import Evidence,Package
from ..paths import stable_id
from .base import RULE, export_root, is_archive, extracted_form_findings, label_of, whole_members

EMAIL=re.compile(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}')
PART=re.compile(r'\.(?:zip|tgz)$',re.I)


def product_of(path:str)->str|None:
    """The Google product folder a path sits in (``Takeout/<product>/…``), or None for the index and loose files."""
    p=path.replace('\\','/').split('/')
    for i,item in enumerate(p):
        # A service is a FOLDER under Takeout/; a file directly there (archive_browser.html, the export
        # index) is not a service (fix 2026-11-04, Claude Code · Opus 5.5).
        if item.lower()=='takeout' and i+2<len(p):return p[i+1]
    return None


def product_folder(path:str)->str|None:
    """The product folder prefix of an extracted path (``<…>/Takeout/<product>/``), or None."""
    p=path.replace('\\','/').split('/')
    for i,item in enumerate(p):
        if item.lower()=='takeout' and i+2<len(p):return '/'.join(p[:i+2])+'/'
    return None


def boundaries(paths, root: str = '') -> dict[str, dict]:
    """Group a Takeout export's paths into candidate packages along dependency boundaries, from names only.

    HARD RULES (Matt, 2026-11-16 02:05): never split a file; dependent files stay with their file.

    Inputs: every member path of one candidate container and its export root (``base.export_root``). Output:
    ``{key: {'kind', 'group', 'paths'}}``; ``group`` is ``part`` (one whole ZIP/TGZ part), ``product`` (an extracted
    ``Takeout/<product>/`` folder, or the first folder below the export root when the tree has no literal
    ``Takeout/`` folder: a scan from inside it, or a copy-named ``Takeout (1)/``) or ``loose`` (a file directly in the
    export root). Every path lands in exactly one candidate. Pure: reads no file; used by ``detect`` and catalog-only
    discovery.
    """
    out: dict[str, dict] = {}
    for path in sorted(set(paths)):
        if is_archive(path):
            out[path]={'kind':'service_collection','group':'part','paths':[path]}
            continue
        folder=product_folder(path)
        if folder is None:
            base=root if root and path.startswith(root) else ''
            rest=path[len(base):]
            folder=base+rest.split('/',1)[0]+'/' if '/' in rest else None
        if folder:
            out.setdefault(folder,{'kind':'service_collection','group':'product','paths':[]})['paths'].append(path)
        else:
            out[path]={'kind':'unresolved','group':'loose','paths':[path]}
    return out


class TakeoutDetector:
    name='google_takeout'
    version='3.0.0'
    capabilities={'package_kinds':['service_collection','unresolved'],'index':['archive_browser.html'],
                  'packages':'one_per_zip_part_or_extracted_product_folder','multipart_index_scope':'whole_export',
                  'reads':'names_zip_central_directory_and_export_index','auto_rules':False,'rule':RULE}

    def detect(self,container,reader):
        """Recommend one candidate package per whole ZIP part, extracted product folder or loose file.

        HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``): never split a file; dependent files stay with
        their file. Candidates only: Matt reshapes them at approval. A ZIP part is never cut up or pointed into.

        Inputs: the candidate container (the stitched parts, or the extracted files) and a read-only reader. Output:
        (packages, findings). Reads each ZIP's central directory (names and sizes) and the export index; never a data
        file. A part's ``identity.products`` lists the product folders named inside it. Findings flag an unreadable
        part or index and index entries not observed in the supplied scope. Writes only the container's discovery
        metadata.
        """
        keys=set(container.members);issues=[];indexes=[];entry_names=set();part_products={}
        if not keys:
            return [],[]
        for path in sorted(keys):
            if path.lower().endswith('.zip'):
                try:
                    names=[member for member,_size,_crc in reader.zip_members(path)]
                    entry_names.update(names)
                    part_products[path]=sorted({p for p in (product_of(n) for n in names) if p})
                    indexes += [(path,n) for n in names if PurePosixPath(n).name.lower()=='archive_browser.html']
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
        groups=boundaries(keys,export_root(container))
        products_all=sorted({p for p in (product_of(x) for x in entry_names) if p}|
                            {label_of(k) for k,g in groups.items() if g['group']=='product'})
        container.metadata['takeout_products']=products_all
        packages=[]
        for key,group in sorted(groups.items()):
            members,fingerprint=whole_members(reader,group['paths'],
                                              lambda p:'takeout_part' if PART.search(p) else 'export_file')
            label=label_of(key)
            if group['group']=='part':
                products=part_products.get(key,[])
                identity={'part':label,'products':products,'products_basis':'zip_central_directory_names'
                          if key in part_products else 'not_listed','account_candidates':account_candidates}
            elif group['group']=='product':
                products=[label]
                identity={'product':label,'folder':key.rstrip('/'),'account_candidates':account_candidates}
            else:
                products=[]
                identity={'file':key,'account_candidates':account_candidates}
            fingerprint.update({'format':'google_takeout_'+group['group'],'signature':'takeout_part_names_or_folder'})
            identity['fingerprint']=fingerprint
            packages.append(Package(id=stable_id('pkg',container.id,'google_takeout',group['group'],key),
                container_id=container.id,kind=group['kind'],group_key=label,confidence='candidate',
                members=members,representation={'part':'archive','product':'folder','loose':'file'}[group['group']],
                identity=identity,
                stats={'files':fingerprint['files'],'bytes':fingerprint['bytes'],'products':len(products)},
                evidence=[Evidence('takeout_'+group['group'],key,label,.7)]))
        issues+=extracted_form_findings(container,packages)
        return packages,issues
