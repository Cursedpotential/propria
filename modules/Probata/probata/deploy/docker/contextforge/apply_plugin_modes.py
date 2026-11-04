"""Set the plugin modes and configs in the image's ContextForge plugin config at build time.

Byline: Claude Code · Opus 5.5 · 2026-11-01 (owner option A); result-shaping plugins added by
Claude Code · Fable 5.1 · 2026-11-04 (owner-approved plan "Serve ContextForge MCP servers directly").

Inputs: path of plugins/config.yaml. Output: the file rewritten with the plugins named below set as
described. Side effects: writes that one file. Other plugins and any added later are left as configured.
Pick this over a host-mounted config so the setting ships with the image's own plugin list.

Modes (ContextForge 1.1.0): `audit` observes only and can neither block a call nor change a payload;
`enforce` may change or block a payload; `permissive` is an alias for `transform`. Every plugin that
rewrites results runs in `enforce`, with its scope narrowed by the exact tool-name lists below
(ToonEncoder `exclude_tools`, CachedToolResult `cacheable_tools` match exact names: v1.1.0 source,
`_should_process_tool` and `CacheConfig`). `block_on_detection` stays on because it is what raises the
violation audit mode logs; audit suppresses the block. `hex_secret_32` is off because this platform's
dedup keys and content keys are 32-hex strings, not secrets.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

WATCH_ONLY = {"SecretsDetection", "EncodedExfilDetector", "CircuitBreaker", "Watchdog"}
DETECTORS = {"SecretsDetection", "EncodedExfilDetector"}

# Tool-name prefixes whose results must reach clients byte-for-byte: case text, source locators and
# documentation records (source-traceability rule, owner 2026-10-04). These are never TOON-encoded,
# truncated or cached. The gateway composes exposed names as `<gateway slug>-<original name>`.
EXACT_RESULT_PREFIXES = ("docstore-", "family-court-", "memsearch-", "superindex-", "advocatio-")

# Read-only documentation lookups whose answer for the same arguments is stable for minutes.
CACHEABLE_PREFIXES = ("context7-", "cloudflare-docs-", "n8n-docs-", "glide-docs-", "hugging-face-hub-")


def exposed_tool_names() -> list[str]:
    """Return the exact exposed tool names, from the catalog snapshot shipped beside this script.

    The snapshot is `tool-names.txt` (one name per line), regenerated from the live gateway's
    `GET /tools` before each image build by `deploy/docker/contextforge/README.md`'s recipe.
    An absent snapshot leaves every list empty, so the plugins apply to nothing rather than to
    the wrong tools; the build prints that case.
    """
    snapshot = Path(__file__).with_name("tool-names.txt")
    if not snapshot.exists():
        print("tool-names.txt absent: result-shaping plugins get empty tool lists")
        return []
    return [line.strip() for line in snapshot.read_text(encoding="utf-8").splitlines() if line.strip()]


def main(path: str) -> None:
    """Apply the modes and print the active plugins."""
    target = Path(path)
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    names = exposed_tool_names()
    exact = [n for n in names if n.startswith(EXACT_RESULT_PREFIXES)]
    cacheable = [n for n in names if n.startswith(CACHEABLE_PREFIXES)]

    for plugin in data["plugins"]:
        name = plugin["name"]
        if name == "PIIFilterPlugin":
            # v1.1.0 ships this in enforce mode, where it can change or block results. Case text must pass unchanged.
            plugin["mode"] = "disabled"
        elif name in WATCH_ONLY:
            plugin["mode"] = "audit"
            if name in DETECTORS:
                # block_on_detection is what raises the violation audit mode logs; audit suppresses the block itself.
                plugin["config"].update({"redact": False, "block_on_detection": True})
            if name == "EncodedExfilDetector":
                plugin["config"]["include_detection_details"] = False  # keep case text out of logs
            if name == "SecretsDetection":
                plugin["config"]["enabled"]["hex_secret_32"] = False
        elif name == "ToonEncoder":
            # TOON compacts JSON results (30-70% fewer tokens on large payloads) for every tool except the exact-result set.
            plugin["mode"] = "enforce"
            plugin["config"].update({"min_size_bytes": 100, "exclude_tools": exact, "add_format_marker": True, "skip_on_error": True})
        elif name == "CachedToolResultPlugin":
            # Same arguments within 5 minutes answer from memory; documentation lookups only.
            plugin["mode"] = "enforce"
            plugin["config"].update({"cacheable_tools": cacheable, "ttl": 300})
        elif name == "JSONRepairPlugin":
            # Repairs almost-JSON tool results (trailing commas, unbalanced braces) into valid JSON; no-op on valid results.
            plugin["mode"] = "enforce"
        elif name == "RetryWithBackoffPlugin":
            # Retry 429/5xx answers, but only for read-only lookups: a retried write (n8n execute, Coolify deploy)
            # could run twice. The default is zero retries; the overrides name the tools that may retry.
            plugin["mode"] = "enforce"
            retryable = [n for n in names if n.startswith(CACHEABLE_PREFIXES + ("superindex-", "memsearch-", "docstore-search", "docstore-get"))]
            plugin["config"].update({"max_retries": 0, "tool_overrides": {n: {"max_retries": 2} for n in retryable}})
        elif name == "OutputLengthGuardPlugin":
            # Safety net against results that overflow client tool-output limits. Exact-result tools are not
            # excluded here on purpose: a 60 000-character cut-off with the "…" marker is still better than a
            # client-side overflow, and the marker shows the cut.
            plugin["mode"] = "enforce"
            plugin["config"].update({"max_chars": 60000, "limit_mode": "character", "strategy": "truncate", "word_boundary": True})
    target.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    active = sorted(p["name"] for p in data["plugins"] if p["mode"] != "disabled")
    print(f"active plugins: {active}")
    print(f"exact-result tools (no TOON/cache): {len(exact)}; cacheable tools: {len(cacheable)}")


if __name__ == "__main__":
    main(sys.argv[1])
