# Propria — Environment & Tooling (imported from root AGENTS.md)

## Testing & Deployment Policy — LIVE ONLY

- **All testing is live testing.** Verify against the real deployed service, real data, real endpoints. A proxy signal is not verification.
- **No out-of-band testing.** No mocks, stubs, or synthetic fixtures standing in for a real dependency. A green unit test is not evidence the thing works.
- **No stubs. Write the whole function.** A stub is permitted ONLY when the real data or upstream service genuinely does not exist yet.
- **Any stub that must exist is marked LOUDLY and tracked.** Inline `# STUB:` / `// STUB:` at the site, plus an entry in `docs/URGENT-TODO.md`. A silent stub is a defect.
- **Ship and watch.** If it works, it stays up. If it breaks, fix it and put it back up. Breakage is the feedback loop, not a reason to stage.
- **On success, purge the test data.** Clear every row and artifact the live run created, then move on. Test data must never become canonical.
- **On failure, adjust in place and retry live.** Fix the real thing and run it again — never retreat to a mock, a staging copy, or a parallel instance to "prove" it.
- **No parallel stacks.** One live instance per service. No shadow deploys, no staging copies, no side-by-side `v2` beside `v1` — replace in place.
- **Fix forward.** Roll back only to restore service, never as a substitute for fixing the cause.

## VPS / Devbox

- **Run on VPS devbox, not workstation.** Edit source locally; sync/copy to VPS devbox and run there. All builds, tests, servers, processing jobs.
- **Tailnet addresses only:** `ion-control` `100.98.98.38:8000`, `ovh-app` `100.72.169.40`, `ovh-files` `100.91.190.107`, `<name>.tilapia-skilift.ts.net`. Public IPs are firewalled.
- **Long jobs** launched detached on VPS (`docker exec + nohup`, or Coolify service), never as child of agent shell.

## Environment Gotchas (Windows)

- `python3` = uv shim (`~/.local/bin/python3.exe`). Install: `uv pip install --python "C:\Users\matts\.local\bin\python3.exe" --break-system-packages <pkg>`
- No Docker CLI on desktop. Validate compose with `python3 -c "import yaml; yaml.safe_load(...)"` + live HTTP probes.
- Bash tool collapses `\\` to `\` before bash parses. Write doubled backslashes with Write/Edit tool or `chr(92)`.
- PowerShell tool refused by sandbox; run `powershell.exe -NoProfile -Command "..."` from Bash.
- `pathlib.write_text()` writes CRLF on Windows — use `write_bytes()` to keep line endings.

## Coolify

- App creation: `POST /applications/private-github-app` with `github_app_uuid`
- Env bulk: `PATCH .../envs/bulk` body `{"data":[...]}`
- Env values rendered as literals at deploy — changes need redeploy, not restart
- `coolify-proxy` owns host port 8080 on EVERY node — published ports get bumped
- Apps WITHOUT watch_paths redeploy on EVERY push to their branch

## Database / Stores

- SurrealDB: data, vectors, graph, evidence
- PostgreSQL 18: process journaling (`probata-db` on `100.91.190.107:5432`, tailnet only)
- Weaviate: retired for platform
- Neo4j: dead
- DuckDB: preferred for bulk scans
- Milvus: memsearch only (`memsearch-etcd` separate service, never `ETCD_USE_EMBED=true`)

## Model Calls

- Primary: `nvidia/nemotron-3-ultra-550b-a55b` on NVIDIA NIM via LiteLLM proxy
- LiteLLM: `http://100.72.169.40:4110/v1` (OpenAI-compatible)
- Callers name model `default` + LiteLLM virtual key
- `glm-5.1` banned by owner

## Common Errors

- SQLAlchemy 2.x: `Connection.execution_options()` mutates connection in place — scope `stream_results` to the statement
- GitHub repos with Windows-invalid filenames fail `git clone` on Windows — use ZIP or contents API
- Multi-chat shared worktree: stage only explicit paths, never `git add -A`. Read `COORDINATION.md` before editing shared files.
- Background agents killed by user cannot be resumed — relaunch fresh
- AskUserQuestion timeout may mean never seen — re-ask when owner is back
