"""Verify retired multipart and retry handlers fail before source I/O or dispatch."""

import ast
import asyncio
from pathlib import Path
from typing import Any

import pytest
from fastapi import File, Form, HTTPException, Request, UploadFile


def legacy_handler(name):
    """Compile the real nested route handler without importing unrelated runtime services.

    Input: handler name. Output: original function. Effects: source read/compile only;
    choose for fail-before-I/O legacy-route tests without external databases or models.
    """
    source = Path(__file__).resolve().parents[4] / "server/api/run_routes.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    node = next(item for item in ast.walk(tree) if isinstance(item, ast.AsyncFunctionDef) and item.name == name)
    node.decorator_list = []
    namespace = {"Any": Any, "HTTPException": HTTPException, "UploadFile": UploadFile, "File": File, "Form": Form, "Request": Request}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), str(source), "exec"), namespace)
    return namespace[name]


def test_multipart_route_rejects_before_reading_or_retaining_original():
    class Unreadable:
        """Make any accidental byte read fail this test immediately."""
        async def read(self):
            raise AssertionError("Retired route read source bytes")

    with pytest.raises(HTTPException) as error:
        asyncio.run(legacy_handler("start_run")(file=Unreadable()))
    assert error.value.status_code == 409
    assert error.value.detail["code"] == "placement_required"
    assert error.value.detail["sources_url"] == "/sources"


def test_retry_route_rejects_before_request_read_or_dispatch():
    with pytest.raises(HTTPException) as error:
        asyncio.run(legacy_handler("retry_run")("historical-run", None))
    assert error.value.status_code == 409
    assert error.value.detail["code"] == "placement_required"
    assert error.value.detail["run_id"] == "historical-run"
