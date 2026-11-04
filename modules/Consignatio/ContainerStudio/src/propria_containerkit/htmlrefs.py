"""Safe, dependency-free HTML URL reference extraction; no script execution."""
from __future__ import annotations
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
from posixpath import normpath


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs: list[tuple[str, str, str]] = []
        self.meta: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        kv = dict(attrs)
        if tag == 'meta' and kv.get('name') and kv.get('content'):
            self.meta[kv['name']] = kv['content']
        for attr in ('href','src','poster'):
            if kv.get(attr):
                self.refs.append((tag, attr, kv[attr]))


def parse_html_refs(html: str) -> list[tuple[str, str, str]]:
    parser = _Parser()
    parser.feed(html)
    return parser.refs


def relative_target(value: str, *, base_dir: str = '') -> str | None:
    """Resolve a reference within an export; reject URL, traversal, query or drive paths."""
    if not value or value.startswith(('//', '/', '\\', '#')):
        return None
    parts = urlsplit(value)
    if parts.scheme or parts.netloc or not parts.path:
        return None
    raw = unquote(parts.path).replace('\\', '/')
    if '\x00' in raw:
        return None
    joined = normpath((base_dir + '/' + raw).lstrip('/'))
    if joined in ('', '.') or joined.startswith('../') or joined == '..' or joined.startswith('/'):
        return None
    if any(x == '..' for x in raw.split('/')):
        # Do not allow even a technically in-bounds traversal in untrusted exports.
        return None
    return joined


def export_links(html: str, *, base_dir: str = '') -> list[str]:
    out: list[str] = []
    for _tag, attr, ref in parse_html_refs(html):
        if attr in ('href','src','poster'):
            item = relative_target(ref, base_dir=base_dir)
            if item is not None and item not in out:
                out.append(item)
    return out
