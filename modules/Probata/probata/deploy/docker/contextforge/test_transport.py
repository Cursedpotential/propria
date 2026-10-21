"""Exercise the actual transport normalization with SDK content types and isolated invocation.

Inputs: pinned transport source and patch module. Outputs: regression test receipt.
Effects: in-memory AST execution only; no server, database or tool calls.
Byline: Codex, GPT-6, 2026-10-21.
"""
import ast
import asyncio
from contextlib import asynccontextmanager
import copy
from pathlib import Path
import importlib.util
import json
import logging
from types import SimpleNamespace
import sys
import __future__

from mcp import types


def normalizer(source: str, result):
    """Compile the real invocation/normalization block against an isolated fake tool invocation."""
    tree = ast.parse(source)
    original = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'call_tool')
    body = copy.deepcopy(original.body[-1:])
    assert isinstance(body[0], ast.Try)
    async def invoke_tool(**kwargs):
        return result
    @asynccontextmanager
    async def get_db():
        yield None
    async def call_tool(name, arguments):
        pass
    skeleton = ast.parse('async def call_tool(name, arguments):\n pass\n').body[0]
    skeleton.body = body
    module = ast.fix_missing_locations(ast.Module(body=[skeleton], type_ignores=[]))
    scope = dict(types=types, logger=logging.getLogger('isolated-transport-test'),
                 tool_service=SimpleNamespace(invoke_tool=invoke_tool), get_db=get_db,
                 request_headers={}, app_user_email='isolated-test', user_email=None,
                 token_teams=None, server_id=None, meta_data=None,
                 _truthy_is_error=lambda r: bool(getattr(r, 'is_error', False)))
    exec(compile(module, '<reviewed transport normalization>', 'exec',
                 flags=__future__.annotations.compiler_flag), scope)
    return asyncio.run(scope['call_tool']('isolated-test', {}))


def result(content=None, structured=None, error=False):
    """Build a tool-result shape with explicit content, structured object and error flag."""
    return SimpleNamespace(content=[] if content is None else content,
                           structured_content=structured, is_error=error)


def check(source: str) -> list[str]:
    """Verify structured lists/objects, empty responses, normal content and upstream errors."""
    tests=[]
    for payload in [{'result': []}, {}, {'result': [{'id': 'synthetic-unit-only'}]}]:
        value=normalizer(source,result(structured=payload))
        assert isinstance(value,tuple) and value == ([],payload), value
        tests.append('structured_only_'+str(payload))
    assert normalizer(source,None)==[]
    assert normalizer(source,result())==[]
    tests.append('empty_unstructured_and_none')
    content=SimpleNamespace(type='text',text='normal unstructured content',annotations=None,meta=None)
    value=normalizer(source,result(content=[content]))
    assert len(value)==1 and isinstance(value[0],types.TextContent) and value[0].text==content.text
    tests.append('normal_content')
    value=normalizer(source,result(error=True))
    assert isinstance(value,types.CallToolResult) and value.isError
    tests.append('empty_content_error_preserved')
    value=normalizer(source,result(content=[content],error=True))
    assert isinstance(value,types.CallToolResult) and value.isError and value.content[0].text==content.text
    tests.append('upstream_error_preserved')
    return tests


def main() -> None:
    """Prove the pinned baseline fails regression and the reviewed source passes all cases."""
    source=Path(sys.argv[1]).read_text()
    spec=importlib.util.spec_from_file_location('reviewed_patch',sys.argv[2])
    patch=importlib.util.module_from_spec(spec);spec.loader.exec_module(patch)
    try:
        check(source)
    except AssertionError:
        reproduced=True
    else:
        raise AssertionError('Expected structured-only regression on pinned baseline')
    tests=check(patch.patch_source(source))
    print(json.dumps({'baseline_regression_reproduced':reproduced,'passed':tests}))


if __name__=='__main__':
    main()
