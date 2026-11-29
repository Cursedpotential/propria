"""Current search keeps working docs visible and historical docs explicitly retrievable."""
import importlib.util
import sys
from pathlib import Path

import httpx
import pytest
from fastmcp import Client, FastMCP

MODULE = Path(__file__).resolve().parents[4]
CONTROL = MODULE / "plugins" / "docstore" / "control"
DOCSTORE = MODULE / "scripts" / "docstore"
for directory in (CONTROL, DOCSTORE):
    sys.path.insert(0, str(directory))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


api = load("docstore_current_search_api", DOCSTORE / "api.py")
control = load("docstore_current_search_control", CONTROL / "server.py")
recall = api.recall_mod
STATUSES = ("active", "unverified", "proposed", "superseded", "retracted")


class RetainedRows:
    """Return stale candidates deliberately; the document check must still protect results."""

    def __init__(self):
        self.calls = []
        self.closed = False

    async def query(self, statement, params):
        self.calls.append((statement, params))
        if statement.startswith("SELECT id, source_path"):
            return [{"id": f"document:{status}", "source_path": f"docs/{status}.md",
                     "title": status, "doc_type": "doc", "status": status}
                    for status in STATUSES]
        return [{"id": f"chunk:{status}", "doc": f"document:{status}",
                 "text": f"Retained {status} documentation.", "score": 10 - index,
                 "dist": index / 10}
                for index, status in enumerate(STATUSES)]

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
@pytest.mark.parametrize("contextual", ["0", "1"])
@pytest.mark.parametrize("status,expected", [
    (None, {"active", "unverified", "proposed"}),
    ("current", {"active", "unverified", "proposed"}),
    ("active", {"active"}),
    ("unverified", {"unverified"}),
    ("proposed", {"proposed"}),
    ("superseded", {"superseded"}),
    ("retracted", {"retracted"}),
    ("all", set(STATUSES)),
])
async def test_lifecycle_scope_on_both_legs_and_stale_document_candidates(monkeypatch, contextual, status, expected):
    db = RetainedRows()

    async def connect(*_args):
        return db

    monkeypatch.setattr(recall.sq, "connect", connect)
    monkeypatch.setattr(recall, "embed", lambda _query: [0.0])
    monkeypatch.setenv("DOCSTORE_CONTEXT_KEYWORDS", contextual)
    arguments = {} if status is None else {"status": status}
    results, _stats = await recall.recall("lifecycle", k=10, use_rerank=False, **arguments)
    assert {row["status"] for row in results} == expected
    assert db.closed

    queries = [(sql, params) for sql, params in db.calls if "FROM chunk" in sql]
    assert len(queries) == (3 if contextual == "1" else 2)
    assert any("embedding <|80,200|>" in sql for sql, _ in queries)
    for sql, params in queries:
        if status in {None, "current"}:
            assert "status INSIDE $current_statuses" in sql
            assert params["current_statuses"] == ["active", "unverified", "proposed"]
        elif status == "all":
            assert "status INSIDE" not in sql and "status = $st" not in sql
        else:
            assert "status = $st" in sql
            assert params["st"] == status


@pytest.mark.asyncio
async def test_unknown_scope_rejected_before_database_or_embedding(monkeypatch):
    async def unexpected(*_args):
        raise AssertionError("invalid scope must not read the store")

    monkeypatch.setattr(recall.sq, "connect", unexpected)
    with pytest.raises(ValueError, match="status must"):
        await recall.recall("lifecycle", status="approved")


@pytest.fixture
def api_harness(tmp_path, monkeypatch):
    calls = []

    async def respond(query, kind, status, k, domain, use_rerank):
        calls.append(status)
        return [], {"requested_status": status}

    monkeypatch.setattr(api, "TOKEN", "synthetic-token")
    monkeypatch.setattr(api.recall_mod, "recall", respond)
    source = tmp_path / "sources"
    source.mkdir()
    config = control.Config("https://docstore.invalid", source, tmp_path / "state",
                            "docstore-current-test", "synthetic-token")
    backend = control.build_server(config, httpx.ASGITransport(app=api.app))
    return config, backend, calls


@pytest.mark.asyncio
async def test_http_default_exact_and_historical_scopes_and_schema(api_harness):
    _config, _backend, calls = api_harness
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api.app),
                                base_url="https://docstore.invalid",
                                headers={"Authorization": "Bearer synthetic-token"}) as client:
        for scope in (None, "current", "active", "all"):
            params = {"q": "lifecycle"}
            if scope is not None:
                params["status"] = scope
            response = await client.get("/recall", params=params)
            assert response.status_code == 200
        invalid = await client.get("/recall", params={"q": "lifecycle", "status": "approved"})
        assert invalid.status_code == 422
        schema = (await client.get("/openapi.json")).json()
    assert calls == ["current", "current", "active", "all"]
    parameter = next(item for item in schema["paths"]["/recall"]["get"]["parameters"]
                     if item["name"] == "status")
    assert parameter["schema"]["default"] == "current"
    assert set(parameter["schema"]["enum"]) == {"current", "all", *STATUSES}


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["coco_docstore_search", "docstore_search"])
async def test_public_mcp_schema_and_dispatcher_forward_current_by_default(api_harness, operation):
    from public_surface import build_public_server

    _config, backend, calls = api_harness
    public = await build_public_server(backend)
    async with Client(public) as client:
        capability = (await client.call_tool("docstore_capabilities", {"operation": operation})).data
        status_schema = capability["input_schema"]["properties"]["status"]
        assert status_schema["default"] == "current"
        assert set(status_schema["enum"]) == {"current", "all", *STATUSES}
        for scope in (None, "current", "active", "all"):
            arguments = {"query": "lifecycle", "domain": "docs"}
            if operation == "coco_docstore_search":
                arguments["presentation"] = "full"
            if scope is not None:
                arguments["status"] = scope
            if operation == "coco_docstore_search":
                await client.call_tool(operation, arguments)
            else:
                await client.call_tool("docstore_query", {"operation": operation, "arguments": arguments})
        bad_arguments = {"query": "lifecycle", "domain": "docs", "status": "approved"}
        result = await client.call_tool("docstore_query",
                                       {"operation": operation, "arguments": bad_arguments},
                                       raise_on_error=False)
        assert result.is_error
    assert calls == ["current", "current", "active", "all"]


@pytest.mark.asyncio
async def test_categorized_search_defaults_to_current(api_harness):
    from surface import register

    config, _backend, _calls = api_harness
    seen = []

    async def get(path, params=None):
        seen.append((path, params))
        return {"results": []}

    server = FastMCP("docstore-categorized-search-test")
    register(server, config, {"get": get})
    async with Client(server) as client:
        await client.call_tool("read_search", {"query": "lifecycle"})
        await client.call_tool("read_search", {"query": "lifecycle", "status": "all"})
    assert [params["status"] for path, params in seen] == ["current", "all"]


def test_control_cli_uses_current_and_keeps_exact_historical_choices(monkeypatch):
    import cli

    seen = []

    async def run(args, _config):
        seen.append(args.status)
        return {"results": []}

    monkeypatch.setattr(cli, "environment", lambda: {})
    monkeypatch.setattr(cli, "configuration", lambda: None)
    monkeypatch.setattr(cli, "run", run)
    for command in ("search", "semantic-search"):
        for status in (None, "active", "all"):
            argv = ["docstore", command, "lifecycle", "--domain", "docs"]
            if status is not None:
                argv.extend(["--status", status])
            monkeypatch.setattr(sys, "argv", argv)
            assert cli.main() == 0
    assert seen == ["current", "active", "all", "current", "active", "all"]

