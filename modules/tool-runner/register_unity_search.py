"""Register the platform's one search module (Platform API /v1/search) as MCP tools in ContextForge's Search server.

Matt, 2026-11-16 09:25: the search module on the Unity index is platform-wide, "Everybody can call it". The Search
virtual server's lanes still point at the dead Superindex (:8765, stopped 2026-11-16 09:19; see
register_superindex_search.py). This script registers the replacement lanes on the same server, the same way.

Inputs: the propria-toolbox catalog helper (ContextForge URL and token, never printed) and the live Platform API
OpenAPI document. Outputs: a plan (default) or, with --apply, three REST tool registrations
(unity-search, unity-search-copies, unity-search-status) added to the Search server's membership, verified by one
MCP call each through the Search server's ``read`` dispatcher, the ``domain_registry.json`` ``native_count`` updated,
and a receipt file. With --retire-superindex (needs --apply) the three superindex-* tools are taken
out of the Search server's membership; they are not deleted. Effects in plan mode: reads only.
Byline: Claude Code · Opus 5.5 · 2026-11-16 (modelled on register_superindex_search.py)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = "http://100.72.169.40:8000"  # Platform API, tailnet port; /v1 has no identity check (owner 2026-10-31)
ROUTES = {"unity-search": "/v1/search", "unity-search-copies": "/v1/search/copies",
          "unity-search-status": "/v1/search/status"}
RETIRE = ("superindex-chunks-search", "superindex-filesystem-search", "superindex-images-search")
PROBES = {"unity-search": {"q": "sms-20250218025955.xml", "kind": "names", "limit": 1},
          "unity-search-copies": {"sha1": "9dd8024e70e0411a5dd4bda0f2f90a0616f8d268", "limit": 1},
          "unity-search-status": {}}


def request(method, url, body=None, token=None):
    """Call a fixed known API; never prints credentials or raw failure bodies."""
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, method=method, headers=headers, data=data)
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            raw = response.read(4_000_001)
            if len(raw) > 4_000_000:
                raise RuntimeError("API response exceeded bound")
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"API rejected {method} with HTTP {exc.code}") from None


def input_schema(operation):
    """Build a tool input schema from an OpenAPI GET operation's query parameters (no remote $ref fetches)."""
    properties, required = {}, []
    for parameter in operation.get("parameters", []):
        if parameter.get("in") != "query":
            continue
        schema = dict(parameter.get("schema") or {})
        if parameter.get("description"):
            schema["description"] = parameter["description"]
        properties[parameter["name"]] = schema
        if parameter.get("required"):
            required.append(parameter["name"])
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


def main():
    """Plan first; with --apply register idempotently, verify through the real Search MCP path, and roll back on failure."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--retire-superindex", action="store_true")
    parser.add_argument("--catalog-helper",
                        default=r"E:\AI_Workspace\plugins\plugins\propria-toolbox\scripts\generate_catalog.py")
    args = parser.parse_args()
    if args.retire_superindex and not args.apply:
        raise SystemExit("--retire-superindex needs --apply")
    spec = importlib.util.spec_from_file_location("existing_catalog", args.catalog_helper)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    token = helper.cf_token()
    base = helper.CF_URL

    def call(method, path, body=None):
        return request(method, base + path, body, token)

    data = call("GET", "/servers?include_inactive=true")
    servers = data if isinstance(data, list) else data["servers"]
    selected = [s for s in servers if s["name"] == "search"]
    if len(selected) != 1:
        raise RuntimeError("Expected one existing Search server")
    server = selected[0]
    if not server.get("enabled") or not server.get("oauthEnabled"):
        raise RuntimeError("Search authorization is not ready")
    data = call("GET", "/tools?include_inactive=true&limit=0")
    tools = data if isinstance(data, list) else data["tools"]
    baseline = next(t for t in tools if t["name"] == "memsearch-search")
    existing = {t["name"]: t for t in tools}
    api = request("GET", SOURCE + "/openapi.json")
    proposals = []
    for name, path in ROUTES.items():
        operation = api["paths"][path]["get"]
        description = (operation.get("description") or operation.get("summary") or name).strip()
        definition = {
            "name": name, "title": operation.get("summary") or name, "description": description,
            "url": SOURCE + path, "integration_type": "REST", "request_type": "GET",
            "inputSchema": input_schema(operation),
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True,
                            "openWorldHint": True},
            "headers": {"Accept": "application/json"}, "timeout_ms": 120000, "expose_passthrough": False,
            "tags": ["propria", "search", "unity"], "visibility": "team" if baseline.get("teamId") else "private",
        }
        if baseline.get("teamId"):
            definition["team_id"] = baseline["teamId"]
        if baseline.get("ownerEmail"):
            definition["owner_email"] = baseline["ownerEmail"]
        old = existing.get(name)
        if old and old.get("url") != definition["url"]:
            raise RuntimeError(f"Existing tool {name} targets a different source; no changes")
        proposals.append(definition)
    retire_ids = [existing[n]["id"] for n in RETIRE if n in existing]
    print(json.dumps({"mode": "apply" if args.apply else "plan", "server": server["name"],
                      "add": [{"name": p["name"], "url": p["url"], "inputs": list(p["inputSchema"]["properties"])}
                              for p in proposals],
                      "superindex_tools_in_catalog": [n for n in RETIRE if n in existing],
                      "retire_from_membership": bool(args.retire_superindex)}), flush=True)
    if not args.apply:
        return
    before = list(server.get("associatedToolIds", []))
    backup = Path.home() / ".secrets" / ("unity-search-membership-" + time.strftime("%Y%m%d-%H%M%S") + ".json")
    backup.write_text(json.dumps({"server_id": server["id"], "associatedTools": before}, indent=2), encoding="utf-8")
    created, incoming = [], []
    try:
        for definition in proposals:
            found = existing.get(definition["name"])
            if found is None:
                found = call("POST", "/tools", {"tool": definition, "team_id": baseline.get("teamId")})
                if isinstance(found, dict) and "tool" in found:
                    found = found["tool"]
                if not isinstance(found, dict) or not found.get("id"):
                    data = call("GET", "/tools?include_inactive=true&limit=0")
                    all_tools = data if isinstance(data, list) else data["tools"]
                    found = next(t for t in all_tools if t["name"] == definition["name"])
                created.append(found["id"])
            incoming.append(found["id"])
        keep = [i for i in before if not (args.retire_superindex and i in retire_ids)]
        union = list(dict.fromkeys(keep + incoming))
        if union != before:
            call("PUT", "/servers/" + server["id"], {"associatedTools": union})
        check = call("GET", "/servers/" + server["id"])
        if set(check.get("associatedToolIds", [])) != set(union) or not check.get("oauthEnabled"):
            raise RuntimeError("Search membership verification failed")
    except Exception:
        call("PUT", "/servers/" + server["id"], {"associatedTools": before})
        for identifier in created:
            call("DELETE", "/tools/" + identifier)
        raise
    receipt = {"registered": True, "created": len(created), "retired_from_membership": len(before) - len(keep),
               "members": len(union), "calls": []}
    for definition in proposals:  # same path as register_superindex_search.py: the Search server's `read` dispatcher
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": "read", "arguments": {"name": definition["name"],
                                                            "arguments": PROBES[definition["name"]]}}}
        try:
            result = request("POST", "https://mcp.mitechconsult.com/search/mcp", message, token)["result"]
            payload = result.get("structuredContent", {})
            receipt["calls"].append({"tool": definition["name"], "is_error": result.get("isError", False),
                                     "fields": list(payload) if isinstance(payload, dict) else None})
        except Exception as exc:  # the receipt records the failure; registration stays (verify by hand)
            receipt["calls"].append({"tool": definition["name"], "verified": False, "error": str(exc)[:120]})
    registry_path = ROOT / "domain_registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    if registry["domains"]["search"]["server_id"] != server["id"]:
        raise RuntimeError("Local domain identity differs; refused registry edit")
    registry["domains"]["search"]["native_count"] = len(union)
    registry_path.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    receipt["verified_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (ROOT / "unity-search-registration-receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
