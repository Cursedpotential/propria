"""Export or import Coolify shared variables to and from config/shared-variables.json.

Coolify's shared-variables screen is the configuration menu; this file is its JSON form.
Non-secret variables carry name, scope, value and description. Secrets (Coolify ``is_shown_once``)
are listed by name only; their values stay in Coolify and import never writes them.

    python scripts/coolify_shared_vars.py export   # Coolify -> JSON file
    python scripts/coolify_shared_vars.py import   # JSON file -> Coolify; idempotent, prints each change

Connection: COOLIFY_URL and COOLIFY_TOKEN, or else the Coolify CLI context named by COOLIFY_CONTEXT
(default ``propria``). The token is never printed. Import adds and updates; it never deletes and only
reports variables that exist in Coolify but not in the file.
Byline: Claude Code · Opus 5.5 · 2026-11-29
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "config" / "shared-variables.json"
SCOPES = ("team", "project", "environment")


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
        raise SystemExit(f"{method} {path} -> {error.code}: {error.read()[:300]!r}") from None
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


def import_() -> int:
    """Create or update Coolify shared variables from the JSON file; print what changed."""
    wanted = json.loads(FILE.read_text())
    project, environment = wanted["project"], wanted["environment"]
    rows = live(project, environment)
    changes = 0
    for entry in wanted["variables"]:
        key, path = (entry["scope"], entry["name"]), scope_path(entry["scope"], project, environment)
        body = {"value": entry["value"], "comment": entry.get("description") or None}
        row = rows.get(key)
        if row is None:
            call("POST", path, {"key": entry["name"], **body})
            print(f"created {entry['scope']}.{entry['name']}")
            changes += 1
        elif row.get("is_shown_once"):
            print(f"skipped {entry['scope']}.{entry['name']}: it is a secret in Coolify")
        elif row.get("value") != body["value"] or (row.get("comment") or None) != body["comment"]:
            call("PATCH", f"{path}/{row['id']}", body)
            print(f"updated {entry['scope']}.{entry['name']}")
            changes += 1
    for entry in wanted.get("secrets", []):
        if (entry["scope"], entry["name"]) not in rows:
            print(f"missing secret {entry['scope']}.{entry['name']}: set its value in Coolify")
    listed = {(e["scope"], e["name"]) for e in wanted["variables"] + wanted.get("secrets", [])}
    for scope, name in sorted(set(rows) - listed):
        print(f"not in file: {scope}.{name} (run export to record it)")
    print(f"{changes} change(s)")
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("export", "import"):
        raise SystemExit(__doc__)
    sys.exit(export() if mode == "export" else import_())
