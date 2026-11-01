"""Remove v1.1.0's hard-coded outbound block on 100.64.0.0/10 at image build time.

Byline: Claude Code · Opus 5.5 · 2026-11-01.

Inputs: none; finds the installed mcpgateway package. Output: common/validators.py rewritten.
Side effects: writes that one file. Raises if the expected line is absent, since the pinned image would then differ.
Pick this over SSRF_PROTECTION_ENABLED=false, which would also drop the cloud-metadata and link-local blocks.

Tailscale addresses sit in 100.64.0.0/10, and most of this gateway's upstreams are on the tailnet. The range can be
listed in SSRF_BLOCKED_NETWORKS, but v1.1.0 also rejects it in code with no setting to turn that off, and this
removes only that check. The rest of SSRF protection stays on, and the deny list comes from SSRF_BLOCKED_NETWORKS.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

CHECK = """            restricted_ip_kind = _classify_restricted_outbound_ip(ip_addr)
            if restricted_ip_kind == "cgnat":
                raise UrlPolicyError("url_private_network_blocked", f"{field_name} contains shared address space which is blocked by SSRF protection")

"""


def main() -> None:
    """Remove the check and report the file changed."""
    spec = importlib.util.find_spec("mcpgateway")
    target = Path(next(iter(spec.submodule_search_locations))) / "common" / "validators.py"
    source = target.read_text(encoding="utf-8")
    if source.count(CHECK) != 1:
        raise SystemExit(f"expected one CGNAT check in {target}, found {source.count(CHECK)}")
    target.write_text(source.replace(CHECK, ""), encoding="utf-8")
    print(f"removed the CGNAT outbound check from {target}")


if __name__ == "__main__":
    main()
