"""Raise the plugin framework's 1 MB payload cap and make it a setting (image build time).

Byline: Claude Code · Opus 5.5 · 2026-11-12. Owner 2026-11-12 18:22: "Set that cap at the max".

Inputs: none; finds the installed cpex package. Output: cpex/framework/manager.py rewritten.
Side effects: writes that one file. Raises if the expected line is absent, since the pinned image would then differ.

Why: v1.1.0's plugin framework (cpex) hard-codes `MAX_PAYLOAD_SIZE = 1_000_000` and checks every tool call's
arguments and every result against it, with no setting. A full Docstore source sync sends a ~7 MB manifest (413) and
the all-ADR read returns 1.47 MB ("Result size … exceeds limit of 1000000 bytes"), so both failed at the gateway.
The cap now comes from `PROPRIA_MAX_PAYLOAD_SIZE` (bytes), default 64 MiB: twice the Docstore's own 32 MiB
manifest budget, so the gateway is never the narrowest limit. The check itself stays.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

OLD = "MAX_PAYLOAD_SIZE = 1_000_000  # 1MB\n"
NEW = (
    "# Propria: the cap is a setting (deploy/docker/contextforge/patch_payload_size.py); default 64 MiB.\n"
    'MAX_PAYLOAD_SIZE = int(__import__("os").environ.get("PROPRIA_MAX_PAYLOAD_SIZE", str(64 * 1024 * 1024)))\n'
)


def main() -> None:
    """Apply the patch and report the file changed."""
    spec = importlib.util.find_spec("cpex")
    target = Path(next(iter(spec.submodule_search_locations))) / "framework" / "manager.py"
    source = target.read_text(encoding="utf-8")
    if source.count(OLD) != 1:
        raise SystemExit(f"expected one MAX_PAYLOAD_SIZE line in {target}, found {source.count(OLD)}")
    target.write_text(source.replace(OLD, NEW), encoding="utf-8")
    print(f"plugin payload cap now PROPRIA_MAX_PAYLOAD_SIZE (default 64 MiB) in {target}")


if __name__ == "__main__":
    main()
