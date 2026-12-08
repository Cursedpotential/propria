# ContextForge image

> _Byline: Claude Code · Opus 5.5 · 2026-11-01_

`deploy/contextforge.yaml` builds this overlay on upstream v1.1.2 (upgraded from v1.1.0 on 2026-12-02, TASK-300), pinned by digest. The Coolify application `exec-contextforge` owns deployment and persistence. No credentials belong in this folder.

## Two screens, both tailnet only

- **Admin UI** (built into the gateway): https://contextforge.int.mitechconsult.com/admin
- **Web UI** (IBM's separate `web_ui` app, with its own `web_ui_redis` session store, in the same compose file):
  https://contextforge-ui.int.mitechconsult.com. It talks to the gateway at `http://contextforge:4444` and is set by the
  `WEB_UI_*` variables. Traefik routes the name in the file provider (`propria-public-portal.yaml`, `tailnet-only@file`).
  The DNS record for this name does not exist yet (2026-12-02), so the name does not resolve. Until it does, the
  Web UI answers only when the name is pointed at 100.72.169.40 by hand.

## Upgrade note: v1.1.0 to v1.1.2 (2026-12-02)

v1.1.2 serves a server's OAuth settings only after an administrator approves them (`POST /servers/{id}/oauth/approve`).
After the upgrade, every Logto-protected virtual server answered 503 until its existing settings were approved.
The 13 servers were approved with their unchanged settings (issuer `https://login.mitechconsult.com/oidc`).

## Catalog

The catalog shows IBM's own list (135 servers in v1.1.2) plus ours from `mcp-catalog.yml` (16).
`merge_catalog.py` joins them while the image builds. When one of ours has the same id or name as one of IBM's,
both stay and ours gets `-propria` added to its id and ` (Propria)` added to its name (owner, 2026-12-02).
Today that applies to `cloudflare-docs`, `hugging-face`, `context-awesome` and `remote-mcp`. Keep only our own entries in `mcp-catalog.yml`.

## OAuth resource identity

The proxy publishes clean aliases and rewrites them to `/servers/<id>/mcp`.
`patch_resource_header.py` patches both the protected-resource metadata body and
the `WWW-Authenticate` metadata URL; patching only the body leaves native clients
following a challenge to an unrelated canonical path and rejecting OAuth before login.

`propria_resource_aliases.json` mirrors the explicit `X-MCP-Resource` declarations
and corresponding server IDs in `deploy/contextforge.yaml` and
`deploy/devbox/remote-worker/gateway/propria-agent-workers.yaml`. The regression suite
requires exact equality. Update both whenever a route is added or renamed. The
helper accepts only an allowlisted alias for the same server and public HTTPS
origin, with no credentials, query, fragment, control characters, or traversal.
Unrecognized headers retain canonical behavior. No token issuer, audience, PKCE,
account mapping, or private entity access check is changed.

The publicly routed `agent-workers`, `storage-read` and `storage-write` TEAM servers have explicit
metadata-only opt-ins in `TEAM_METADATA_DISCOVERY_IDS`. Their minimal resource/issuer/scopes/bearer-method
documents must be discoverable before login; this does not expose names, tools, members,
nor research or storage data. It does not change TEAM visibility, membership, RBAC, or entity checks.
The owner-private Think endpoint has one explicit discovery opt-in keyed to its existing
virtual server ID. Its OAuth metadata supports sign-in while its server and tools remain
owner-private. Other PRIVATE servers, disabled or nonexistent servers, and unlisted TEAM
servers retain metadata 404 responses.

Run `python3 -m unittest -v test_resource_identity.py` in the VPS devbox after
copying this directory and the canonical compose file with their relative paths.
Before release, run the real HTTP challenge-follow/client-SDK matrix for every
declared alias and direct canonical URL, including interleaved clients and forged
headers. A 401 or a separately working metadata URL alone is not sufficient.

`metadata_http_fixture.py` runs real patched ContextForge handlers in a network-disabled
container with only a disposable SQLite metadata fixture. Its probe follows the actual
advertised challenge URL; it translates network destinations/declared ingress rewrites,
not response identities. `validate_captured_discovery.mjs` validates those untouched
responses with a separately supplied, private installed-client SDK fixture (never
included in this repository or runtime image). `verify_resource_discovery.mjs` then
performs the equivalent live check; pass `-` instead of a candidate map and optionally
an active-server-ID JSON file as its fifth argument. Root behavior is checked separately.

## Bootstrap and federation privacy

`patch_privacy_scope.py` addresses an observed startup regression: upstream bootstrap
treated **any** missing owner/team/visibility field as an orphan, then reassigned the
row to the bootstrap administrator and made it public. A valid owner-private row
with no team must not be treated that way.

The patched migration selects only rows with **both owner and team absent**, and
visibility absent or already `public` (the legacy schema default). Explicit PRIVATE,
TEAM, owned, or partially scoped records are preserved. PostgreSQL rechecks each row
under `FOR UPDATE` immediately before the existing assignment/commit, so a concurrent
operator scope update cannot be overwritten from an earlier batch snapshot.

New automatically federated tools/resources/prompts inherit the operator-selected
gateway owner, team, and visibility. Upstream descriptions are not authorization
instructions. Discovery updates preserve existing child overrides; the separate
explicit gateway policy and ownership APIs remain available and are tested.

Build-time checks use kind-specific source anchors, compile both patched modules, and
inspect each intended constructor's AST before writing. An identical neighboring
replacement block cannot falsely satisfy the intended patch's verification.

VPS-only real-code fixtures:
- `privacy_scope_fixture.py`: disposable SQLite ORM/bootstrap/refresh checks, including
  repeated bootstrap, owner/nonowner guards, explicit operator narrowing and transfer.
- `privacy_scope_postgres_fixture.py`: guarded empty PostgreSQL fixture database,
  two real connections, bounded admin-before-lock and admin-after-lock interleavings,
  and an actual `pg_blocking_pids` observation. No production data or login is used.

**Concurrency boundary:** production uses PostgreSQL. SQLite fixture results establish
serial scope preservation only; SQLite does not implement these `FOR UPDATE` locks.
Do not claim that the SQLite fixture proves concurrent migration safety.

## Plugins

> _Bind-mounted plugin folder: Claude Code · Opus 5.5 · 2026-11-09 (owner)._

`PLUGINS_ENABLED=true` turns the framework on. `LOG_LEVEL=WARNING` makes audit violations visible; the default `ERROR` hides them.

The plugin config and our own plugins are not in the image. They live in `plugins/` here, copied to `/data/probata/config/contextforge/plugins/` on ovh-app and mounted read-only at `/app/plugins/propria` (`PLUGINS_CONFIG_FILE=/app/plugins/propria/config.yaml`). ContextForge reads plugins only at startup, so a change takes a container restart, not a rebuild.

To change a plugin setting or add a plugin:

1. Edit `apply_plugin_modes.py` (and add the plugin's `.py` under `plugins/`).
2. Regenerate: `uv run --with pyyaml python apply_plugin_modes.py upstream-plugins-config-v1.1.0.yaml plugins/config.yaml`. The upstream file is v1.1.0's own `plugins/config.yaml`; it matched the running image on 2026-11-09.
3. Commit, copy `plugins/` to the host folder, restart `exec-contextforge`.

`apply_plugin_modes.py` sets SecretsDetection, EncodedExfilDetector, CircuitBreaker and Watchdog to `audit`. Everything else is left as configured.

`MemoryNoiseFilter` (`plugins/memory_noise.py`) cleans agent-transcript noise (tool output, system tags, pasted session-log records, encoded data, escaped dumps) out of `memsearch-search`, `memsearch-expand` and `memsearch-recall` results, and drops empty and repeated hits. Its line rules, `plugins/noise_rules.py`, are a byte-identical copy of the memsearch fork's `src/memsearch/noise_rules.py`, which also cleans chunks before memsearch embeds them; `plugins/UPSTREAM.json` records the source and SHA-256. Change the rules in the fork, then copy them here. Its `write_tools` list (tools whose string arguments are cleaned before the upstream stores them) is empty until a memory write tool sits behind the gateway.

- `audit` cannot block a call or change a payload. `permissive` is an alias for `transform`, which can change payloads, so it isn't used.
- `block_on_detection` stays on because it raises the violation audit mode logs; audit suppresses the block.
- Exfil detection details are off to keep case text out of logs, and `hex_secret_32` is off because dedup and content keys are 32-hex.

`PIIFilterPlugin`, which v1.1.0 ships in `enforce` mode, is set to `disabled` so case text passes unchanged.

## Payload cap

> _Claude Code · Opus 5.5 · 2026-11-12 (owner: "Set that cap at the max")._

v1.1.0's plugin framework checks every tool call's arguments and result against a hard-coded 1 MB cap, which a full Docstore source sync exceeds both ways. `patch_payload_size.py` makes it `PROPRIA_MAX_PAYLOAD_SIZE` (bytes), default 64 MiB, twice the Docstore's 32 MiB manifest budget.

> _Claude Code · Opus 5.5 · 2026-11-13 (owner: "Yes, apply both")._

A second, earlier limit cut tool calls off at 4 MiB with `413 Request body too large`: the MCP SDK's `StreamableHTTPSessionManager` checks every `/servers/<id>/mcp` request against `max_request_body_size`, default 4 MiB, and ContextForge (v1.1.0, v1.1.1, main) never passes it. `patch_body_limit.py` passes `PROPRIA_MAX_PAYLOAD_SIZE`, so one setting sizes both limits. The build fails if the SDK lacks the parameter or the call has changed.

## Request `_meta` limits

`META_MAX_DEPTH` (default 2), `META_MAX_BYTES` (default 4096) and `META_MAX_KEYS` (default 16) bound the `_meta` object a client sends with each request. Depth 2 rejected every Codex tool call with `-32602 meta_data exceeds maximum nesting depth (2)`, so `deploy/contextforge.yaml` sets depth 8 and 64 KiB. These are settings, so a change takes a redeploy, not a rebuild.

## Tailnet access

`patch_allow_tailnet.py` removes v1.1.0's hard-coded outbound block on `100.64.0.0/10`, which is every Tailscale address. No setting turns that check off. `SSRF_BLOCKED_NETWORKS` in `deploy/contextforge.yaml` drops the same range from the default deny list. The rest of SSRF protection stays on.

## Rollback

v1.1.0 migrates the database, so rolling back needs both parts, on the dedicated `contextforge` database only:

- Image `local/propria-contextforge:1.0.4-structured-plugins-20261101-r2` on ovh-app.
- Database dump `/data/propria/audits/contextforge-upgrade-20261101/contextforge-1.0.4-before-1.1.0-retry.dump` on ovh-files.

The 1.0.4 transport patch is obsolete, because v1.1.0 includes the structured-result fix. It is quarantined under `modules/Probata/probata/to_be_deleted/2026-11-01-contextforge-1.0.4-transport-patch/`.
