"""Set the watch-only plugin set in the image's ContextForge plugin config at build time.

Byline: Claude Code · Opus 5.5 · 2026-11-01 (owner option A).

Inputs: path of plugins/config.yaml. Output: the file rewritten with four plugins in `audit` mode.
Side effects: writes that one file; exits non-zero if a plugin is missing or any other plugin is active.
Pick this over a host-mounted config so the setting ships with the image's own plugin list.

`audit` is the framework's observe-only mode: it cannot block a call or change a payload. Its
`permissive` alias maps to `transform`, which can change payloads, so it is not used here. `hex_secret_32`
is off because this platform's dedup keys and content keys are 32-hex strings, not secrets.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

WATCH_ONLY = {"SecretsDetection", "EncodedExfilDetector", "CircuitBreaker", "Watchdog"}
DETECTORS = {"SecretsDetection", "EncodedExfilDetector"}


def main(path: str) -> None:
    """Apply the modes, then re-read the file and refuse anything other than the intended result."""
    target = Path(path)
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    for plugin in data["plugins"]:
        if plugin["name"] not in WATCH_ONLY:
            continue
        plugin["mode"] = "audit"
        if plugin["name"] in DETECTORS:
            # block_on_detection is what raises the violation audit mode logs; audit suppresses the block itself.
            plugin["config"].update({"redact": False, "block_on_detection": True})
        if plugin["name"] == "EncodedExfilDetector":
            plugin["config"]["include_detection_details"] = False  # keep case text out of logs
        if plugin["name"] == "SecretsDetection":
            plugin["config"]["enabled"]["hex_secret_32"] = False
    target.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    active = {p["name"]: p["mode"] for p in yaml.safe_load(target.read_text(encoding="utf-8"))["plugins"] if p["mode"] != "disabled"}
    if active != {name: "audit" for name in WATCH_ONLY}:
        raise SystemExit(f"unexpected active plugins: {active}")
    print(f"watch-only plugins set: {sorted(active)}")


if __name__ == "__main__":
    main(sys.argv[1])
