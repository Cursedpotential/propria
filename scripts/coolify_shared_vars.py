"""Inspect live Coolify bindings and manage the shared-variable template.

Coolify's shared-variables screen is the configuration menu; this file is its JSON form.
Non-secret variables carry name, scope, value and description. Secrets (Coolify ``is_shown_once``)
are listed by name only; their values stay in Coolify and import never writes them.

    python scripts/coolify_shared_vars.py inventory --name PLATFORM_API_URL
    python scripts/coolify_shared_vars.py plan --only project.PLATFORM_API_URL
    python scripts/coolify_shared_vars.py import --only project.PLATFORM_API_URL
    python scripts/coolify_shared_vars.py export   # Coolify -> JSON file
    python scripts/coolify_shared_vars.py import   # JSON file -> Coolify; idempotent, prints each change

Connection: COOLIFY_URL and COOLIFY_TOKEN, or else the Coolify CLI context named by COOLIFY_CONTEXT
(default ``propria``). The token is never printed. Import adds and updates; it never deletes and only
reports variables that exist in Coolify but not in the file.
Byline: Claude Code · Opus 5.5 · 2026-11-29
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "config" / "shared-variables.json"
SCOPES = ("team", "project", "environment")
REFERENCE = re.compile(r"\{\{(team|project|environment|server)\.([A-Za-z_][\w.]*)\}\}")
RESOURCE_TYPES = {
    "applications": "applications",
    "services": "services",
    "postgresqls": "databases",
    "redis": "databases",
    "mongodbs": "databases",
    "mysqls": "databases",
    "mariadbs": "databases",
    "keydbs": "databases",
    "dragonflies": "databases",
    "clickhouses": "databases",
}


def connection() -> tuple[str, str]:
    """Return (api base URL, token) from env, else from the Coolify CLI config."""
    url, token = os.environ.get("COOLIFY_URL", ""), os.environ.get("COOLIFY_TOKEN", "")
    if not (url and token):
        name = os.environ.get("COOLIFY_CONTEXT", "propria")
        path = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "coolify" / "config.json"
        context = next(i for i in json.loads(path.read_text())["instances"] if i["name"] == name)
        url, token = context["fqdn"], context["token"]
    return url.strip().rstrip("/") + "/api/v1", token.strip()


def call(method: str, path: str, body: dict | None = None):
    """Call one Coolify API path and return its decoded JSON."""
    base, token = connection()
    request = urllib.request.Request(
        base + path,
        data=None if body is None else json.dumps(body).encode(),
        method=method,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read()
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path} -> HTTP {error.code}") from None
    return json.loads(raw) if raw else None


def scope_path(scope: str, project: str, environment: str) -> str:
    """Return the shared-variable API path for one scope."""
    return {
        "team": "/team/envs",
        "project": f"/projects/{project}/envs",
        "environment": f"/projects/{project}/environments/{environment}/envs",
    }[scope]


def live(project: str, environment: str) -> dict[tuple[str, str], dict]:
    """Return live shared variables keyed by (scope, name)."""
    return {(scope, row["key"]): row for scope in SCOPES for row in call("GET", scope_path(scope, project, environment))}


def variable_binding(row: dict, available: set[tuple[str, str]]) -> dict:
    """Describe the binding without returning the resource's configured value."""
    name = row["key"]
    value = row.get("value") or ""
    references = [] if row.get("is_shown_once") else list(dict.fromkeys(REFERENCE.findall(value)))
    if row.get("is_shown_once"):
        binding = "locked"
    elif len(references) == 1 and REFERENCE.fullmatch(value):
        binding = "shared"
    elif references:
        binding = "contains-shared-reference"
    else:
        binding = "resource"
    return {
        "name": name,
        "uuid": row["uuid"],
        "preview": bool(row.get("is_preview")),
        "runtime": bool(row.get("is_runtime")),
        "buildtime": bool(row.get("is_buildtime")),
        "binding": binding,
        "references": [
            {"scope": scope, "name": key, "defined": (scope, key) in available}
            for scope, key in references
        ],
        "same_name_shared": sorted(scope for scope, key in available if key == name),
    }


def inventory(name: str | None) -> int:
    """List live shared keys and resource bindings from the template's project environment."""
    current = json.loads(FILE.read_text(encoding="utf-8"))
    project, environment = current["project"], current["environment"]
    context = call("GET", f"/projects/{project}/{environment}")
    shared = live(project, environment)
    template = {(e["scope"], e["name"]) for e in current["variables"] + current.get("secrets", [])}
    servers = {}
    resources = []
    for collection, endpoint in RESOURCE_TYPES.items():
        for resource in context.get(collection, []):
            uuid = resource["uuid"]
            server = resource.get("server") or (resource.get("destination") or {}).get("server") or {}
            server_uuid = server.get("uuid")
            if server_uuid and server_uuid not in servers:
                rows = call("GET", f"/servers/{server_uuid}/envs")
                servers[server_uuid] = {("server", row["key"]): row for row in rows}
            available = set(shared) | set(servers.get(server_uuid, {}))
            bindings = [variable_binding(row, available) for row in call("GET", f"/{endpoint}/{uuid}/envs")]
            if name:
                bindings = [
                    binding for binding in bindings
                    if binding["name"] == name or any(ref["name"] == name for ref in binding["references"])
                ]
            if bindings or not name:
                resources.append({
                    "name": resource["name"],
                    "type": endpoint,
                    "uuid": uuid,
                    "server_uuid": server_uuid,
                    "variables": sorted(bindings, key=lambda row: (row["name"], row["preview"])),
                })
    shared_keys = [
        {"scope": scope, "name": key, "locked": bool(row.get("is_shown_once")), "in_template": (scope, key) in template}
        for (scope, key), row in sorted(shared.items()) if not name or name == key
    ]
    server_keys = [
        {"scope": scope, "name": key, "locked": bool(row.get("is_shown_once")), "server_uuid": uuid}
        for uuid, rows in sorted(servers.items())
        for (scope, key), row in sorted(rows.items()) if not name or name == key
    ]
    print(json.dumps({
        "project": project,
        "environment": environment,
        "shared": shared_keys + server_keys,
        "template_only": [
            {"scope": scope, "name": key}
            for scope, key in sorted(template - set(shared)) if not name or name == key
        ],
        "resources": sorted(resources, key=lambda resource: (resource["name"], resource["uuid"])),
    }, indent=2))
    return 0


def export() -> int:
    """Write the live Coolify shared variables to the JSON file."""
    current = json.loads(FILE.read_text()) if FILE.exists() else {}
    project, environment = current["project"], current["environment"]
    variables, secrets = [], []
    for (scope, name), row in sorted(live(project, environment).items(), key=lambda item: (SCOPES.index(item[0][0]), item[0][1])):
        entry = {"name": name, "scope": scope}
        if row.get("is_shown_once"):
            secrets.append({**entry, "description": row.get("comment") or ""})
        else:
            variables.append({**entry, "value": row.get("value"), "description": row.get("comment") or ""})
    current.update(variables=variables, secrets=secrets)
    FILE.write_bytes((json.dumps(current, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    print(f"exported {len(variables)} variables and {len(secrets)} secret names to {FILE}")
    return 0


def import_(only: str | None = None, plan: bool = False) -> int:
    """Create or update Coolify shared variables from the JSON file; print what changed."""
    wanted = json.loads(FILE.read_text(encoding="utf-8"))
    project, environment = wanted["project"], wanted["environment"]
    entries = wanted["variables"]
    if only:
        entries = [e for e in entries if f"{e['scope']}.{e['name']}" == only]
        if len(entries) != 1:
            raise SystemExit(f"Select one non-secret variable from the template: {only!r}")
    rows = live(project, environment)
    changes = 0
    for entry in entries:
        key, path = (entry["scope"], entry["name"]), scope_path(entry["scope"], project, environment)
        body = {"value": entry["value"], "comment": entry.get("description") or None}
        row = rows.get(key)
        if row is None:
            if not plan:
                call("POST", path, {"key": entry["name"], **body})
            print(f"{'would create' if plan else 'created'} {entry['scope']}.{entry['name']}")
            changes += 1
        elif row.get("is_shown_once"):
            print(f"skipped {entry['scope']}.{entry['name']}: it is a secret in Coolify")
        elif row.get("value") != body["value"] or (row.get("comment") or None) != body["comment"]:
            if not plan:
                call("PATCH", f"{path}/{row['id']}", body)
            print(f"{'would update' if plan else 'updated'} {entry['scope']}.{entry['name']}")
            changes += 1
    if only:
        print(f"{changes} {'planned ' if plan else ''}change(s)")
        return 0
    for entry in wanted.get("secrets", []):
        if (entry["scope"], entry["name"]) not in rows:
            print(f"missing secret {entry['scope']}.{entry['name']}: set its value in Coolify")
    listed = {(e["scope"], e["name"]) for e in wanted["variables"] + wanted.get("secrets", [])}
    for scope, name in sorted(set(rows) - listed):
        print(f"not in file: {scope}.{name} (run export to record it)")
    print(f"{changes} {'planned ' if plan else ''}change(s)")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("inventory", help="show live variable names and bindings without values").add_argument("--name")
    commands.add_parser("export", help="write the shared-variable template")
    for command, help_text in (("plan", "preview a shared-variable import"), ("import", "apply the shared-variable template")):
        commands.add_parser(command, help=help_text).add_argument("--only", metavar="SCOPE.NAME")
    args = parser.parse_args()
    if args.mode == "inventory":
        sys.exit(inventory(args.name))
    if args.mode == "export":
        sys.exit(export())
    sys.exit(import_(args.only, plan=args.mode == "plan"))
