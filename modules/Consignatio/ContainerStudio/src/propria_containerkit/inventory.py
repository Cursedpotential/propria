"""Inventory with safe, bounded-memory archive-header inspection."""
from __future__ import annotations
import zipfile
from typing import Iterable
from .models import InventoryRow
from .paths import safe_key
from .storage import Storage


def scan_storage(store: Storage, *, prefix: str='', inspect_zip:bool=False,
                 max_zip_members:int=500_000) -> list[InventoryRow]:
    rows=[]
    for item in store.list(prefix):
        rows.append(InventoryRow(uri=item.uri,path=item.key,size=item.size,
            sha256=item.sha256,version_id=item.version_id,
            metadata={'etag':item.etag,'modified_at':item.modified_at,**item.metadata}))
        if not inspect_zip or not item.key.lower().endswith('.zip'): continue
        opener=getattr(store,'open_seekable',store.open)
        try:
            with opener(item.key) as src:
                if not src.seekable(): raise ValueError('Source does not support ZIP seeks/ranges')
                with zipfile.ZipFile(src) as archive:
                    if len(archive.infolist())>max_zip_members: raise ValueError('Too many ZIP entries')
                    for member in archive.infolist():
                        if member.is_dir(): continue
                        try: name=safe_key(member.filename.replace('\\','/'))
                        except ValueError:
                            rows.append(InventoryRow(uri=item.uri+'#issue='+str(len(rows)),path=item.key,kind='inspection_issue',archive_uri=item.uri,metadata={'code':'unsafe_zip_path','member':member.filename}))
                            continue
                        rows.append(InventoryRow(uri=item.uri+'#member='+name,path=name,
                            kind='archive_member',archive_uri=item.uri,size=member.file_size,
                            metadata={'archive_key':item.key,'compressed_size':member.compress_size,'crc32':f'{member.CRC:08x}'}))
        except (zipfile.BadZipFile,zipfile.LargeZipFile,OSError,ValueError,NotImplementedError) as e:
            rows.append(InventoryRow(uri=item.uri+'#inspection',path=item.key,
                kind='inspection_issue',archive_uri=item.uri,
                metadata={'code':'zip_uninspected','detail':str(e)}))
    return rows


def inventory_from_records(records: Iterable[dict]) -> list[InventoryRow]:
    out=[]
    for r in records:
        path=safe_key(str(r['path']))
        uri=str(r['uri'])
        if not uri: raise ValueError('Source URI missing')
        meta=r.get('metadata') or {}
        if not isinstance(meta,dict):raise ValueError('Catalog metadata must be object')
        out.append(InventoryRow(uri=uri,path=path,
            size=int(r['size']) if r.get('size') is not None else None,
            sha256=r.get('sha256'),version_id=r.get('version_id'),
            kind=r.get('kind') or 'file',archive_uri=r.get('archive_uri'),
            record_pointer=r.get('record_pointer'),metadata=meta))
    return out
