"""Provider hook interface. A detector may propose packages; it may not modify sources."""
from __future__ import annotations
from typing import Protocol
from ..models import Container, Package
from ..reader import SourceReader


class Detector(Protocol):
    name: str
    version: str
    def detect(self, container: Container, reader: SourceReader) -> tuple[list[Package],list[dict]]: ...


def uri(reader: SourceReader, key: str) -> str:
    info=reader.store.stat(key)
    return info.uri if info else 'unresolved:'+key
