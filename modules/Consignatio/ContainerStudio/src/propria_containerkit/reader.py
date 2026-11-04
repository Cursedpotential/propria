"""Bounded, read-only source and ZIP member access; ZIPs are never extracted."""
from __future__ import annotations
import json
import zipfile
from contextlib import contextmanager
from typing import Any, Iterator
from .storage import Storage
from .paths import safe_key

class ReadLimit(Exception):
    pass

class SourceReader:
    def __init__(self, store: Storage, *, max_text_bytes: int=24_000_000,
                 max_zip_members: int=500_000, max_member_bytes: int=24_000_000):
        self.store=store
        self.max_text_bytes=max_text_bytes
        self.max_zip_members=max_zip_members
        self.max_member_bytes=max_member_bytes

    def read(self, key: str) -> bytes:
        info=self.store.stat(key)
        if info is None: raise FileNotFoundError(key)
        if info.size>self.max_text_bytes: raise ReadLimit(f'{key}: bounded structured parsing limit')
        with self.store.open(key) as r: data=r.read(self.max_text_bytes+1)
        if len(data)>self.max_text_bytes: raise ReadLimit(key)
        return data

    def text(self, key: str) -> str:
        return self.read(key).decode('utf-8-sig', errors='replace')

    def json(self, key: str) -> Any:
        return json.loads(self.text(key))

    @contextmanager
    def zip_open(self, key: str) -> Iterator[zipfile.ZipFile]:
        # Prefer seekable local files or S3 range readers, NOT downloading huge ZIPs.
        method=getattr(self.store,'open_seekable',self.store.open)
        with method(key) as h:
            if not h.seekable(): raise ReadLimit('ZIP requires seekable/range-capable source: '+key)
            with zipfile.ZipFile(h) as z:
                if len(z.infolist()) > self.max_zip_members: raise ReadLimit('Too many ZIP members')
                yield z

    def zip_members(self,key:str) -> list[tuple[str,int,int]]:
        with self.zip_open(key) as z:
            members=[]
            for info in z.infolist():
                if info.is_dir(): continue
                safe_key(info.filename.replace('\\','/'))
                members.append((info.filename,info.file_size,info.CRC))
            return members

    def zip_member_text(self,key:str, member:str) -> str:
        safe_key(member.replace('\\','/'))
        with self.zip_open(key) as z:
            info=z.getinfo(member)
            if info.file_size>self.max_member_bytes: raise ReadLimit('ZIP member too big')
            with z.open(info) as raw:
                data=raw.read(self.max_member_bytes+1)
                if len(data)>self.max_member_bytes: raise ReadLimit('ZIP member too big')
                return data.decode('utf-8-sig',errors='replace')
