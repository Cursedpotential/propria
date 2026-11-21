"""Read-only check of the deployed Platform API: status code per route and the chatgpt run's P1 state; no record text.

Inputs: the agent Keycloak client in ~/.secrets/keycloak-agents.env (KEYCLOAK_TOKEN_URL, KEYCLOAK_AGENT_CLIENT_ID,
KEYCLOAK_AGENT_CLIENT_SECRET), parsed with a regex, never printed. Output: one line per route ("<path> <status>") and
the run's stage/pause. Effects: GET requests only; it starts nothing and writes nothing. Pick it after a deploy of
propria-platform-api to confirm the routes answer; it is not a test of any workflow.

Byline: Claude Code · Opus 5.5 · 2026-11-20 (kept in the repo after the session scratchpad was deleted).
"""
import json
import pathlib
import re
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://workbench.tilapia-skilift.ts.net"
WF = "package-process-2137f48560d364450e16f532916eebb00259420b4727d42265a5c93102402421"
PKG = "pkg_b0acbecdf0d6dcf6ec5f3edd"
ROUTES = [
    "/health",
    "/api/review/pending",
    "/api/studio/api/containers",
    "/v1/search/status",
    "/api/studio/api/sms/sets/jobs/container-studio-sms-propose-route-check",
    "/api/studio/api/candidates/rescan/container-studio-candidates-rescan-route-check",
]


def token() -> str:
    """Return an agent access token from the Keycloak client-credentials grant."""
    env = {}
    for line in pathlib.Path.home().joinpath(".secrets/keycloak-agents.env").read_text().splitlines():
        m = re.match(r"^\s*([A-Z_]+)\s*=\s*(.+?)\s*$", line)
        if m:
            env[m.group(1)] = m.group(2).strip('"').strip("'")
    body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": env["KEYCLOAK_AGENT_CLIENT_ID"],
                                   "client_secret": env["KEYCLOAK_AGENT_CLIENT_SECRET"]}).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(env["KEYCLOAK_TOKEN_URL"], data=body)))["access_token"]


def get(path: str, tok: str):
    """GET one path; return (status, parsed JSON or None)."""
    req = urllib.request.Request(BASE + path, headers={"Authorization": "Bearer " + tok})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        return r.status, (json.load(r) if "json" in r.headers.get("content-type", "") else None)
    except urllib.error.HTTPError as e:
        return e.code, None


def main() -> None:
    """Print each route's status and the chatgpt run's stage and pause."""
    tok = token()
    for p in ROUTES:
        print(p, get(p, tok)[0])
    status, prog = get(f"/api/intake/packages/{PKG}/process/{WF}", tok)
    found = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("file_key") and "stage" in o:
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    walk(prog)
    print("chatgpt run", status, [{k: f.get(k) for k in ("stage", "pause", "output_state")} for f in found[:1]])


if __name__ == "__main__":
    main()
