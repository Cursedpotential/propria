"""Exercise the real checked-update helper with installed CocoIndex 1.1.

Extracting this function avoids flow_docs import-time network/config effects;
the tested app/runtime/statistics are real and use temporary local tracking.
"""
from __future__ import annotations

import ast
import os
from pathlib import Path

import cocoindex as coco
import pytest


@coco.fn
async def succeeds():
    return None


@coco.fn
async def fails():
    raise RuntimeError('Deliberate isolated component failure')


def checked_runner(app):
    flow = Path(__file__).resolve().parents[2] / 'scripts/docstore/flow_docs.py'
    tree = ast.parse(flow.read_text())
    helper = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef)
                  and node.name == '_run_checked')
    module = ast.Module(body=[helper], type_ignores=[])
    namespace = {'app': app, 'os': os}
    exec(compile(module, str(flow), 'exec'), namespace)
    return namespace['_run_checked']


@pytest.mark.asyncio
async def test_real_cocoindex_success_is_accepted_by_current_checked_runner(tmp_path):
    environment = coco.Environment(coco.Settings(db_path=tmp_path/'tracking'))
    app = coco.App(coco.AppConfig(name='CompletionProbe', environment=environment), succeeds)
    try:
        await checked_runner(app)()
    finally:
        environment.close()


@pytest.mark.asyncio
async def test_real_cocoindex_component_failure_is_not_reported_as_success(tmp_path):
    environment = coco.Environment(coco.Settings(db_path=tmp_path/'tracking'))
    app = coco.App(coco.AppConfig(name='CompletionProbe', environment=environment), fails)
    try:
        with pytest.raises(Exception):
            await checked_runner(app)()
    finally:
        environment.close()
