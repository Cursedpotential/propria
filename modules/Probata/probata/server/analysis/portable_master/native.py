"""Decode retained AI exports without normalization or context admission gates.

Inputs: bounded native content and exact caller-supplied source-version receipt.
Outputs: lossless components plus existing chatminer display projections.
Effects: none. Use inside a server adapter; never send bodies through history.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from server.vendored.chatminer.parsers.chatgpt_official import ChatGptOfficialParser
from server.vendored.chatminer.parsers.chatgpt_share import ChatGptShareParser

from .reopen import MAX_FILE_BYTES, MAX_RECORDS, MasterInvalid, _json


@dataclass(frozen=True)
class NativeExport:
    """Carry bounded decoder output within a worker, not Temporal history.

    Inputs/outputs: source receipt, scoped identity, native components and issues.
    Effects: none. Select instead of normalized human-message records for AI.
    """
    source: dict
    conversation_id: str | None
    conversation_locator: str
    components: list[dict]
    issues: list[str]


def pointer_token(value: str) -> str:
    """Escape a native JSON key; inputs: key; outputs: pointer token; effects: none."""
    return value.replace("~", "~0").replace("/", "~1")


def decode(source: dict, raw: bytes) -> list[NativeExport]:
    """Decode one declared ChatGPT JSON or share-Markdown export losslessly.

    Inputs: source receipt with id/format and optional account namespace, bytes.
    Outputs: one component list per native conversation, preserving unknowns.
    Effects: none; no source hashing, PG, evidence or network. Pick before pure
    composition; unsupported formats fail decoding without rejecting context storage.
    """
    if not raw or len(raw) > MAX_FILE_BYTES:
        raise MasterInvalid("empty or over-budget decoder input; retain source as context")
    if not source.get("id"):
        raise MasterInvalid("source-version identity is required")
    if source.get("platform") != "chatgpt":
        raise MasterInvalid("this adapter supports ChatGPT; retain other providers independently")
    source = copy.deepcopy(source)
    source.update(kind="ai_export", classification="ai_context")
    source.setdefault("availability", "active")
    if source.get("format") == "chatgpt-share-markdown":
        return [_markdown(source, raw.decode("utf-8"))]
    if source.get("format") != "chatgpt-official-json":
        raise MasterInvalid("unsupported native profile; retain as context with parser issue")
    value = _json(raw)
    conversations = value if isinstance(value, list) else [value]
    if not conversations or len(conversations) > MAX_RECORDS:
        raise MasterInvalid("empty or over-budget conversation list")
    results, total = [], 0
    projector = ChatGptOfficialParser()
    for index, conversation in enumerate(conversations):
        if not isinstance(conversation, dict) or not isinstance(conversation.get("mapping"), dict):
            raise MasterInvalid("unsupported native conversation shape; retain original context")
        locator = f"/{index}" if isinstance(value, list) else ""
        native_id = conversation.get("conversation_id") or conversation.get("id")
        if not isinstance(native_id, str) or not native_id:
            native_id = None
        metadata = {k: v for k, v in conversation.items() if k != "mapping"}
        components = [{"locator": locator + "/@metadata", "native_id": None,
                       "kind": "conversation.metadata", "value": metadata, "text": None}]
        issues = []
        for node_id, node in conversation["mapping"].items():
            total += 1
            if total > MAX_RECORDS:
                raise MasterInvalid("native nodes exceed this bounded decoder budget")
            component = {"locator": locator + "/mapping/" + pointer_token(node_id),
                         "native_id": node_id, "kind": "chat.node", "value": copy.deepcopy(node), "text": None}
            if isinstance(node, dict) and isinstance(node.get("message"), dict):
                message = node["message"]
                # Reuse the retained decoder only as a display projection. Its UUID,
                # stripping, skipped system/empty nodes never decide retained content.
                try:
                    display = projector._parse_message(message, total - 1)
                    if display is not None:
                        component["display"] = {"text": display.content,
                                                "role": display.sender_role.value}
                except (TypeError, ValueError, AttributeError, OverflowError):
                    issues.append("display projection unavailable: " + component["locator"])
                content = message.get("content")
                if isinstance(content, str):
                    component["text"] = content
                elif isinstance(content, dict) and isinstance(content.get("parts"), list):
                    component["text"] = "\n".join(p for p in content["parts"] if isinstance(p, str))
                author = message.get("author")
                component["role"] = str(author.get("role") or "unknown") if isinstance(author, dict) else "unknown"
            components.append(component)
        results.append(NativeExport(source, native_id, locator, components, issues))
    return results


def _markdown(source: dict, text: str) -> NativeExport:
    """Partition share Markdown exactly while reusing the existing turn parser.

    Inputs: source receipt/text. Outputs: native character spans and display hints.
    Effects: none. No-ID turns remain occurrence-scoped; gaps/headers are retained
    visibly and block claims of complete semantic interpretation.
    """
    parser = ChatGptShareParser()
    parsed = parser.parse_content(text)
    links = {m.group(0).rsplit("/", 1)[1] for m in parser._LINK_RE.finditer(text)}
    conversation_id = next(iter(links)) if len(links) == 1 else None
    components, cursor, issues = [], 0, ["Markdown has no native turn IDs; no automatic overlap alignment"]
    for message in parsed[0].messages if parsed else []:
        start = text.find(message.content, cursor)
        if start < 0:
            issues.append("display-only parser output lacks an exact native span")
            continue
        if start > cursor:
            components.append(_fragment(text, cursor, start, "export.fragment"))
        end = start + len(message.content)
        component = _fragment(text, start, end, "chat.message")
        component["role"] = message.sender_role.value
        components.append(component)
        cursor = end
    if cursor < len(text):
        components.append(_fragment(text, cursor, len(text), "export.fragment"))
    if len(components) > MAX_RECORDS:
        raise MasterInvalid("Markdown components exceed decoder budget")
    return NativeExport(source, conversation_id, "", components, issues)


def _fragment(text, start, end, kind):
    """Retain an exact character span; inputs: text/range; outputs: component; effects: none."""
    return {"locator": f"chars:{start}:{end}", "native_id": None, "kind": kind,
            "value": text[start:end], "text": text[start:end]}


def inventory_json(raw: bytes) -> dict[str, Any]:
    """Independently inventory all JSON conversation metadata and mapping nodes.

    Inputs: original JSON bytes. Outputs: locator-to-native-value expectations.
    Effects: none. Select for completeness comparison, never derive expectations
    from decoder output or a master's producer-authored coverage rows.
    """
    if len(raw) > MAX_FILE_BYTES:
        raise MasterInvalid("independent inventory exceeds byte budget")
    value = _json(raw)
    result = {}
    for index, conversation in enumerate(value if isinstance(value, list) else [value]):
        prefix = f"/{index}" if isinstance(value, list) else ""
        result[prefix + "/@metadata"] = {k: v for k, v in conversation.items() if k != "mapping"}
        for node_id, node in conversation["mapping"].items():
            result[prefix + "/mapping/" + pointer_token(node_id)] = node
            if len(result) > MAX_RECORDS:
                raise MasterInvalid("independent inventory exceeds component budget")
    return result


def verify_export(master, source_id: str, raw: bytes, format_id: str, conversation_locator: str = "") -> dict:
    """Compare saved native contributions with an independently reread export.

    Inputs: reopened master, exact source version, source bytes/profile and optional
    array-conversation locator. Outputs: per-export content coverage/errors.
    Effects: none. Select after composition; never as a context admission gate or
    proof that all other conversations/assets in an export container are covered.
    """
    if len(raw) > MAX_FILE_BYTES:
        raise MasterInvalid("independent export verification exceeds byte budget")
    values = {}
    errors = []
    for unit in master.records["units"]:
        for ref in unit["source_refs"]:
            if ref["source_id"] == source_id:
                locator = ref["locator"]
                if locator in values:
                    errors.append("duplicate contribution locator: " + locator)
                values[locator] = unit.get("extensions", {}).get("propria.native")
    if format_id == "chatgpt-official-json":
        expected = inventory_json(raw)
        if conversation_locator:
            expected = {k: v for k, v in expected.items() if k.startswith(conversation_locator + "/")}
            values = {k: v for k, v in values.items() if k.startswith(conversation_locator + "/")}
        if not expected or set(expected) != set(values):
            errors.append("independent native inventory membership differs")
        import json
        for locator, value in expected.items():
            if json.dumps(values.get(locator), sort_keys=True, allow_nan=False) != json.dumps(value, sort_keys=True, allow_nan=False):
                errors.append("native component differs: " + locator)
    elif format_id == "chatgpt-share-markdown":
        text = raw.decode("utf-8")
        cursor = 0
        try:
            spans = sorted((int(k.split(":")[1]), int(k.split(":")[2]), k, v) for k, v in values.items()
                           if k.startswith("chars:") and len(k.split(":")) == 3)
            if len(spans) != len(values) or not spans:
                errors.append("Markdown contribution spans missing or malformed")
            for start, end, locator, value in spans:
                if start != cursor or end <= start or end > len(text) or value != text[start:end]:
                    errors.append("Markdown gap/overlap/content mismatch: " + locator)
                cursor = end
            if cursor != len(text):
                errors.append("Markdown tail is not retained")
        except (ValueError, IndexError):
            errors.append("invalid Markdown contribution range")
    else:
        raise MasterInvalid("unsupported independent verification profile")
    return {"source_version_id": source_id, "master_id": master.manifest["master_id"],
            "generation": master.manifest["generation"], "passed": not errors, "errors": errors,
            "scope": "One supplied export/conversation; whole-container/asset closure remains separate"}
