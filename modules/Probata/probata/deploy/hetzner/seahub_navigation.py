"""Manage the shared search link in the existing Seahub Tools menu."""

import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

_START = "# BEGIN Propria search navigation"
_END = "# END Propria search navigation"


def render_navigation(settings: str, workbench_url: str) -> str:
    origin = workbench_url.strip().rstrip("/")
    url = urlsplit(origin)
    if url.scheme != "https" or not url.hostname or any((url.username, url.password, url.path, url.query, url.fragment)):
        raise ValueError("WORKBENCH_URL must be the HTTPS Workbench origin")
    link = origin + "/search"
    marker_block = re.compile(rf"(?ms)^{re.escape(_START)}\n.*?^{re.escape(_END)}\n?")
    original = marker_block.sub("", settings).rstrip()
    return f'''{original}

{_START}
CUSTOM_NAV_ITEMS = [
    item for item in globals().get("CUSTOM_NAV_ITEMS", ())
    if item.get("link") != {link!r}
] + [{{"icon": "sf2-icon-star", "desc": "Propria Search", "link": {link!r}}}]
{_END}
'''


def main():
    url = os.environ.get("WORKBENCH_URL")
    if not url:
        return
    path = Path("/shared/seafile/conf/seahub_settings.py")
    if not path.is_file():
        return
    before = path.read_text(encoding="utf-8")
    after = render_navigation(before, url)
    if before == after:
        return

    stat = path.stat()
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as new:
        candidate = Path(new.name)
        try:
            os.fchmod(new.fileno(), stat.st_mode & 0o777)
            os.fchown(new.fileno(), stat.st_uid, stat.st_gid)
            new.write(after)
            new.flush()
            os.fsync(new.fileno())
            os.replace(candidate, path)
        finally:
            candidate.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
