"""Render the private admin router from the same two origins as Compose."""

import re
import sys
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit


def hostname(origin):
    host = urlsplit(origin).hostname
    if not host or not re.fullmatch(r"[a-z0-9.-]+", host) or origin != "https://" + host:
        raise ValueError("Expected an HTTPS origin without a path or port")
    return host


def render(template, gateway, portal, upstream=None, edge_peer=None):
    host = hostname(gateway)
    rendered = (template.replace("${CF_PRIVATE_HOST}", host)
                .replace("${CF_PRIVATE_HOST_PATTERN}", host.replace(".", r"\."))
                .replace("${CF_WEB_UI_HOST}", hostname(portal))
                .replace("${WEB_UI_PUBLIC_ORIGIN}", portal))
    if "${CF_WEB_UI_UPSTREAM}" in rendered:
        upstream = upstream or "http://propria-contextforge-ui:3000"
        parsed = urlsplit(upstream)
        if (
            parsed.scheme != "http"
            or not parsed.hostname
            or not re.fullmatch(r"[a-z0-9.:-]+", parsed.netloc)
            or parsed.path or parsed.query or parsed.fragment
        ):
            raise ValueError("Expected a private HTTP upstream origin")
        rendered = rendered.replace("${CF_WEB_UI_UPSTREAM}", upstream)
    if "${CF_WEB_UI_EDGE_PEER}" in rendered:
        rendered = rendered.replace("${CF_WEB_UI_EDGE_PEER}", str(ip_address(edge_peer)))
    return rendered


if __name__ == "__main__":
    template, env_path = map(Path, sys.argv[1:])
    keys = ("APP_DOMAIN=", "WEB_UI_PUBLIC_ORIGIN=", "CF_WEB_UI_UPSTREAM=", "CF_WEB_UI_EDGE_PEER=")
    settings = dict(line.split("=", 1) for line in env_path.read_text().splitlines() if line.startswith(keys))
    sys.stdout.write(render(
        template.read_text(),
        settings["APP_DOMAIN"],
        settings["WEB_UI_PUBLIC_ORIGIN"],
        settings.get("CF_WEB_UI_UPSTREAM"),
        settings.get("CF_WEB_UI_EDGE_PEER"),
    ))
