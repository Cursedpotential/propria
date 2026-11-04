"""Apply the approved ContextForge catalog cleanup (plan "Serve ContextForge MCP servers directly", step 2).

Byline: Claude Code · Fable 5.1 · 2026-11-04. Owner-approved; the auto-mode safety check refused to run it from
the agent session ("Modify Shared Resources"), so the owner runs it. Idempotent; dry run without `--apply`.

Inputs: the live catalog (GET /servers, /tools, /gateways) and CF_MCP_CLIENT_TOKEN from ~/.secrets/contextforge.env
(regex-parsed, never printed). Outputs: one line per change. Side effects (with --apply): updates five surviving
virtual servers, creates three single-gateway servers, deletes the dead agno-docs gateway, deletes the duplicate
servers propria-docstore, admin, storage and platform, then deletes `propria` last. Snapshots and a full /export
were saved to docs/receipts/contextforge/ beforehand.
"""

from __future__ import annotations

import collections
import json
import re
import sys
import urllib.error
import urllib.request

BASE = "https://mcp.mitechconsult.com"


def token() -> str:
    """Read CF_MCP_CLIENT_TOKEN from the secrets file without sourcing it."""
    for line in open(r"C:/Users/matts/.secrets/contextforge.env", encoding="utf-8"):
        m = re.match(r"^\s*CF_MCP_CLIENT_TOKEN\s*=\s*(.+?)\s*$", line)
        if m:
            return m.group(1).strip("\"'")
    raise SystemExit("CF_MCP_CLIENT_TOKEN not found")


HEADERS = {"Authorization": "Bearer " + token(), "Accept": "application/json", "Content-Type": "application/json"}


def call(method: str, path: str, body=None):
    """One admin API call; returns (status, parsed JSON or error text)."""
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            t = r.read().decode()
            return r.status, (json.loads(t) if t.strip() else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400]


def main() -> None:
    """Compute the target tool sets and apply them."""
    apply = "--apply" in sys.argv
    servers = call("GET", "/servers?include_inactive=true&limit=0")[1]
    tools = call("GET", "/tools?include_inactive=true&limit=0")[1]
    gateways = call("GET", "/gateways?include_inactive=true&limit=0")[1]
    S = {s["name"]: s for s in servers}
    by_gw = collections.defaultdict(list)
    for t in tools:
        by_gw[t["gatewaySlug"] or ""].append(t)
    name2id = {t["name"]: t["id"] for t in tools}

    def ids(names):
        return [name2id[n] for n in names]

    def gw_ids(slug):
        return [t["id"] for t in by_gw[slug]]

    def put_server(name, tool_ids, description):
        server = S[name]
        cur = set(server["associatedToolIds"] or [])
        print(f"PUT server {name}: {len(cur)} -> {len(set(tool_ids))} tools")
        if apply:
            code, r = call("PUT", f"/servers/{server['id']}", {"associatedTools": sorted(set(tool_ids)), "description": description})
            print("   ", code, "ok" if code < 300 else r)

    put_server("surrealdb", gw_ids("docs") + gw_ids("mem"),
               "SurrealDB's own MCP tools for the Propria instances, read and write: docs-* = surreal-docs (ns probata, db docs); "
               "mem-* = surreal-case (ns probata_memory db memory by default; ns fct db case via an inline USE). "
               "Rules and access notes: the surrealdb plugin's surrealdb-deployments skill.")
    put_server("advocatio", gw_ids("advocatio"),
               "Advocatio legal workdesk: case claims, legal responses and follow-up plans, plus file tools "
               "(metadata read and scrub, OCR, Office to PDF, image ordering).")
    llm = [t["id"] for t in by_gw[""] if t["name"].startswith("llm-probes-")]
    put_server("coolify-write", gw_ids("coolify-write") + llm,
               "Coolify operations (read, create, envs, deploy and lifecycle for applications, databases and services, "
               "plus the raw API passthrough), hosted as coolify-mcp on ovh-app; plus the personal LLM Probes read tools.")
    superindex = [t["id"] for t in by_gw[""] if t["name"].startswith("superindex-")]
    put_server("search", gw_ids("memsearch") + ids(["docstore-search", "docstore-get"]) + superindex,
               "Federated search and recall: memsearch shared agent memory (search, expand, recall, status), "
               "Docstore documentation search and get, and Superindex chunk, filesystem and image search.")
    put_server("dev-docs", gw_ids("context7") + gw_ids("n8n-docs") + gw_ids("cloudflare-docs") + gw_ids("glide-docs"),
               "Developer documentation MCP: context7 (any library), n8n docs, Cloudflare docs, Glide Data Grid docs.")

    new = {
        "hugging-face": ("Hugging Face Hub: repo search and details, hf filesystem, whoami.", gw_ids("hugging-face")),
        "context-awesome": ("Context Awesome: find sections and items across curated awesome lists.", gw_ids("context-awesome")),
        "remote-mcp": ("Remote MCP: list and search trusted remote MCP servers.", gw_ids("remote-mcp")),
    }
    for name, (desc, tool_ids) in new.items():
        if name in S:
            print(f"server {name} exists: {S[name]['id']}")
            continue
        print(f"POST server {name}: {len(tool_ids)} tools")
        if apply:
            code, r = call("POST", "/servers", {"server": {"name": name, "description": desc, "associated_tools": tool_ids,
                                                           "visibility": "public", "tags": ["propria"]}})
            print("   ", code, r.get("id") if isinstance(r, dict) else r)

    agno = next((g for g in gateways if g["slug"] == "agno-docs"), None)
    if agno:
        print(f"DELETE gateway agno-docs {agno['id'][:8]} (enabled={agno['enabled']})")
        if apply:
            print("   ", call("DELETE", f"/gateways/{agno['id']}")[0])

    for name in ["propria-docstore", "admin", "storage", "platform", "propria"]:
        if name in S:
            print(f"DELETE server {name} {S[name]['id'][:8]} ({len(S[name]['associatedToolIds'] or [])} tools)")
            if apply:
                print("   ", call("DELETE", f"/servers/{S[name]['id']}")[0])
        else:
            print(f"server {name}: already gone")
    print("DONE", "(applied)" if apply else "(dry run; pass --apply)")


if __name__ == "__main__":
    main()
