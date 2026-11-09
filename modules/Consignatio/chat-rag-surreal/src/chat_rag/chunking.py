"""Sessions -> LangChain Documents. One Document per turn; a turn longer than CHUNK_CHARS is split into parts.

Chunk ids are deterministic (session, seq, part, content hash), so re-ingesting a file upserts instead of duplicating.
Per the owner's current AI-chat sequence (scan and tag, split, chunk) the turn is the natural split; Chonkie neural
chunking is task-specific and not the default, so a plain recursive splitter handles only oversized turns.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

import hashlib

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .catalog import SourceIdentity
from .loaders import Session

CHUNK_CHARS = 2400
OVERLAP = 200


def session_key(s: Session) -> str:
    return f"{s.platform}-{s.session_id}"


def chunk_session(s: Session, ident: SourceIdentity, run_tag: str) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_CHARS, chunk_overlap=OVERLAP)
    docs: list[Document] = []
    for turn in s.turns:
        parts = splitter.split_text(turn.text) if len(turn.text) > CHUNK_CHARS else [turn.text]
        for part_no, part in enumerate(parts):
            content_hash = hashlib.sha256(part.encode("utf-8")).hexdigest()
            chunk_id = hashlib.sha1(f"{session_key(s)}|{turn.seq}|{part_no}|{content_hash}".encode()).hexdigest()
            docs.append(
                Document(
                    id=chunk_id,
                    page_content=part,
                    metadata={
                        "source_path": s.path,
                        "source_sha256": ident.sha256,
                        "session_id": session_key(s),
                        "platform": s.platform,
                        "seq": turn.seq,
                        "part": part_no,
                        "ts": turn.ts,
                        "role": turn.role,
                        "model": turn.model,
                        "content_hash": content_hash,
                        "si_copy_id": ident.si_copy_id,
                        "context_only": True,  # AI chats are context, never evidence (ADR-0101)
                        "run_tag": run_tag,
                    },
                )
            )
    return docs
