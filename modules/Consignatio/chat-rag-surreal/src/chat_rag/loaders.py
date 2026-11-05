"""Source loaders: one file -> one or more Sessions of Turns.

Reuse, not rewrite: Claude Code JSONL, claude.ai exports and ChatGPT official exports are parsed by the existing
Probata atomic tools (modules/Probata/probata/server/tools/parsers/ai_chat, ADR-0035), imported in place. Codex
rollouts have no existing parser, so that one is native here (response_item / message records only; the duplicate
event_msg copies and developer/system messages are skipped). Other export formats (Gemini, Perplexity, markdown
transcripts) are detected by Container Studio's ai_chat detector and are not loaded here yet (see docs/DESIGN.md).

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

import importlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Turn:
    seq: int
    role: str
    text: str
    ts: str | None = None
    model: str | None = None
    event_id: str | None = None


@dataclass
class Session:
    platform: str  # claude-code | codex | claude-ai | chatgpt
    session_id: str
    path: str
    title: str | None = None
    cwd: str | None = None
    turns: list[Turn] = field(default_factory=list)


def _probata_parser(module: str, probata_root: str):
    root = Path(probata_root) if probata_root else _find_probata_root()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return importlib.import_module(f"server.tools.parsers.ai_chat.{module}")


def _find_probata_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "modules" / "Probata" / "probata"
        if (candidate / "server" / "tools" / "parsers" / "ai_chat").is_dir():
            return candidate
    raise RuntimeError("Probata server package not found; set PROBATA_ROOT to modules/Probata/probata")


def _group(records: list[dict], platform: str, path: str) -> list[Session]:
    """Group Probata NormalizedRecord dicts by conversation, keeping file order."""
    sessions: dict[str, Session] = {}
    for rec in records:
        cid = rec.get("conversation_id") or Path(path).stem
        sess = sessions.setdefault(
            cid, Session(platform, cid, path, title=(rec.get("attrs") or {}).get("conversation_title"))
        )
        sess.turns.append(
            Turn(
                seq=len(sess.turns), role=rec.get("role") or "unknown", text=rec["content"],
                ts=rec.get("occurred_at"), event_id=(rec.get("attrs") or {}).get("event_uuid"),
            )
        )
    return list(sessions.values())


def _claude_code_models(path: str) -> dict[str, str]:
    """event uuid -> model, which the Probata parser does not carry."""
    models: dict[str, str] = {}
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue
            model = (evt.get("message") or {}).get("model") if isinstance(evt.get("message"), dict) else None
            if evt.get("uuid") and model:
                models[evt["uuid"]] = model
    return models


def _codex(path: str) -> list[Session]:
    sess: Session | None = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue
            payload = evt.get("payload") or {}
            if evt.get("type") == "session_meta":
                sess = Session("codex", payload.get("id") or Path(path).stem, path, cwd=payload.get("cwd"))
                continue
            if evt.get("type") != "response_item" or payload.get("type") != "message":
                continue
            if payload.get("role") not in ("user", "assistant") or sess is None:
                continue
            text = "\n".join(
                b.get("text", "") for b in payload.get("content") or []
                if isinstance(b, dict) and b.get("type") in ("input_text", "output_text")
            ).strip()
            if text:
                sess.turns.append(Turn(len(sess.turns), payload["role"], text, evt.get("timestamp")))
    return [sess] if sess and sess.turns else []


def _first_line(path: str) -> dict:
    with open(path, encoding="utf-8", errors="replace") as fh:
        try:
            return json.loads(fh.readline())
        except json.JSONDecodeError:
            return {}


def load(path: str, probata_root: str = "") -> list[Session]:
    """Sniff by content (never by folder) and return the file's sessions. Raises ValueError for unsupported formats."""
    suffix = Path(path).suffix.lower()
    if suffix == ".jsonl":
        if _first_line(path).get("type") == "session_meta":
            return _codex(path)
        parser = _probata_parser("claude_code_jsonl", probata_root)
        sessions = _group(parser.parse({"path": path})["records"], "claude-code", path)
        models = _claude_code_models(path)
        for s in sessions:
            for t in s.turns:
                t.model = models.get(t.event_id or "")
        return sessions
    if suffix == ".json":
        data = json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
        first = (data[0] if isinstance(data, list) and data else data) or {}
        if isinstance(first, dict) and "chat_messages" in first:
            parser = _probata_parser("claude_ai_export", probata_root)
            return _group(parser.parse({"path": path})["records"], "claude-ai", path)
        if isinstance(first, dict) and "mapping" in first:
            parser = _probata_parser("chatgpt_official", probata_root)
            return _group(parser.parse({"path": path})["records"], "chatgpt", path)
    raise ValueError(f"unsupported chat format: {path}")
