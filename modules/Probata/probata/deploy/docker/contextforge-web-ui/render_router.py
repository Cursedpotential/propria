"""Render the private admin router from the same two origins as Compose."""

import re
import sys
from pathlib import Path
from urllib.parse import urlsplit


def hostname(origin):
    host = urlsplit(origin).hostname
    if not host or not re.fullmatch(r"[a-z0-9.-]+", host) or origin != "https://" + host:
        raise ValueError("Expected an HTTPS origin without a path or port")
    return host


def render(template, gateway, portal):
    host = hostname(gateway)
    return (template.replace("${CF_PRIVATE_HOST}", host)
            .replace("${CF_PRIVATE_HOST_PATTERN}", host.replace(".", r"\."))
            .replace("${CF_WEB_UI_HOST}", hostname(portal))
            .replace("${WEB_UI_PUBLIC_ORIGIN}", portal))


if __name__ == "__main__":
    template, env_path = map(Path, sys.argv[1:])
    settings = dict(line.split("=", 1) for line in env_path.read_text().splitlines()
                    if line.startswith(("APP_DOMAIN=", "WEB_UI_PUBLIC_ORIGIN=")))
    sys.stdout.write(render(template.read_text(), settings["APP_DOMAIN"], settings["WEB_UI_PUBLIC_ORIGIN"]))
