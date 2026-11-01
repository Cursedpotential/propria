"""Expose native Docstore operations as direct human choices without flattening agent MCP discovery.

Inputs: the caller-authorized Docstore catalog and its existing capabilities/query tools.
Outputs: source-described process summaries, selected schemas and untouched native results.
Effects: discovery reads only; execution invokes exactly the selected operation through
Docstore's existing mode/authorization guards. No new store, index, endpoint or service.
Use for individual sync/index, memory, governance and other operations hidden by wrappers.
"""
from __future__ import annotations

import asyncio
import copy
import json
import re
from typing import Any, Awaitable, Callable

from jsonschema import Draft202012Validator
from referencing import Registry
from starlette.exceptions import HTTPException

PREFIX = 'docstore-op--'


class NotDispatched(HTTPException):
    """Signal that a gate refused a request before any native call was made.

    Inputs: HTTP status and detail, as for HTTPException. Outputs: none; it is raised.
    Side effects: none. Callers may safely release the request ID reserved for the
    attempt, because nothing was sent to the native service. Use plain HTTPException
    for failures that can occur after dispatch, where the ID must stay consumed.
    """
MAX_GROUPS = 24
MAX_OPERATIONS = 192
MAX_SCHEMA_BYTES = 131072
DEADLINE_SECONDS = 30
OPERATION = re.compile(r'^docstore_[A-Za-z0-9_]{1,110}$|^coco_docstore_[A-Za-z0-9_]{1,100}$')
GROUP = re.compile(r'^[a-z][a-z0-9_-]{0,63}$')
Call = Callable[[str, dict[str, Any]], Awaitable[Any]]


def is_operation(name: str) -> bool:
    """Recognize a direct operation menu ID; output only a boolean, with no external effects."""
    return isinstance(name, str) and name.startswith(PREFIX)


def native_pair(tools: list[dict]) -> tuple[str, str]:
    """Resolve the existing authorized wrappers by exact names, never an arbitrary URL or tool."""
    def one(allowed: set[str]) -> dict:
        matches = [t for t in tools if t.get('name') in allowed]
        if len(matches) != 1:
            raise HTTPException(503, 'Docstore operation wrappers are unavailable or ambiguous.')
        return matches[0]
    capabilities = one({'docstore-capabilities', 'docstore_capabilities'})
    query = one({'docstore-query', 'docstore_query'})
    if (capabilities.get('annotations') or {}).get('readOnlyHint') is not True:
        raise HTTPException(503, 'Docstore capability discovery is not declared read-only.')
    return capabilities['name'], query['name']


def payload(result: Any) -> dict:
    """Unwrap bounded MCP envelopes and reject errors before trusting capability metadata."""
    for _ in range(6):
        if not isinstance(result, dict):
            raise HTTPException(502, 'Docstore capability response is not an object.')
        if result.get('isError') or result.get('is_error'):
            raise HTTPException(503, 'Docstore rejected capability discovery.')
        if isinstance(result.get('structuredContent'), dict):
            result = result['structuredContent']
            continue
        content = result.get('content')
        if isinstance(content, list) and len(content) == 1 and content[0].get('type') == 'text':
            try:
                result = json.loads(content[0]['text'])
            except (ValueError, KeyError, TypeError):
                raise HTTPException(502, 'Docstore capability text is not valid JSON.') from None
            continue
        if isinstance(result.get('text'), str) and set(result) <= {'text', 'is_error', 'isError'}:
            try:
                result = json.loads(result['text'])
            except ValueError:
                raise HTTPException(502, 'Docstore capability text is not valid JSON.') from None
            continue
        return result
    raise HTTPException(502, 'Docstore capability envelopes exceed the supported depth.')


def named_operation(name: Any) -> str:
    """Validate source-native operation identity; output the unchanged name or reject it."""
    if not isinstance(name, str) or not OPERATION.fullmatch(name):
        raise HTTPException(502, 'Docstore returned an invalid native operation identity.')
    return name


def summary(row: dict, group: str) -> dict:
    """Build a selectable description from native docstrings, preserving exact identity and effects."""
    name = named_operation(row.get('operation'))
    description = row.get('description')
    if not isinstance(description, str) or not description.strip():
        raise HTTPException(502, 'Docstore operation has no source description.')
    read_only = row.get('read_only') is True
    label = name.removeprefix('coco_').removeprefix('docstore_').replace('_', ' ')
    title = ('Sync / indexing: ' if group == 'index' else group.replace('_', ' ').title() + ': ') + label
    return {
        'name': PREFIX + name, 'title': title, 'description': description,
        'annotations': {'readOnlyHint': read_only, 'destructiveHint': not read_only},
        '_domain': 'docstore', '_kind': 'operation', '_operation': name,
        '_operation_group': group, '_source': 'docstore_capabilities(operation=' + name + ')',
        '_schema_pending': True,
    }


async def discover(call: Call, tools: list[dict]) -> dict:
    """List every authorized native process with its description using read-only group calls.

    Inputs: same-caller wrappers and a bounded call function. Outputs: summaries plus explicit
    coverage warnings. A failed group is partial coverage, not an empty successful sync inventory.
    """
    capabilities, _ = native_pair(tools)
    root = payload(await asyncio.wait_for(call(capabilities, {}), DEADLINE_SECONDS))
    groups = root.get('groups')
    if (not isinstance(groups, list) or len(groups) > MAX_GROUPS or
            any(not isinstance(g, str) or not GROUP.fullmatch(g) for g in groups) or
            len(set(groups)) != len(groups)):
        raise HTTPException(502, 'Docstore capability groups are invalid or unbounded.')
    semaphore = asyncio.Semaphore(4)

    async def group_rows(group: str) -> tuple[list[dict], list[dict]]:
        """Read one capability group; return an explicit warning on transport or schema failure."""
        try:
            async with semaphore:
                data = payload(await call(capabilities, {'group': group}))
            rows = data.get('operations')
            if data.get('group') != group or not isinstance(rows, list) or len(rows) > MAX_OPERATIONS:
                raise HTTPException(502, 'Group response identity or size is invalid.')
            entries = [summary(row, group) for row in rows]
            if len({entry['name'] for entry in entries}) != len(entries):
                raise HTTPException(502, 'Duplicate source operation identity.')
            return entries, []
        except Exception:
            return [], [{'group': group, 'state': 'unavailable', 'reason': 'Native operation metadata could not be verified.'}]

    try:
        outcomes = await asyncio.wait_for(asyncio.gather(*(group_rows(g) for g in groups)), DEADLINE_SECONDS)
    except TimeoutError:
        raise HTTPException(503, 'Docstore operation discovery timed out; coverage is unknown.') from None
    entries = [entry for rows, _ in outcomes for entry in rows]
    warnings = [warning for _, rows in outcomes for warning in rows]
    if len(entries) > MAX_OPERATIONS or len({e['name'] for e in entries}) != len(entries):
        raise HTTPException(502, 'Docstore operation inventory is oversized or contains duplicate identities.')
    return {'tools': entries, 'warnings': warnings, 'groups': groups}


async def inspect(call: Call, tools: list[dict], menu_name: str) -> dict:
    """Read the exact chosen operation schema; do not fetch other schemas or execute anything."""
    capabilities, _ = native_pair(tools)
    if not is_operation(menu_name):
        raise HTTPException(400, 'Expected a direct Docstore operation selection.')
    operation = named_operation(menu_name[len(PREFIX):])
    data = payload(await asyncio.wait_for(call(capabilities, {'operation': operation}), DEADLINE_SECONDS))
    group = data.get('group')
    schema = data.get('input_schema')
    if (data.get('operation') != operation or data.get('invoke') != 'docstore_query' or
            not isinstance(group, str) or not GROUP.fullmatch(group) or not isinstance(schema, dict)):
        raise HTTPException(502, 'Selected operation schema does not match the native source contract.')
    if len(json.dumps(schema).encode()) > MAX_SCHEMA_BYTES:
        raise HTTPException(502, 'Selected operation schema exceeds the supported bound.')
    try:
        Draft202012Validator.check_schema(schema)
    except Exception:
        raise HTTPException(502, 'Native operation input schema is invalid.') from None
    item = summary(data, group)
    item['inputSchema'] = copy.deepcopy(schema)
    item['_schema_pending'] = False
    return item


async def human_catalog(call: Call, tools: list[dict]) -> dict:
    """Populate the full human menu automatically; users never have to call discover or inspect.

    Source descriptions and identities are listed for every returned operation. Full input schemas
    are fetched in bounded parallel reads. Unverifiable entries stay visible but disabled, with
    explicit per-operation warnings, instead of being silently omitted or treated as executable.
    """
    result = await discover(call, tools)
    semaphore = asyncio.Semaphore(4)

    async def schema_for(item: dict) -> dict:
        """Resolve one menu input form, preserving its visible source summary on failure."""
        try:
            async with semaphore:
                return await inspect(call, tools, item['name'])
        except Exception:
            return dict(item, _unavailable_reason='Input schema is unavailable; this process cannot run yet.')

    try:
        expanded = await asyncio.wait_for(asyncio.gather(*(schema_for(t) for t in result['tools'])), DEADLINE_SECONDS)
    except TimeoutError:
        expanded = [dict(t, _unavailable_reason='Schema collection timed out; refresh before running.') for t in result['tools']]
    warnings = result['warnings'] + [
        {'operation': t['_operation'], 'state': 'unavailable', 'reason': t['_unavailable_reason']}
        for t in expanded if t.get('_unavailable_reason')
    ]
    return dict(result, tools=expanded, warnings=warnings)


async def invoke(call: Call, tools: list[dict], menu_name: str, arguments: dict,
                 *, read_only: bool = False, confirmed: bool = False) -> Any:
    """Execute precisely the manually selected operation through Docstore's existing write gate.

    Inputs are revalidated against a freshly read native schema, not browser-controlled metadata.
    Output is the unmodified native receipt. No retries or state changes occur on a read-only route
    when the selected process writes; explicit confirmation is required before forwarding writes.
    """
    _, query = native_pair(tools)
    tool = await inspect(call, tools, menu_name)
    try:
        Draft202012Validator(tool['inputSchema'], registry=Registry()).validate(arguments)
    except Exception:
        raise HTTPException(422, 'Inputs do not match the current selected operation schema.') from None
    declared_read = tool['annotations']['readOnlyHint'] is True
    if read_only and not declared_read:
        raise NotDispatched(409, 'This process writes; use the explicitly authorized execute action.')
    if not declared_read and confirmed is not True:
        raise NotDispatched(409, 'Explicit confirmation is required for the selected sync/write process.')
    return await call(query, {'operation': tool['_operation'], 'arguments': arguments,
                              'mode': 'read' if declared_read else 'write'})


def guidance() -> str:
    """Direct sync/index and other native operations remain separate manual menu choices.

    The Docstore human menu expands every advertised operation group, showing native descriptions
    and input forms without requiring the person to run discovery steps. The native index group
    is labeled Sync / indexing. Select the exact process; listing it never starts a sync.
    An unavailable schema is visible but disabled, and partial group coverage is reported.

    Agents keep five initial controls. Discover with a focused query such as sync, inspect the
    returned docstore-op-- name, then read or execute that exact name with its own arguments.
    Writes require confirmed=true and the existing request ID; the adapter rechecks the native
    schema and forwards mode=write through docstore_query. Native guards and receipts remain
    authoritative. No unrelated process, full-corpus refresh, or global rule is selected implicitly.
    This is Docstore's synchronization/indexing surface, not the separate Think methodology menu,
    a new standalone Sync plugin, or an assertion that local Memsearch/CCC services are connected.
    """
    import inspect as inspect_module
    return inspect_module.getdoc(guidance) or ''
