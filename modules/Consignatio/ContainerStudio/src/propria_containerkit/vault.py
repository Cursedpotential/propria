"""Opt-in local Vault COPY + SHA-256 verification and transfer receipts.

> _Byline: no compressed/uncompressed folders, no scan folders in the destination (owner 2026-11-13 08:22,
> "No subfolders"): Claude Code · Opus 5.5 · 2026-11-13_

Never deletes source. Fails closed on changed existing targets. S3/B2 remote
promotions remain separately authorized by their own source/destination profile.
"""
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import shutil
from datetime import datetime,timezone
from .membership import container_path
from .models import Container
from .paths import safe_key,sha256_stream


def copy_verified_container(container:Container,source_root:str|Path,vault_root:str|Path,
                             *,explicit:bool=False)->dict:
    if not explicit:raise PermissionError('Explicit copy promotion approval required')
    src=Path(source_root).expanduser().resolve(strict=True)
    vault=Path(vault_root).expanduser().resolve()
    if vault==src or vault.is_relative_to(src):raise ValueError('Destination must be outside source root')
    if src.is_relative_to(vault):raise ValueError('Source must not be inside destination Vault')
    base=vault/'containers'/container.id
    receipts=[]
    for key in container.members:
        safe_key(key)
        original=src.joinpath(*key.split('/'))
        if original.is_symlink() or not original.resolve().is_relative_to(src):raise ValueError('Symlink or traversal source: '+key)
        if not original.is_file():raise FileNotFoundError(original)
        # The container's own name, never the scan folders above it (same rule as adoption, membership.container_path).
        relative=container_path(key,container.members)
        if not relative:raise ValueError('No safe container path for '+key)
        target=base.joinpath(*relative.split('/'))
        target.parent.mkdir(parents=True,exist_ok=True)
        with original.open('rb') as source:sha=sha256_stream(source)
        status='copied'
        if target.exists():
            with target.open('rb') as present:old=sha256_stream(present)
            if old!=sha:raise FileExistsError('Existing Vault file differs; refusing overwrite: '+str(target))
            status='already_verified'
        else:
            with original.open('rb') as inp, target.open('xb') as out:shutil.copyfileobj(inp,out,4*1024*1024)
        with target.open('rb') as dest:verified_sha=sha256_stream(dest)
        if verified_sha!=sha:raise IOError('Byte verification failed after copy: '+key)
        receipts.append({'source':original.as_uri(),'destination':target.as_uri(),
                         'sha256':sha,'size':original.stat().st_size,'status':status})
    record={'container_id':container.id,'operation':'copy_verified_without_source_deletion',
            'performed_at':datetime.now(timezone.utc).isoformat(),'files':receipts}
    loc=base/'.propria';loc.mkdir(parents=True,exist_ok=True)
    receipt=loc/'transfer-receipt.json'
    if receipt.exists():
        # Preserve prior receipt (not overwrite silently); a repeat copy still emits history.
        archive=loc/'transfer-history';archive.mkdir(exist_ok=True)
        suffix=hashlib.sha256(receipt.read_bytes()).hexdigest()[:16]
        prior=archive/(suffix+'.json')
        if not prior.exists():prior.write_bytes(receipt.read_bytes())
    receipt.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    return record
