# ContextForge 1.0.4 structured tool result repair

Byline: Codex, GPT-6, 2026-10-21.

The live 1.0.4 transport returned an empty content list before looking at
`structured_content`. A valid native result such as `content: []` plus
`structuredContent: {result: []}` therefore failed the connected server's MCP
output-schema validation. The native endpoint and ContextForge `/rpc` retained
the same successful empty result. Claim reads exposed this transport defect.

This overlay starts from the exact deployed image digest, checks the upstream
transport file SHA-256, and changes two guards: only a missing result takes the
early return; a structured dictionary is returned even when empty. It preserves
the schema validation path, error results, unstructured content, version 1.0.4,
dependencies, non-root identity, authentication and database configuration.

The Docker build executes the actual transport normalization block extracted
from its AST against isolated tool invocation doubles and real MCP SDK content
types. Tests reproduce the old failure and verify structured-only empty lists,
empty dictionaries and populated dictionaries; empty/None responses; normal text;
and errors with/without content. They do not invoke tools, servers or databases.

`deploy/contextforge.yaml` builds this overlay. The unchanged existing Coolify
application owns deployment and persistence. Rollback config and the exact prior
image alias were retained on ovh-app under
`/data/propria/audits/contextforge-structured-20261021T130530Z` and
`local/contextforge-rollback:1.0.4-20261021`. Private config files are mode 0600
inside a mode 0700 directory. No credentials belong in this source folder.

## Plugins

> _Byline: Claude Code · Opus 5.5 · 2026-11-01_

`PLUGINS_ENABLED=true` in `deploy/contextforge.yaml`. `LOG_LEVEL=WARNING` is what makes audit violations visible; the default `ERROR` hides them. `apply_plugin_modes.py` sets four plugins to `audit` at build time: SecretsDetection, EncodedExfilDetector, CircuitBreaker, Watchdog. The other 39 stay disabled; to add or change one, edit that script or add the plugin to the config. `audit` cannot block a call or change a payload; `permissive` is an alias for `transform`, which can change payloads, so it isn't used. Exfil detection details are off to keep case text out of logs, and `hex_secret_32` is off because dedup and content keys are 32-hex.
