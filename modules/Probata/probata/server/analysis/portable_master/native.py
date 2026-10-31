"""Decode retained AI exports without normalization or context admission gates.

Inputs: bounded native content and exact caller-supplied source-version receipt.
Outputs: lossless components plus existing chatminer display projections.
Effects: none. Use inside a server adapter; never send bodies through history.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from typing import Any

from server.vendored.chatminer.parsers.chatgpt_official import ChatGptOfficialParser
from server.vendored.chatminer.parsers.chatgpt_share import ChatGptShareParser
from server.vendored.chatminer.parsers.claude_code import ClaudeCodeParser
from server.vendored.chatminer.parsers.claude_md import ClaudeMdParser
from server.vendored.chatminer.parsers.gemini_json import GeminiJsonParser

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
    """Decode a declared native, DOM, Markdown or extracted-page profile.

    Inputs: source receipt with id/format and optional account namespace, bytes.
    Outputs: one component list per native conversation, preserving unknowns.
    Effects: none; no source hashing, PG, evidence or network. Pick before pure
    composition; unsupported formats fail decoding without rejecting context storage.
    """
    if not raw or len(raw) > MAX_FILE_BYTES:
        raise MasterInvalid("empty or over-budget decoder input; retain source as context")
    if not source.get("id"):
        raise MasterInvalid("source-version identity is required")
    source = copy.deepcopy(source)
    source.update(kind="ai_export", classification="ai_context")
    source.setdefault("availability", "active")
    profile = source.get("format")
    if profile in ("claude-ai-json", "gemini-json"):
        required_provider = "claude" if profile == "claude-ai-json" else "gemini"
        if source.get("platform") != required_provider:
            raise MasterInvalid("declared native profile and provider disagree")
        return _sequence_json(source, raw)
    if profile == "claude-code-jsonl":
        if source.get("platform") != "claude":
            raise MasterInvalid("Claude Code profile requires Claude provider")
        return [_code_jsonl(source, raw)]
    if profile == "browser-role-html":
        return [_html(source, raw)]
    if profile == "print-role-pages":
        return [_print_pages(source, raw)]
    if profile == "role-markdown":
        return [
            NativeExport(
                source,
                None,
                "",
                _role_markdown(raw),
                ["role Markdown has no native IDs; ordered-context association is separate"],
            )
        ]
    if source.get("platform") != "chatgpt":
        raise MasterInvalid("unsupported declared provider/profile; retain original context")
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
        native_id = _native_id(conversation.get("conversation_id"), conversation.get("id"))
        metadata = {k: v for k, v in conversation.items() if k != "mapping"}
        components = [
            {
                "locator": locator + "/@metadata",
                "native_id": None,
                "kind": "conversation.metadata",
                "value": metadata,
                "text": None,
            }
        ]
        issues = []
        for node_id, node in conversation["mapping"].items():
            total += 1
            if total > MAX_RECORDS:
                raise MasterInvalid("native nodes exceed this bounded decoder budget")
            component = {
                "locator": locator + "/mapping/" + pointer_token(node_id),
                "native_id": node_id,
                "kind": "chat.node",
                "value": copy.deepcopy(node),
                "text": None,
            }
            if isinstance(node, dict) and isinstance(node.get("message"), dict):
                message = node["message"]
                # Reuse the retained decoder only as a display projection. Its UUID,
                # stripping, skipped system/empty nodes never decide retained content.
                try:
                    display = projector._parse_message(message, total - 1)
                    if display is not None:
                        component["display"] = {"text": display.content, "role": display.sender_role.value}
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


def _native_id(*values):
    """Accept one consistent native identity; inputs: candidate IDs; outputs: ID/None; effects: none."""
    ids = {v for v in values if isinstance(v, str) and v}
    return next(iter(ids)) if len(ids) == 1 else None


def _sequence_json(source, raw):
    """Retain every Claude/Gemini native list entry and all non-message metadata.

    Inputs: declared receipt/JSON. Outputs: native exports. Effects: none. Adapts
    existing Claude text/block selection and Gemini display parser, preserving
    empties, unknown roles, tool blocks and non-object entries independently.
    """
    value = _json(raw)
    conversations = value if isinstance(value, list) else [value]
    field = "chat_messages" if source["format"] == "claude-ai-json" else "messages"
    results, count = [], 0
    for index, conversation in enumerate(conversations):
        if not isinstance(conversation, dict) or not isinstance(conversation.get(field), list):
            raise MasterInvalid("declared native conversation lacks its message array")
        locator = f"/{index}" if isinstance(value, list) else ""
        cid = _native_id(conversation.get("uuid"), conversation.get("conversation_id"), conversation.get("id"))
        components = [
            {
                "locator": locator + "/@metadata",
                "native_id": None,
                "kind": "conversation.metadata",
                "value": {k: v for k, v in conversation.items() if k != field},
                "text": None,
            }
        ]
        issues = [] if cid else ["native conversation identity absent or conflicting; source scoped"]
        for position, message in enumerate(conversation[field]):
            count += 1
            if count > MAX_RECORDS:
                raise MasterInvalid("native message inventory exceeds decoder budget")
            text, role, mid = None, None, None
            if isinstance(message, dict):
                mid = _native_id(message.get("uuid"), message.get("id"), message.get("message_id"))
                role = message.get("sender") if field == "chat_messages" else message.get("author")
                if field == "chat_messages":
                    if isinstance(message.get("text"), str):
                        text = message["text"]
                    elif isinstance(message.get("content"), list):
                        text = "\n".join(
                            b["text"]
                            for b in message["content"]
                            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
                        )
                elif isinstance(message.get("content"), str):
                    text = message["content"]
                    # Existing donor is display-only; its UUID and role fallback
                    # never decide native identity or the retained role.
                    try:
                        projected = GeminiJsonParser().parse_content(json.dumps({"messages": [message]}))
                        if projected and projected[0].messages and projected[0].messages[0].content == text:
                            text = projected[0].messages[0].content
                    except (ValueError, TypeError, AttributeError, OverflowError):
                        issues.append("Gemini display projection unavailable at " + str(position))
            components.append(
                {
                    "locator": locator + f"/{field}/{position}",
                    "native_id": mid,
                    "kind": "chat.message",
                    "value": copy.deepcopy(message),
                    "text": text,
                    "role": role if isinstance(role, str) else "unknown",
                    "representation": "native_text",
                }
            )
        results.append(NativeExport(source, cid, locator, components, issues))
    if not results:
        raise MasterInvalid("native export has no conversation objects")
    return results


def _code_jsonl(source, raw):
    """Retain Claude Code lines including unknown records, blanks and malformed fragments.

    Inputs: receipt/UTF-8 JSONL. Outputs: source-scoped export unless all session IDs
    agree. Effects: none. Existing ClaudeCodeParser supplies optional display only;
    exact lines, nested messages, tool payloads and skipped records survive.
    """
    text = raw.decode("utf-8")
    components, ids, issues, offset = [], set(), [], 0
    for number, line in enumerate(text.splitlines(keepends=True)):
        if number >= MAX_RECORDS:
            raise MasterInvalid("JSONL lines exceed decoder budget")
        component = _fragment(text, offset, offset + len(line), "export.fragment")
        component["representation"] = "native_jsonl"
        try:
            obj = _json(line)
            if isinstance(obj, dict):
                sid = _native_id(obj.get("sessionId"), obj.get("session_id"))
                if sid:
                    ids.add(sid)
                message = obj.get("message", obj)
                if isinstance(message, dict):
                    role, body = message.get("role", obj.get("type")), message.get("content")
                    component["role"] = role if isinstance(role, str) else "unknown"
                    component["kind"] = "chat.message" if role else "export.fragment"
                    component["text"] = body if isinstance(body, str) else None
                    if isinstance(body, list):
                        component["text"] = "\n".join(
                            b["text"]
                            for b in body
                            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
                        )
                    try:
                        projected = ClaudeCodeParser().parse_content(line)
                        if projected and projected[0].messages:
                            component["display"] = {"text": projected[0].messages[0].content}
                    except (ValueError, TypeError, AttributeError, KeyError):
                        issues.append(f"display unavailable at JSONL line {number + 1}")
        except ValueError:
            if line.strip():
                issues.append(f"unparsed JSONL line {number + 1} retained exactly")
        components.append(component)
        offset += len(line)
    cid = next(iter(ids)) if len(ids) == 1 else None
    if not cid:
        issues.append("session identity absent or mixed; source scoped")
    return NativeExport(source, cid, "", components, issues)


def _dom_value(node):
    """Serialize parsed DOM values without flattening markup; inputs: node; outputs: JSON; effects: none."""
    from bs4 import Tag

    if not isinstance(node, Tag):
        return {"node_type": type(node).__name__, "text": str(node)}
    return {"tag": node.name, "attrs": copy.deepcopy(node.attrs), "children": [_dom_value(c) for c in node.children]}


def _html_inventory(raw):
    """Inventory a declared role-marked browser DOM with explicit component placeholders.

    Inputs: original UTF-8 HTML. Outputs: components, soup and role elements.
    Effects: none, no scripts/network execution. Reuses BeautifulSoup; lexical
    export wrapper fidelity stays with the retained original, not this DOM profile.
    """
    from bs4 import BeautifulSoup, Tag

    soup = BeautifulSoup(raw.decode("utf-8"), "html.parser")
    roles = [
        node
        for node in soup.find_all(None, {"data-message-author-role": True})
        if not any(isinstance(parent, Tag) and parent.has_attr("data-message-author-role") for parent in node.parents)
    ]
    if len(roles) > MAX_RECORDS:
        raise MasterInvalid("HTML role nodes exceed decoder budget")
    locators = {id(node): f"dom:role/{index}" for index, node in enumerate(roles)}

    def skeleton(node):
        if id(node) in locators:
            return {"component_locator": locators[id(node)]}
        if not isinstance(node, Tag):
            return {"node_type": type(node).__name__, "text": str(node)}
        return {"tag": node.name, "attrs": copy.deepcopy(node.attrs), "children": [skeleton(c) for c in node.children]}

    values = {"dom:document": skeleton(soup)}
    values.update({locators[id(node)]: _dom_value(node) for node in roles})
    return values, soup, roles


def _html(source, raw):
    """Decode role-marked browser HTML as DOM contributions plus rendered text.

    Inputs: declared receipt/HTML. Outputs: export with DOM locators/representation.
    Effects: none. No generic role guessing, script execution or HTML rendering;
    use JSON profiles for native payloads and print pages for PDF/OCR provenance.
    """
    values, soup, roles = _html_inventory(raw)
    components = [
        {
            "locator": "dom:document",
            "native_id": None,
            "kind": "export.metadata",
            "value": values["dom:document"],
            "text": None,
            "representation": "parsed_html_dom",
        }
    ]
    for index, node in enumerate(roles):
        locator = f"dom:role/{index}"
        components.append(
            {
                "locator": locator,
                "native_id": None,
                "kind": "chat.message",
                "value": values[locator],
                "text": node.get_text(),
                "role": str(node["data-message-author-role"]),
                "representation": "rendered_text",
            }
        )
    cids = set()
    if source.get("platform") == "chatgpt":
        for link in soup.find_all("link", rel="canonical"):
            match = ChatGptShareParser._LINK_RE.fullmatch(link.get("href", ""))
            if match:
                cids.add(match.group(0).rsplit("/", 1)[1])
    issues = ["HTML DOM preserves parsed nodes, not lexical wrapper bytes; original remains retained"]
    if not roles:
        issues.append("no declared role nodes; full DOM retained without guessed turns")
    return NativeExport(source, next(iter(cids)) if len(cids) == 1 else None, "", components, issues)


def _print_inventory(raw):
    """Inventory complete page text with exact page-local character spans.

    Inputs: declared extractor output pages. Outputs: values/roles/text and metadata.
    Effects: none. Does not extract or OCR PDFs; source binary stays a separate asset.
    """
    value = _json(raw)
    if not isinstance(value, dict) or not isinstance(value.get("pages"), list):
        raise MasterInvalid("print profile requires retained extractor pages")
    components = [
        {
            "locator": "/@metadata",
            "native_id": None,
            "kind": "export.metadata",
            "value": {k: v for k, v in value.items() if k != "pages"},
            "text": None,
        }
    ]
    for index, page in enumerate(value["pages"]):
        if not isinstance(page, dict) or not isinstance(page.get("text"), str):
            raise MasterInvalid("print page requires exact text")
        text, base = page["text"], f"/pages/{index}"
        components.append(
            {
                "locator": base + "/@metadata",
                "native_id": None,
                "kind": "page.metadata",
                "value": {k: v for k, v in page.items() if k != "text"},
                "text": None,
            }
        )
        matches = list(re.finditer(r"(?m)^(User|Assistant|Human|Claude|Gemini|Model|Tool):[ \t]?", text))
        boundaries = sorted({0, len(text), *(m.start() for m in matches)})
        by_start = {m.start(): m for m in matches}
        for start, end in zip(boundaries, boundaries[1:]):
            match = by_start.get(start)
            component = {
                "locator": base + f"/text/chars:{start}:{end}",
                "native_id": None,
                "kind": "chat.message" if match else "export.fragment",
                "value": text[start:end],
                "text": text[match.end() : end].removesuffix("\n") if match else None,
                "role": match.group(1).lower() if match else "unknown",
            }
            components.append(component)
        if len(components) > MAX_RECORDS:
            raise MasterInvalid("print page components exceed decoder budget")
    return components


def _print_pages(source, raw):
    """Decode separately retained print/PDF extraction without promoting OCR certainty.

    Inputs: source extraction provenance and page-text JSON. Outputs: source-scoped
    export. Effects: none. Use only after a selectable existing PDF/OCR tool has
    produced pages; never treat extracted text as the original binary.
    """
    provenance = source.get("extensions", {}).get("propria.extraction", {})
    representation = provenance.get("representation")
    if representation not in ("pdf_text", "ocr_text", "print_text") or not provenance.get("tool"):
        raise MasterInvalid("print pages require tool and representation provenance")
    components = _print_inventory(raw)
    for component in components:
        component["representation"] = representation
    return NativeExport(
        source,
        None,
        "",
        components,
        ["page text requires source binary and extraction provenance; no inferred chat identity"],
    )


def _role_markdown(raw):
    """Partition role Markdown with retained donor markers and exact source spans.

    Inputs: UTF-8 bytes. Outputs: complete component partition. Effects: none.
    Reuses ClaudeMdParser's human/assistant patterns, preserving gaps and empty
    turns. Code-fenced markers are content, not new messages. No native ID invented.
    """
    text, cursor, starts, fence = raw.decode("utf-8"), 0, [], None
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        marker = re.match(r"(`{3,}|~{3,})", stripped)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
        if fence is None and not marker:
            for role, patterns in (
                ("user", ClaudeMdParser._USER_PATTERNS),
                ("assistant", ClaudeMdParser._ASSISTANT_PATTERNS),
            ):
                match = next((p.match(line) for p in patterns if p.match(line)), None)
                if match:
                    starts.append((cursor, cursor + match.end(), role))
                    break
        cursor += len(line)
    boundaries = sorted({0, len(text), *(start for start, _, _ in starts)})
    heads = {start: (body, role) for start, body, role in starts}
    components = []
    for start, end in zip(boundaries, boundaries[1:]):
        head = heads.get(start)
        component = _fragment(text, start, end, "chat.message" if head else "export.fragment")
        component["text"] = text[head[0] : end].removesuffix("\n") if head else None
        component["role"] = head[1] if head else "unknown"
        component["representation"] = "markdown_text"
        components.append(component)
    if len(components) > MAX_RECORDS:
        raise MasterInvalid("role Markdown exceeds decoder budget")
    return components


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
    return {
        "locator": f"chars:{start}:{end}",
        "native_id": None,
        "kind": kind,
        "value": text[start:end],
        "text": text[start:end],
    }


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


def inventory_native(raw: bytes, format_id: str) -> dict[str, Any]:
    """Independently inventory the original declared profile, without producer rows.

    Inputs: original bytes/profile. Outputs: exact native component expectations.
    Effects: none. HTML scope is parsed DOM, print scope is extractor pages, JSONL
    scope is original lines; none asserts OCR correctness or wrapper-byte identity.
    """
    if len(raw) > MAX_FILE_BYTES:
        raise MasterInvalid("independent native inventory exceeds byte budget")
    if format_id == "chatgpt-official-json":
        return inventory_json(raw)
    if format_id in ("claude-ai-json", "gemini-json"):
        value = _json(raw)
        result = {}
        field = "chat_messages" if format_id == "claude-ai-json" else "messages"
        for ci, conversation in enumerate(value if isinstance(value, list) else [value]):
            prefix = f"/{ci}" if isinstance(value, list) else ""
            result[prefix + "/@metadata"] = {k: v for k, v in conversation.items() if k != field}
            for index, message in enumerate(conversation[field]):
                result[prefix + f"/{field}/{index}"] = message
            if len(result) > MAX_RECORDS:
                raise MasterInvalid("independent native inventory exceeds record budget")
        return result
    if format_id == "browser-role-html":
        return _html_inventory(raw)[0]
    if format_id == "print-role-pages":
        return {c["locator"]: c["value"] for c in _print_inventory(raw)}
    if format_id == "role-markdown":
        return {c["locator"]: c["value"] for c in _role_markdown(raw)}
    if format_id == "claude-code-jsonl":
        text, cursor = raw.decode("utf-8"), 0
        lines: dict[str, Any] = {}
        for line in text.splitlines(keepends=True):
            lines[f"chars:{cursor}:{cursor + len(line)}"] = line
            cursor += len(line)
            if len(lines) > MAX_RECORDS:
                raise MasterInvalid("independent JSONL inventory exceeds record budget")
        return lines
    raise MasterInvalid("unsupported independent native profile")


def source_value(unit: dict, ref: dict, units: dict) -> Any:
    """Resolve one source contribution, including factored shared text.

    Inputs: retained unit/source ref/unit lookup. Outputs: native source value.
    Effects: none. Pick for source-specific review/verification after cross-format
    composition; the primary unit's native value alone is not every contribution.
    """
    try:
        return _source_value(unit, ref, units)
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise MasterInvalid("invalid source contribution structure: " + str(exc)) from exc


def resolve_locator(master, mapping: dict) -> Any:
    """Resolve a versioned source locator without allowing v2 to fall back to v1 data.

    Inputs: retained master/draft and ai-master-locator/v1 or v2 mapping. Outputs:
    exact source-native value. Effects: none. Consumers should select this strict
    entrypoint over source_value when a locator contract is available. v2 requires
    one matching contribution and source-native-value/v1; v1 requires primary data.
    """
    try:
        if (
            mapping["master_id"] != master.manifest["master_id"]
            or mapping["generation"] != master.manifest["generation"]
        ):
            raise MasterInvalid("locator belongs to a different master generation")
        units = {u["id"]: u for u in master.records["units"]}
        unit = units[mapping["unit_id"]]
        ref = {"source_id": mapping["source_version_id"], "locator": mapping["native_locator"]}
        if ref not in unit["source_refs"] or ref["source_id"] not in {s["id"] for s in master.manifest["sources"]}:
            raise MasterInvalid("locator has no retained source reference")
        if mapping["contract"] == "ai-master-locator/v1":
            if mapping["native_value_pointer"] != "/extensions/propria.native":
                raise MasterInvalid("v1 locator requires primary native pointer")
            return copy.deepcopy(unit["extensions"]["propria.native"])
        if (
            mapping["contract"] != "ai-master-locator/v2"
            or mapping.get("native_resolver") != "source-native-value/v1"
            or mapping["native_value_pointer"] != "/extensions/propria.contributions"
        ):
            raise MasterInvalid("unsupported source locator contract or resolver")
        matching = [c for c in unit["extensions"].get("propria.contributions", []) if c["source_ref"] == ref]
        if len(matching) != 1:
            raise MasterInvalid("v2 locator requires exactly one matching source contribution")
        return source_value(unit, ref, units)
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise MasterInvalid("invalid source locator structure: " + str(exc)) from exc


def _source_value(unit, ref, units):
    """Resolve validated contribution parts; inputs: unit/ref/lookup; outputs: value; effects: none."""
    contributions = [c for c in unit["extensions"].get("propria.contributions", []) if c["source_ref"] == ref]
    if not contributions:
        if "propria.native" not in unit["extensions"]:
            raise MasterInvalid("source contribution is unavailable")
        return unit["extensions"]["propria.native"]
    if len(contributions) != 1:
        raise MasterInvalid("source contribution is ambiguous")
    contribution = contributions[0]
    value = copy.deepcopy(contribution["template"])
    paths: set[tuple[Any, ...]] = set()
    for slot in contribution["text_slots"]:
        path = tuple(slot["path"])
        if path in paths or any(path[: len(p)] == p or p[: len(path)] == path for p in paths):
            raise MasterInvalid("overlapping contribution replacement paths")
        paths.add(path)
        pieces = []
        for part in slot["parts"]:
            if "literal" in part:
                if not isinstance(part["literal"], str):
                    raise MasterInvalid("contribution literal is not text")
                pieces.append(part["literal"])
            else:
                target = units.get(part["unit_id"])
                if target is None:
                    raise MasterInvalid("shared contribution unit is missing")
                index = part["content_index"]
                if type(index) is not int or not 0 <= index < len(target["content"]):
                    raise MasterInvalid("shared contribution content index is invalid")
                content = target["content"][index]
                if content.get("type") != "text":
                    raise MasterInvalid("shared contribution text is unavailable")
                start, end = part["start"], part["end"]
                if type(start) is not int or type(end) is not int or not 0 <= start <= end <= len(content["text"]):
                    raise MasterInvalid("shared contribution range is invalid")
                pieces.append(content["text"][start:end])
        replacement = "".join(pieces)
        if not slot["path"]:
            value = replacement
        else:
            target = value
            for key in slot["path"][:-1]:
                target = target[key]
            if target[slot["path"][-1]] is not None:
                raise MasterInvalid("contribution replacement does not address a placeholder")
            target[slot["path"][-1]] = replacement
    return value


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
    unit_lookup = {u["id"]: u for u in master.records["units"]}
    for unit in master.records["units"]:
        for ref in unit["source_refs"]:
            if ref["source_id"] == source_id:
                locator = ref["locator"]
                if locator in values:
                    errors.append("duplicate contribution locator: " + locator)
                try:
                    values[locator] = source_value(unit, ref, unit_lookup)
                except MasterInvalid as exc:
                    errors.append("invalid contribution at " + locator + ": " + str(exc))
    if format_id != "chatgpt-share-markdown":
        expected = inventory_native(raw, format_id)
        if conversation_locator:
            expected = {k: v for k, v in expected.items() if k.startswith(conversation_locator + "/")}
            values = {k: v for k, v in values.items() if k.startswith(conversation_locator + "/")}
        if not expected or set(expected) != set(values):
            errors.append("independent native inventory membership differs")
        for locator, value in expected.items():
            if json.dumps(values.get(locator), sort_keys=True, allow_nan=False) != json.dumps(
                value, sort_keys=True, allow_nan=False
            ):
                errors.append("native component differs: " + locator)
    elif format_id == "chatgpt-share-markdown":
        text = raw.decode("utf-8")
        cursor = 0
        try:
            spans = sorted(
                (int(k.split(":")[1]), int(k.split(":")[2]), k, v)
                for k, v in values.items()
                if k.startswith("chars:") and len(k.split(":")) == 3
            )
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
    return {
        "source_version_id": source_id,
        "master_id": master.manifest["master_id"],
        "generation": master.manifest["generation"],
        "passed": not errors,
        "errors": errors,
        "scope": "One supplied export/conversation; whole-container/asset closure remains separate",
    }
