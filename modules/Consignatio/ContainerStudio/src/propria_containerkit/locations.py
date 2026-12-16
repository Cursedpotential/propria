"""Where a candidate's source file is now: resolved from the source-root configuration, never from a stored prefix.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5, Matt's C5: "Rescan the candidates with the new root. And then
> make sure that we're not going to have the same stillness problem going forward.")_

Candidates saved before the 2026-11-12 move point at ``b2://salem-data/consignatio/vault/v1/…`` and
``file:///mnt/b2-vault-v1/…``; the files now sit under ``salem-data/archive/vault/v1/`` (read through OpenList). A
stored URI is a last-seen hint. A candidate's identity is its scan root plus its path relative to that root: the
container's ``source_identity`` (``vault:<root>/<sub>``, see ``api.location_identity``) and the member's ``path``.
Its current location is computed from the root configuration whenever it is read, checked or rescanned:

* ``CS_SCAN_ROOTS_JSON``: root ID -> the folder that holds the root now (the mount);
* ``CS_SUPERINDEX_PREFIXES_JSON``: root ID -> its current B2 key prefix (``archive/vault/v1/``);
* ``CS_MOUNT_ALIASES_JSON``: retired mount folder -> current folder (old ``file://`` rows);
* ``CS_RETIRED_KEY_PREFIXES_JSON``: retired B2 key prefix -> current prefix (old ``b2://`` rows), e.g.
  ``{"consignatio/vault/v1/": "archive/vault/v1/"}``.

When files move again, only that configuration changes. ``check_candidate_sources`` reports every candidate source as
current, stale or unresolved (CLI exit 3 when any is unresolved: it is a check), streaming the occurrence rows page by
page with progress on stderr and resolving each distinct file once (a ZIP's thousands of member rows share one stat).
``rescan_candidates`` re-runs today's detectors on each stored candidate container over the resolved files and
rewrites its candidate rows with current locations. **A source that does not resolve never blocks anything** (Matt
2026-11-16 11:18: "Blocked from what? They should just be candidates anyways, flags in a DB"): the rescan first looks
for the file in Unity ``casevault.index.files`` by its stored hash and size (the one search module's
``/v1/search/copies``), and a source still not found stays on the candidate as a flag (``source_state``
``unresolved``, the reason, the last-known path and URI) instead of holding back its container or failing the run.
The rescan is a dry run unless ``apply`` is set. It never touches a created (working) container, an adopted package or
a source file. Detectors follow the HARD RULE (``docs/OWNER-RULES.md``): they only detect; packages stay whole.
Byline for the never-blocks rescan, the Unity re-find, streaming and ZIP-member handling: Claude Code · Opus 5.5 ·
2026-11-16 (task studio).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from .quality import QUALITY_FIELDS, copy_quality_policy
from .storage_config import ACTIVE_STORAGE_SCHEMES

def _primary_setting(name: str, environ: Mapping[str, str] | None) -> str:
    env = os.environ if environ is None else environ
    value = env.get(name, "").strip()
    if not value:
        raise ValueError(f"{name} is required")
    return value


def primary_storage_scheme(environ: Mapping[str, str] | None = None) -> str:
    scheme = _primary_setting("PROPRIA_PRIMARY_STORAGE_SCHEME", environ).lower()
    if scheme not in ACTIVE_STORAGE_SCHEMES:
        raise ValueError("PROPRIA_PRIMARY_STORAGE_SCHEME must be gdrive or linode")
    return scheme


def primary_storage_bucket(environ: Mapping[str, str] | None = None) -> str:
    return _primary_setting("PROPRIA_PRIMARY_STORAGE_BUCKET", environ)


def primary_source_root():
    """Resolve one unambiguous browser root for the configured storage account."""
    from .storage_config import configured_source_roots

    scheme, bucket = primary_storage_scheme(), primary_storage_bucket()
    matches = [root for root in configured_source_roots().values()
               if (root.scheme, root.bucket) == (scheme, bucket)]
    if len(matches) != 1:
        raise ValueError("Primary storage requires exactly one matching source root")
    return matches[0]


def primary_root_id() -> str:
    return primary_source_root().root_id


def drive_mount(roots: Mapping[str, Path]) -> Path:
    """Use the same registered full Drive root for source pins and recovery archives."""
    root = primary_source_root()
    if root.scheme != "gdrive" or root.key_prefix or root.root_id not in roots:
        raise ValueError("Primary Google Drive account requires a full Studio mount")
    return roots[root.root_id]


def primary_storage_home_prefix(environ: Mapping[str, str] | None = None) -> str:
    raw = _primary_setting("PROPRIA_PRIMARY_STORAGE_HOME_PREFIX", environ).strip("/")
    if not raw:
        raise ValueError("A non-empty container home prefix is required")
    return raw + "/"


def primary_storage_home_root(environ: Mapping[str, str] | None = None) -> str:
    """Configured home prefix without trailing slash."""
    return primary_storage_home_prefix(environ).rstrip("/")


def primary_storage_source_prefixes(environ: Mapping[str, str] | None = None) -> tuple[str, ...]:
    """Allowed source key prefixes inside the primary bucket (comma-separated; '*' admits any key)."""
    raw = _primary_setting("PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES", environ)
    if raw.strip() == "*":
        return ("",)
    return tuple(part.strip().lstrip("/").rstrip("/") + "/" for part in raw.split(",") if part.strip())


def primary_storage_volume_name(environ: Mapping[str, str] | None = None) -> str:
    """Configured Unity external volume name for containers."""
    return _primary_setting("PROPRIA_PRIMARY_STORAGE_VOLUME_NAME", environ)


def primary_storage_volume_root(environ: Mapping[str, str] | None = None) -> str:
    return _primary_setting("PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT", environ).rstrip("/")


def upload_storage_volume_name(environ: Mapping[str, str] | None = None) -> str:
    env = os.environ if environ is None else environ
    return env.get("PROPRIA_UPLOAD_STORAGE_VOLUME_NAME", "").strip()


def upload_storage_scheme(environ: Mapping[str, str] | None = None) -> str:
    """The upload signing scheme, falling back to the primary storage scheme."""
    env = os.environ if environ is None else environ
    scheme = env.get("PROPRIA_UPLOAD_STORAGE_SCHEME", "").strip().lower() or primary_storage_scheme(env)
    if scheme not in ACTIVE_STORAGE_SCHEMES:
        raise ValueError("PROPRIA_UPLOAD_STORAGE_SCHEME must be gdrive or linode")
    return scheme


def upload_storage_bucket(environ: Mapping[str, str] | None = None) -> str:
    """The signing bucket, matching the browser signer and Go upload worker defaults."""
    env = os.environ if environ is None else environ
    return env.get("PROPRIA_UPLOAD_STORAGE_BUCKET", "").strip() or primary_storage_bucket(env)


def accepted_storage_schemes(environ: Mapping[str, str] | None = None) -> tuple[str, ...]:
    """Object-store locator schemes accepted for pinned sources."""
    return ACTIVE_STORAGE_SCHEMES


#: Providers whose detector changed under the 2026-11-16 HARD RULES (S5 and S5b); the rescan re-runs only these. ``ai_chat`` (already
#: whole-file; its selected-export route narrows members) and ``generic`` candidates are left as they are and listed.
RESCANNED_PROVIDERS = ("facebook", "snapchat", "google_takeout", "phone", "sms_backup")

#: Findings a proposal route adds on top of the detector (takeout_sets.py, sms_sets.py, engine.discover). A rescan
#: re-runs only the detector, so these are carried over unchanged instead of being cleared with the old rows.
ROUTE_FINDINGS = ("takeout_set", "sms_backup_person_set", "unknown_owner", "owner_not_in_people_map",
                  "same_number_other_container")


class SourceUnresolved(FileNotFoundError):
    """A candidate's source file cannot be found at any current location the configuration allows."""

    def __init__(self, path: str, stored_uri: str | None, tried: list[str]):
        self.path, self.stored_uri, self.tried = path, stored_uri, tried
        super().__init__(f"Source not found: {path} (stored {stored_uri or 'no URI'}; tried {', '.join(tried) or 'nothing'})")


@dataclass(frozen=True)
class Resolved:
    """One source's current location: its root, path relative to that root, local file, current URI and basis."""

    root_id: str
    relative_path: str
    local: Path
    uri: str
    basis: str
    stale: bool


def _json_map(env: Mapping[str, str], name: str) -> dict[str, str]:
    """Read one JSON object setting of string to string; raise ValueError naming the setting when it is malformed."""
    try:
        obj = json.loads(env.get(name) or "{}")
    except ValueError as exc:
        raise ValueError(f"{name} must be a JSON object") from exc
    if not isinstance(obj, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in obj.items()):
        raise ValueError(f"{name} must be an object of string to string")
    return obj


def retired_key_prefixes(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Retired B2 key prefix -> current prefix (``CS_RETIRED_KEY_PREFIXES_JSON``), longest first, each ending in ``/``."""
    pairs = {k.rstrip("/") + "/": v.rstrip("/") + "/"
             for k, v in _json_map(environ if environ is not None else os.environ, "CS_RETIRED_KEY_PREFIXES_JSON").items()
             if k.strip("/") and v.strip("/")}
    return dict(sorted(pairs.items(), key=lambda kv: len(kv[0]), reverse=True))


def current_key(key: str, retired: Mapping[str, str]) -> str:
    """A B2 key with a retired prefix replaced by its current prefix; unchanged when no retired prefix matches."""
    for old, new in retired.items():
        if key.startswith(old):
            return new + key[len(old):]
    return key


@dataclass
class SourceLocations:
    """Resolve candidate sources against the configured roots. Read-only: it only stats files under those roots.

    Each distinct file is resolved once per instance (``_memo``): a ZIP's member rows, the same file in several
    packages and repeated stats of a root folder all reuse the first answer, which is what made ``check-sources``
    take about 40 ms a row on the live store (receipt 2026-11-16). One instance per run; files moving mid-run are not
    seen until the next run. Claude Code · Opus 5.5 · 2026-11-16 (task studio).
    """

    roots: Mapping[str, Path]
    prefixes: Mapping[str, str] = field(default_factory=dict)
    mount_aliases: Mapping[str, str] = field(default_factory=dict)
    retired_prefixes: Mapping[str, str] = field(default_factory=dict)
    bucket: str = field(default_factory=primary_storage_bucket)
    scheme: str = field(default_factory=primary_storage_scheme)
    _memo: dict = field(default_factory=dict, repr=False, compare=False)

    def _cached(self, key: tuple, compute):
        """Memoize one pure-per-run lookup (stats, root matches, prefixes) under ``key``."""
        if key not in self._memo:
            self._memo[key] = compute()
        return self._memo[key]

    def _roots_deepest_first(self) -> list[tuple[str, Path]]:
        """The roots, deepest folder first, sorted once per instance."""
        return self._cached(("roots",), lambda: sorted(self.roots.items(), key=lambda kv: len(str(kv[1])),
                                                        reverse=True))

    def _is_file(self, path: Path) -> bool:
        """``path.is_file()``, once per path per run."""
        return self._cached(("is_file", str(path)), path.is_file)

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> "SourceLocations":
        """Build from the four settings in the module docstring; raises ValueError naming a malformed setting."""
        from .api import configured_roots, superindex_prefixes
        from .preview import mount_aliases

        env = environ if environ is not None else os.environ
        return cls(roots=configured_roots(env), prefixes=superindex_prefixes(env), mount_aliases=mount_aliases(env),
                   retired_prefixes=retired_key_prefixes(env),
                   bucket=primary_storage_bucket(env),
                   scheme=primary_storage_scheme(env))

    def public(self) -> dict:
        """The configuration in force (root folders, prefixes, aliases), for a report. Holds no secret."""
        return {"roots": {k: str(v) for k, v in sorted(self.roots.items())}, "prefixes": dict(self.prefixes),
                "mount_aliases": dict(self.mount_aliases), "retired_prefixes": dict(self.retired_prefixes),
                "bucket": self.bucket}

    # -- the pieces --------------------------------------------------------------------------------------------
    def _resolved(self, path: Path) -> Path:
        """``path.resolve()`` (symlinks followed), once per path per run."""
        return self._cached(("resolve", str(path)), path.resolve)

    def _inside(self, path: Path) -> tuple[str, Path] | None:
        """The (root ID, root folder) that holds ``path``, deepest root first; None when no root holds it."""
        def compute():
            """Match the resolved path against the roots."""
            resolved = self._resolved(path)
            for root_id, base in self._roots_deepest_first():
                if resolved == base or resolved.is_relative_to(base):
                    return root_id, base
            return None
        return self._cached(("inside", str(path)), compute)

    def _key_prefix(self, root_id: str) -> str | None:
        """The current B2 key prefix of a root (or of its expanded child root), or None."""
        from .api import superindex_prefix

        return self._cached(("key_prefix", root_id), lambda: superindex_prefix(root_id, self.roots, self.prefixes))

    def _prefix_base(self, root_id: str) -> Path | None:
        """``preview.prefix_base`` for a root ID, once per run."""
        from .preview import prefix_base

        return self._cached(("prefix_base", root_id), lambda: prefix_base(self.roots, root_id))

    def local_for_key(self, key: str) -> tuple[str, Path, str] | None:
        """(root ID, local file, path relative to that root) for a current B2 key under a configured prefix, or None.

        Used to read a file the Unity index found by hash: the key names where it is now; the roots say which folder
        shows it. Pure apart from cached lookups; does not stat.
        """
        for root_id, prefix in sorted(self.prefixes.items(), key=lambda kv: len(kv[1]), reverse=True):
            base = self._prefix_base(root_id) if key.startswith(prefix) else None
            if base is not None:
                rel = key[len(prefix):]
                if rel and not any(part in ("", ".", "..") for part in rel.split("/")):
                    return root_id, base.joinpath(*rel.split("/")), rel
        return None

    def _from_identity(self, identity: str | None, path: str) -> tuple[str, Path, str] | None:
        """(root ID, local file, path relative to that root) from a ``vault:<root>/<sub>`` identity and a member path."""
        if not identity or not identity.startswith("vault:"):
            return None
        body = identity[len("vault:"):].split("#", 1)[0].strip("/")
        match = max((rid for rid in self.roots if body == rid or body.startswith(rid + "/")), key=len, default=None)
        if match is None:
            return None
        sub = body[len(match):].strip("/")
        relative = "/".join(x for x in (sub, path) if x)
        if any(part in ("", ".", "..") for part in relative.split("/")):
            return None
        return match, self.roots[match].joinpath(*relative.split("/")), relative

    def _schemes(self) -> tuple[str, ...]:
        return (self.scheme,) if self.scheme in ACTIVE_STORAGE_SCHEMES else ()

    def _from_uri(self, uri: str | None) -> tuple[str, Path, str] | None:
        """(root ID, local file, relative path) from a stored ``file://`` or object-store URI, through aliases and prefixes."""
        if not uri:
            return None
        parsed = urlparse(uri)
        if parsed.scheme == "file":
            local = Path(url2pathname(parsed.path))
            hit = self._inside(local)
            return (hit[0], local, self._resolved(local).relative_to(hit[1]).as_posix()) if hit else None
        if parsed.scheme in self._schemes() and parsed.netloc == self.bucket:
            return self.local_for_key(unquote(parsed.path).lstrip("/"))
        return None

    def key_for_uri(self, uri: str | None) -> str | None:
        """The current object-store key a stored member's URI stands for, or None.

        A configured-scheme/``b2://``/``s3://`` URI names its key (a retired prefix read as its current one); a ``file://`` path counts
        when a root with a key prefix holds it. Used by the copy-quality gate (``quality.CopyQualityGate``).
        """
        if not uri:
            return None
        parsed = urlparse(uri)
        if parsed.scheme in self._schemes() and parsed.netloc == self.bucket:
            return unquote(parsed.path).lstrip("/") or None
        hit = self._from_uri(uri) if parsed.scheme == "file" else None
        prefix = None if hit is None else self._key_prefix(hit[0])
        return None if prefix is None else prefix + hit[2]

    def _uri_for(self, root_id: str, relative: str, local: Path, scheme: str) -> str:
        """The current URI in the stored URI's scheme: ``<scheme>://bucket/<current prefix><path>`` or the local file URI."""
        if scheme in self._schemes():
            prefix = self._key_prefix(root_id)
            if prefix is not None:
                return f"{scheme}://{self.bucket}/{prefix}{relative}"
        return local.as_uri()

    # -- the contract ------------------------------------------------------------------------------------------
    def resolve(self, *, path: str, uri: str | None = None, source_identity: str | None = None) -> Resolved:
        """Return where one candidate source is now; raise SourceUnresolved when it is nowhere the roots allow.

        Inputs: the member ``path`` (relative to its scan), the stored ``uri`` (a hint) and the container's
        ``source_identity``. Tries the identity first (root + path, independent of any prefix), then the stored URI
        through the mount aliases and retired key prefixes. A location counts only when the file exists under an
        authorized root. A row of a member inside an archive (``<archive uri>#member=<name>``, ``inventory.py``) is the
        archive's location plus the same fragment: its ``path`` is the member's name inside the archive, so only the
        archive is looked for (2026-11-16, task studio; before, the member name was stat'ed as a file and the
        fragment was dropped from the current URI). Output: Resolved with ``stale`` True when the current URI differs
        from the stored one. Reads: one ``stat`` per distinct file per run (memoized). Writes nothing.
        """
        base_uri, _, fragment = (uri or "").partition("#")
        key = (base_uri, None if fragment else path, None if fragment else source_identity)
        outcome = self._cached(("resolve",) + key, lambda: self._locate(path=path, uri=base_uri or None,
                                                                         source_identity=None if fragment
                                                                         else source_identity))
        if isinstance(outcome, SourceUnresolved):
            raise SourceUnresolved(path, uri, outcome.tried)
        if not fragment:
            return outcome
        current = f"{outcome.uri}#{fragment}"
        return Resolved(outcome.root_id, outcome.relative_path, outcome.local, current, outcome.basis, current != uri)

    def _locate(self, *, path: str, uri: str | None, source_identity: str | None) -> Resolved | SourceUnresolved:
        """One uncached resolution (``resolve`` without the archive fragment); a miss is returned, not raised."""
        parsed = urlparse(uri or "")
        scheme = parsed.scheme or "file"
        tried: list[str] = []
        if scheme != "file" and (scheme not in self._schemes() or parsed.netloc != self.bucket):
            return SourceUnresolved(path, uri, tried)
        for basis, hit in (("scan_root_and_path", self._from_identity(source_identity, path)),
                           ("stored_uri_through_config", self._from_uri(uri))):
            if hit is None:
                continue
            root_id, local, relative = hit
            tried.append(str(local))
            inside = self._inside(local)
            if inside is None or not self._is_file(local):
                continue
            current = self._uri_for(root_id, relative, local, scheme)
            return Resolved(root_id, relative, self._resolved(local), current, basis, current != uri)
        return SourceUnresolved(path, uri, tried)


# -- workspace checks and the rescan ---------------------------------------------------------------------------
def _candidate_containers(ws, container_ids: list[str] | None) -> list[dict]:
    """Every candidate (non-working) container row, or only the named ones, with its payload."""
    rows: list[dict] = []
    after = ""
    while True:
        page = ws._query("SELECT unit_id, provider, source_label, record_kind, payload FROM cs_container WHERE "
                         "((record_kind ?? '') != 'working') AND unit_id > $after ORDER BY unit_id LIMIT 500;",
                         {"after": after}) or []
        rows += [r for r in page if not container_ids or r["unit_id"] in container_ids]
        if len(page) < 500:
            return rows
        after = page[-1]["unit_id"]


def _occurrence_pages(ws, container_id: str, columns: str = "unit_id, package_id, uri, path, role, payload",
                      page: int = 5000):
    """Yield one container's stored occurrence rows a page at a time (keyset paging on ``unit_id``).

    ``columns`` names what to read: the source check reads ``unit_id, uri, path`` only, because decoding every row's
    ``payload`` was most of its cost on containers with tens of thousands of rows (2026-11-16, task studio).
    """
    after = ""
    while True:
        rows = ws._query(f"SELECT {columns} FROM cs_occurrence WHERE container_id = $c AND unit_id > $after "
                         f"ORDER BY unit_id LIMIT {int(page)};", {"c": container_id, "after": after}) or []
        if rows:
            yield rows
        if len(rows) < page:
            return
        after = rows[-1]["unit_id"]


def _occurrences(ws, container_id: str) -> list[dict]:
    """Every stored occurrence row of one container (package members and container sources), paged."""
    return [row for rows in _occurrence_pages(ws, container_id) for row in rows]


def _identity(row: dict) -> str | None:
    """The scan identity saved with a candidate container (``payload.metadata.source_identity``)."""
    return ((row.get("payload") or {}).get("metadata") or {}).get("source_identity")


TAKEOUT_PROVIDER = "google_takeout"


def takeout_locked_files(ws, locations: SourceLocations, *, containers: list[dict] | None = None) -> set[str]:
    """Every file that belongs to a provisional Takeout, as its resolved local path: no other detector may read these.

    Matt, 2026-11-18 08:50-08:52 (docs/OWNER-RULES.md): "you don't run detectors inside of a takeout ... Don't extract
    shit out of my fucking takeouts." "Once it's provisionally detected as a takeout. It's locked from potential
    extraction of other. Services or other detectors. ... while it's provisionally a takeout. Nothing else scans it."
    A provisional Takeout is a stored candidate container whose provider is ``google_takeout``; the lock lifts when
    Matt decides it is not a Takeout (that candidate is then no longer stored as one).

    Inputs: an open SurrealWorkspace, the SourceLocations, and optionally the candidate container rows already read
    (``_candidate_containers``; read here when None). Output: the set of ``str(Resolved.local)`` of every stored
    occurrence of every Takeout candidate that resolves under the configured roots. Members are compared by where the
    file is now, not by their stored path, because two scans of different folders name the same file differently.
    Reads: occurrence rows (no payload) and one stat per distinct file. Writes nothing. Use it before any detector
    other than the Takeout detector reads files (the candidate rescan and the SMS folder proposal).
    Claude Code · Opus 5.5 · 2026-11-20 (task smsflow).
    """
    rows = _candidate_containers(ws, None) if containers is None else containers
    locked: set[str] = set()
    for row in rows:
        if (row.get("provider") or "") != TAKEOUT_PROVIDER:
            continue
        identity = _identity(row)
        for page in _occurrence_pages(ws, row["unit_id"], columns="unit_id, uri, path"):
            for occ in page:
                try:
                    hit = locations.resolve(path=occ.get("path") or "", uri=occ.get("uri"), source_identity=identity)
                except SourceUnresolved:
                    continue
                locked.add(str(hit.local))
    return locked


def check_candidate_sources(ws, locations: SourceLocations, *, container_ids: list[str] | None = None,
                            examples: int = 50, progress=None) -> dict:
    """Resolve every stored candidate source and report which are current, stale or missing. Fails loudly via ``ok``.

    Inputs: an open SurrealWorkspace, the SourceLocations, optional container IDs and an optional ``progress``
    callable that receives one line of text per container and every 20,000 rows (the CLI prints it to stderr).
    Output: ``{ok, containers, sources, distinct_sources, current, stale, unresolved, unresolved_examples,
    stale_examples, configuration}``; ``sources`` counts occurrence rows, ``distinct_sources`` the distinct
    (URI, path) pairs actually resolved; ``ok`` is False when any source does not resolve (the CLI exits 3: this is
    a check, the rescan never blocks). Streams the rows page by page and reads no payload; each distinct file is
    stat'ed once (``SourceLocations``). Read-only: database SELECTs and stats. Streaming, progress and the
    distinct count: Claude Code · Opus 5.5 · 2026-11-16 (task studio).
    """
    import time

    out = {"containers": 0, "sources": 0, "distinct_sources": 0, "current": 0, "stale": 0, "unresolved": 0,
           "unresolved_examples": [], "stale_examples": [], "configuration": locations.public()}
    containers = _candidate_containers(ws, container_ids)
    started = time.monotonic()
    for number, container in enumerate(containers, 1):
        out["containers"] += 1
        identity = _identity(container)
        seen: set[tuple] = set()
        counts = {"rows": 0, "current": 0, "stale": 0, "unresolved": 0}
        for rows in _occurrence_pages(ws, container["unit_id"], columns="unit_id, uri, path"):
            for row in rows:
                out["sources"] += 1
                counts["rows"] += 1
                pair = (row.get("uri"), row.get("path"))
                if pair not in seen:
                    seen.add(pair)
                    out["distinct_sources"] += 1
                try:
                    hit = locations.resolve(path=row.get("path") or "", uri=row.get("uri"), source_identity=identity)
                except SourceUnresolved as exc:
                    out["unresolved"] += 1
                    counts["unresolved"] += 1
                    if len(out["unresolved_examples"]) < examples:
                        out["unresolved_examples"].append({"container_id": container["unit_id"], "path": exc.path,
                                                           "stored_uri": exc.stored_uri, "tried": exc.tried})
                    continue
                if hit.stale:
                    out["stale"] += 1
                    counts["stale"] += 1
                    if len(out["stale_examples"]) < examples:
                        out["stale_examples"].append({"container_id": container["unit_id"], "path": row.get("path"),
                                                      "stored_uri": row.get("uri"), "current_uri": hit.uri})
                else:
                    out["current"] += 1
                    counts["current"] += 1
            if progress and counts["rows"] % 20000 < len(rows):
                progress(f"  {container['unit_id']}: {counts['rows']} rows so far")
        if progress:
            progress(f"[{number}/{len(containers)}] {container['unit_id']} ({container.get('provider')}): "
                     f"{counts['rows']} rows, {counts['current']} current, {counts['stale']} stale, "
                     f"{counts['unresolved']} unresolved; {time.monotonic() - started:.0f} s elapsed")
    out["ok"] = out["unresolved"] == 0
    return out


def unity_copies_finder(client=None):
    """The rescan's Unity lookup: every copy of a content in ``casevault.index.files``, by sha1 or md5.

    Built on the one search module's copies lookup (``GET /v1/search/copies`` through
    ``catalog.WorkbenchSearchClient``; base URL ``PLATFORM_API_URL``), so the kit opens no second Delta reader.
    Output: ``find(sha1=None, md5=None) -> [{"provider", "bucket", "key", "size", "sha1", "copy_quality",
    "quality_basis", "good_copy_sha1", "twin_of"}]``: the content's copies, known-bad ones included
    (``refind_in_unity`` drops them and names them in its reason), then its intact twin's copies marked ``twin_of``. Raises what the client raises (the rescan records it as the source's reason).
    Claude Code · Opus 5.5 · 2026-11-16 (task studio); copy quality 2026-11-24.
    """
    from .catalog import search_client

    client = client or search_client()
    answers: dict[tuple, list[dict]] = {}

    def find(sha1: str | None = None, md5: str | None = None) -> list[dict]:
        """Every recorded copy of one content, as provider/bucket/key/size rows; each hash is asked once per run."""
        if (sha1, md5) in answers:
            return answers[(sha1, md5)]
        rows = []
        answer = client.copies_answer(sha1=sha1, md5=md5, limit=200, include_bad=True)
        for item in [*(answer.get("items") or []), *((answer.get("intact_twin") or {}).get("items") or [])]:
            provider, _, rest = str(item.get("path") or "").partition(":")
            bucket, _, key = rest.partition("/")
            if provider and bucket and key:
                rows.append({"provider": provider, "bucket": bucket, "key": key, "size": item.get("size"),
                             "sha1": item.get("sha1"), **{k: item.get(k) for k in QUALITY_FIELDS},
                             "twin_of": item.get("twin_of")})
        answers[(sha1, md5)] = rows
        return rows

    return find


def stored_hashes(row: dict) -> dict:
    """The content hashes a stored candidate source carries (``payload.sha256`` and ``payload.metadata.sha1/md5``)."""
    payload = row.get("payload") or {}
    meta = payload.get("metadata") or {}
    return {k: v for k, v in (("sha1", meta.get("sha1") or payload.get("sha1")),
                              ("md5", meta.get("md5") or payload.get("md5")),
                              ("sha256", payload.get("sha256") or meta.get("sha256"))) if v}


def _under_roots(locations: SourceLocations, copies: list[dict], size, path: str) -> list[tuple[dict, tuple]]:
    """The copies whose B2 key sits under a configured root and exists there, at the stored size; with several, the
    ones with the stored file name (all of them when none has it)."""
    found = []
    for copy in copies:
        if copy.get("provider") not in (None, *accepted_storage_schemes()) or copy.get("bucket") != locations.bucket:
            continue
        if size is not None and copy.get("size") is not None and copy["size"] != size:
            continue
        hit = locations.local_for_key(copy["key"])
        if hit and locations._is_file(hit[1]):
            found.append((copy, hit))
    if len(found) > 1:
        name = path.rsplit("/", 1)[-1]
        found = [f for f in found if f[0]["key"].rsplit("/", 1)[-1] == name] or found
    return found


def _keys(copies: list[dict]) -> str:
    keys = [f"{c.get('provider') or 'b2'}:{c.get('bucket')}/{c.get('key')}" for c in copies[:5]]
    return ", ".join(keys) + (" ..." if len(copies) > 5 else "")


def refind_in_unity(locations: SourceLocations, finder, row: dict, path: str, policy=None) -> Resolved | str:
    """Look for a moved source in Unity by its stored hash and size; the Resolved location or the reason it failed.

    Inputs: the SourceLocations, the ``finder`` (``unity_copies_finder``), the stored occurrence row (hashes, size,
    URI), the member path and the copy-quality policy (default ``quality.copy_quality_policy()``, the registry). A
    copy counts when its size equals the stored size (when one is stored), its key sits under a configured root's
    prefix and that file exists. One copy wins; with several, the one with the same file name as the stored path
    wins; otherwise the reason names how many copies were found, because the copy beside its dependent folders is not
    known (nothing is guessed). Copies the policy excludes (scrambled, zero-filled, empty) are never chosen (Matt
    2026-11-24 16:05). When every copy is excluded and the content has an intact twin under a root (``twin_of`` rows,
    same name and size, different bytes), the twin is the one good copy: it is returned with basis
    ``unity_intact_twin``. Otherwise the reason names the quality and where the twin is, if anywhere. Read-only: one
    lookup and a stat per copy.
    """
    policy = policy or copy_quality_policy()
    hashes = stored_hashes(row)
    if not hashes.get("sha1") and not hashes.get("md5"):
        return "no stored sha1 or md5 to look up in Unity (the copies lookup takes sha1 or md5)"
    try:
        copies = finder(sha1=hashes.get("sha1"), md5=hashes.get("md5") if not hashes.get("sha1") else None)
    except Exception as exc:  # noqa: BLE001 - a failed lookup is this source's reason, never a failed rescan
        return f"Unity copies lookup failed: {exc}"
    size = (row.get("payload") or {}).get("size")
    twins = [c for c in copies if c.get("twin_of") and not policy.is_excluded(c.get("copy_quality"))]
    copies = [c for c in copies if not c.get("twin_of")]
    bad = [c for c in copies if policy.is_excluded(c.get("copy_quality"))]
    copies = [c for c in copies if not policy.is_excluded(c.get("copy_quality"))]
    basis = "unity_hash_and_size"
    if bad and not copies:
        first = bad[0]
        twin_sha1 = first.get("good_copy_sha1") or (twins[0].get("sha1") if twins else None)
        quality = (f"Unity has {len(bad)} cop{'y' if len(bad) == 1 else 'ies'} with this hash, all "
                   f"{first['copy_quality'].replace('_', '-')} ({first.get('quality_basis') or 'no basis recorded'})")
        if not twins:
            return quality + "; " + (f"intact twin sha1 {twin_sha1} is not in the index" if twin_sha1
                                     else "no intact copy is known")
        copies, basis = twins, "unity_intact_twin"
        found = _under_roots(locations, copies, size, path)
        if len(found) != 1:
            return (f"{quality}; intact twin sha1 {twin_sha1} at {_keys(twins)}, "
                    + ("none under a configured root" if not found else
                       f"{len(found)} under the roots, so which one sits beside its dependent files is not known"))
    else:
        found = _under_roots(locations, copies, size, path)
    if len(found) != 1:
        # The keys Unity knows go on the flag, so a file that exists elsewhere never reads as simply missing.
        keys = _keys(copies)
        return (f"Unity has {len(copies)} cop{'y' if len(copies) == 1 else 'ies'} with this hash; "
                + ("none under a configured root at the stored size" if not found else
                   f"{len(found)} under the roots, so which one sits beside its dependent files is not known")
                + (f" (copies: {keys})" if keys else ""))
    copy, (root_id, local, relative) = found[0]
    uri = f"{locations.scheme}://{locations.bucket}/{copy['key']}" if (row.get("uri") or "").startswith(
        tuple(f"{s}://" for s in accepted_storage_schemes())
    ) else locations._resolved(local).as_uri()
    return Resolved(root_id, relative, locations._resolved(local), uri, basis, True)


def _member_key(locations: SourceLocations, hit: Resolved) -> str | None:
    """The object-store key of a resolved member: from its locator URI, else its root's key prefix plus its path; None if unknown."""
    if hit.uri.startswith(tuple(f"{s}://" for s in accepted_storage_schemes())):
        return hit.uri.split("://", 1)[1].partition("#")[0].partition("/")[2] or None
    prefix = locations._key_prefix(hit.root_id)
    return None if prefix is None else prefix + hit.relative_path


def _exclude_bad_members(locations: SourceLocations, finder, quality, policy,
                         resolved: dict[str, Resolved]) -> tuple[int, set[str]]:
    """Swap each excluded member for its intact twin under a root, or drop it; returns (swapped, dropped paths).

    Changes ``resolved`` in place. Raises when the quality lookup fails.
    """
    from .quality import excluded_by_key

    policy = policy or copy_quality_policy()
    keys = {path: key for path, hit in resolved.items() if (key := _member_key(locations, hit))}
    bad = excluded_by_key(keys.values(), quality, policy)
    swapped, dropped = 0, set()
    for path, key in keys.items():
        row = bad.get(key)
        if row is None:
            continue
        twin = row.get("good_copy_sha1")
        found = []
        if twin and finder is not None:
            try:
                copies = [c for c in finder(sha1=twin) if not c.get("twin_of")
                          and not policy.is_excluded(c.get("copy_quality"))]
            except Exception:  # noqa: BLE001 - no twin found is the same as no twin: the bad copy is dropped
                copies = []
            found = _under_roots(locations, copies, resolved[path].local.stat().st_size, path)
        if len(found) == 1:
            copy, (root_id, local, relative) = found[0]
            uri = (f"{locations.scheme}://{locations.bucket}/{copy['key']}" if resolved[path].uri.startswith(
                   tuple(f"{s}://" for s in accepted_storage_schemes()))
                   else locations._resolved(local).as_uri())
            resolved[path] = Resolved(root_id, relative, locations._resolved(local), uri, "unity_intact_twin", True)
            swapped += 1
        else:
            del resolved[path]
            dropped.add(path)
    return swapped, dropped


def _adopted(ws, container_id: str) -> bool:
    """True when any adopted package document names this candidate container (``package.candidate_container_id``).

    Adoption copies the candidate into the ``package`` document table; a store without that table answers False.
    """
    try:
        return bool(ws._query("SELECT VALUE id FROM package WHERE candidate_container_id = $c LIMIT 1;",
                              {"c": container_id}))
    except Exception:  # noqa: BLE001 - no document tables yet means nothing was adopted
        return False


def _container_from_payload(payload: dict):
    """Rebuild a Container dataclass from its saved payload (evidence rows back to Evidence)."""
    from .models import Container, Evidence

    data = dict(payload)
    # The store drops null fields, so a saved container may lack account_id (None when it was saved).
    data.setdefault("account_id", None)
    data["evidence"] = [Evidence(**e) if isinstance(e, dict) else e for e in data.get("evidence") or []]
    return Container(**{k: v for k, v in data.items() if k in Container.__dataclass_fields__})


def rescan_candidates(ws, locations: SourceLocations, *, apply: bool, container_ids: list[str] | None = None,
                      examples: int = 50, finder=None, progress=None, quality=None, policy=None) -> dict:
    """Re-run today's detectors on stored candidate containers over their sources' current locations; never blocks.

    Inputs: an open SurrealWorkspace, the SourceLocations, optional container IDs, ``apply``, the Unity ``finder``
    (``unity_copies_finder``; None skips the Unity lookup) and an optional ``progress`` callable (one line per
    container). For each candidate container: skip it when its provider is not in ``RESCANNED_PROVIDERS`` or any of
    its packages was adopted (a ``package_revision`` or a ``package`` document naming it); carry the
    ``ROUTE_FINDINGS`` over; resolve every member through the root configuration, then, for a member that does not
    resolve, through Unity by its stored hash and size (``refind_in_unity``). A member still not found is a **flag,
    never a block** (Matt 2026-11-16 11:18: "Blocked from what? They should just be candidates anyways, flags in a
    DB"): the detectors run over the members that were found, and each unresolved member stays a source of its
    candidate container with ``source_state`` ``unresolved``, ``source_reason``, ``last_known_path`` and
    ``last_known_uri`` in its row's metadata, plus one ``source_unresolved`` finding listing them; the container's
    metadata carries ``source_state`` (``unresolved_sources`` count). Output: per-container rows and totals: packages
    before and after, stale, re-found and unresolved sources, triage selections that would be lost (package IDs the
    new detector no longer produces), and pending proposals that mention an old package ID. Side effects: none unless
    ``apply``; with ``apply`` each container's candidate rows are replaced through ``SurrealWorkspace.save_report``
    (same container ID, same source label). Never writes a source file. Never-blocks, Unity re-find and flags:
    Claude Code · Opus 5.5 · 2026-11-16 (task studio).

    A provisional Takeout is only ever re-detected by the Takeout detector (``redetect`` runs
    ``detector_for(container.provider)``; the AI-chat sniff runs only for ``generic``). Any other candidate container
    with a member that is also a file of a stored Takeout candidate (``takeout_locked_files``; candidates saved before
    grouping claimed Takeouts first, 1598f562b) is left as it is, status ``skipped_takeout_locked``: no detector reads
    its files and nothing is written (Matt 2026-11-18 08:52, "while it's provisionally a takeout. Nothing else scans
    it."). ``apply`` has no default: a caller says whether it writes. Claude Code · Opus 5.5 · 2026-11-20 (smsflow).
    ``quality`` (``WorkbenchSearchClient.quality``; None skips it) keeps bad copies out (Matt 2026-11-24 16:05): a
    member Unity marks excluded by the copy-quality policy (``policy``, default the registry) is replaced by its intact
    twin when one sits under a root, else dropped from the container; counts in ``excluded_bad_copies`` and
    ``replaced_by_intact_twin``. A failed quality lookup leaves that container as it is
    (``skipped_quality_lookup_failed``). Claude Code · Opus 5.5 · 2026-11-24.
    """
    import dataclasses

    from .engine import redetect
    from .models import DiscoveryReport, InventoryRow
    from .reader import SourceReader
    from .reassembly import CatalogStorage

    proposals = ws._query("SELECT * FROM cs_proposal LIMIT 5000;") or []
    pending = [p for p in proposals if (p.get("state") or p.get("status")) == "pending"]
    totals = {"containers": 0, "rescanned": 0, "with_unresolved_sources": 0, "skipped_adopted": 0,
              "skipped_detector_unchanged": 0, "skipped_takeout_locked": 0, "packages_before": 0, "packages_after": 0,
              "sources": 0, "stale_sources": 0, "refound_in_unity": 0, "unresolved_sources": 0, "selections_lost": 0,
              "pending_proposals_affected": 0, "excluded_bad_copies": 0, "replaced_by_intact_twin": 0,
              "skipped_quality_lookup_failed": 0}
    rows_out: list[dict] = []
    affected_proposals: set[str] = set()
    every = _candidate_containers(ws, None)
    containers = [r for r in every if not container_ids or r["unit_id"] in container_ids]
    locked: set[str] | None = None  # read once, when the first non-Takeout container needs it
    for number, container_row in enumerate(containers, 1):
        cid = container_row["unit_id"]
        totals["containers"] += 1
        old_packages = ws._query("SELECT unit_id, selection, package_revision FROM cs_package WHERE container_id = $c;",
                                 {"c": cid}) or []
        row: dict[str, Any] = {"container_id": cid, "provider": container_row.get("provider"),
                               "source_label": container_row.get("source_label"), "packages_before": len(old_packages)}
        totals["packages_before"] += len(old_packages)
        if (container_row.get("provider") or "") not in RESCANNED_PROVIDERS:
            row["status"] = "skipped_detector_unchanged"
            totals["skipped_detector_unchanged"] += 1
            rows_out.append(row)
            continue
        if any((p.get("package_revision") or 0) > 0 for p in old_packages) or _adopted(ws, cid):
            # Committed membership keys its entries on the candidate's member URIs; never rewrite them.
            row["status"] = "skipped_adopted"
            totals["skipped_adopted"] += 1
            rows_out.append(row)
            continue
        container = _container_from_payload(container_row.get("payload") or {})
        identity = _identity(container_row)
        stored: dict[str, dict] = {}
        for occ in _occurrences(ws, cid):
            # The container-source row carries the catalog metadata (hashes); prefer it over a package-member row.
            key = occ.get("path") or ""
            if key not in stored or occ.get("role") == "container_source":
                stored[key] = occ
        resolved: dict[str, Resolved] = {}
        flags: list[dict] = []
        refound = 0
        for path in container.members:
            hint = stored.get(path) or {}
            try:
                resolved[path] = locations.resolve(path=path, uri=hint.get("uri"), source_identity=identity)
                continue
            except SourceUnresolved as exc:
                tried = exc.tried
            outcome = refind_in_unity(locations, finder, hint, path) if finder is not None else \
                "not found under the configured roots (Unity lookup not run)"
            if finder is not None and progress and (refound + len(flags) + 1) % 50 == 0:
                progress(f"  {cid}: {refound + len(flags) + 1} Unity lookups so far")
            if isinstance(outcome, Resolved):
                resolved[path] = outcome
                refound += 1
                continue
            flags.append({"path": path, "source_state": "unresolved",
                          "source_reason": f"not found under the configured roots; {outcome}",
                          "last_known_path": path, "last_known_uri": hint.get("uri"), "tried": tried})
        if container.provider != TAKEOUT_PROVIDER:
            if locked is None:
                locked = takeout_locked_files(ws, locations, containers=every)
            inside = sorted(p for p, hit in resolved.items() if str(hit.local) in locked)
            if inside:
                # A provisional Takeout is locked from every other detector (Matt 2026-11-18 08:52): no detector reads
                # these files and the candidate is left as it is.
                row.update(status="skipped_takeout_locked", takeout_locked_sources=len(inside),
                           takeout_locked_examples=inside[:examples])
                totals["skipped_takeout_locked"] += 1
                rows_out.append(row)
                continue
        if quality is not None and resolved:
            # Matt 2026-11-24 16:05: a scrambled, zero-filled or empty copy never stays in a candidate. Its intact twin
            # takes its place when one sits under a root; otherwise it is dropped from the container (counted only).
            try:
                swapped, dropped = _exclude_bad_members(locations, finder, quality, policy, resolved)
            except Exception as exc:  # noqa: BLE001 - never rescan half-checked; this container is left as it is
                row.update(status="skipped_quality_lookup_failed", reason=f"Unity quality lookup failed: {exc}")
                totals["skipped_quality_lookup_failed"] += 1
                rows_out.append(row)
                continue
            container.members = [p for p in container.members if p not in dropped]
            row.update(excluded_bad_copies=len(dropped), replaced_by_intact_twin=swapped)
            totals["excluded_bad_copies"] += len(dropped)
            totals["replaced_by_intact_twin"] += swapped
            if dropped:
                container.metadata["excluded_bad_copies"] = len(dropped)
            else:
                container.metadata.pop("excluded_bad_copies", None)
        stale = sum(1 for r in resolved.values() if r.stale)
        totals["sources"] += len(container.members)
        totals["stale_sources"] += stale
        totals["refound_in_unity"] += refound
        totals["unresolved_sources"] += len(flags)
        row.update(sources=len(container.members), stale_sources=stale, refound_in_unity=refound,
                   unresolved_sources=len(flags), unresolved_examples=flags[:examples])
        if flags:
            totals["with_unresolved_sources"] += 1
            container.metadata["source_state"] = "unresolved" if not resolved else "partially_unresolved"
            container.metadata["unresolved_sources"] = len(flags)
        else:
            container.metadata.pop("source_state", None)
            container.metadata.pop("unresolved_sources", None)
        inventory = []
        for path, hit in sorted(resolved.items()):
            meta = dict(((stored.get(path) or {}).get("payload") or {}).get("metadata") or {})
            # A carried catalog key must follow the current location too, or the old prefix survives the rescan.
            meta.pop("key", None)
            for stale_flag in ("source_state", "source_reason", "last_known_path", "last_known_uri"):
                meta.pop(stale_flag, None)
            if hit.uri.startswith("b2://"):
                meta["bucket"], _, meta["key"] = hit.uri[len("b2://"):].partition("#")[0].partition("/")
            meta.update(resolved_from=hit.basis, root_id=hit.root_id, relative_path=hit.relative_path)
            version = ((stored.get(path) or {}).get("payload") or {}).get("version_id")
            inventory.append(InventoryRow(uri=hit.uri, path=path, size=hit.local.stat().st_size,
                                          version_id=None if hit.stale else version, metadata=meta))
        for flag in flags:
            hint = stored.get(flag["path"]) or {}
            meta = dict((hint.get("payload") or {}).get("metadata") or {})
            meta.update({k: flag[k] for k in ("source_state", "source_reason", "last_known_path", "last_known_uri")})
            inventory.append(InventoryRow(uri=hint.get("uri") or flag["path"], path=flag["path"],
                                          size=(hint.get("payload") or {}).get("size"), version_id=None,
                                          metadata=meta))
        # The detectors read only the members that were found; the unresolved ones stay sources of the container.
        found = dataclasses.replace(container, members=[p for p in container.members if p in resolved])
        storage = CatalogStorage([i for i in inventory if i.path in resolved],
                                 lambda rel: open(resolved[rel].local, "rb"), identity=identity or cid)
        packages, issues = (redetect(found, SourceReader(storage), sniff_ai_chats=container.provider == "generic")
                            if found.members else ([], []))
        report = DiscoveryReport(containers=[container], packages=packages, inventory=inventory,
                                 source_observations=len(inventory), status="rescan_proposal",
                                 unresolved=[{**i, "container_id": cid} for i in issues])
        if flags:
            report.unresolved.append({"code": "source_unresolved", "container_id": cid, "count": len(flags),
                                      "sources": [{k: f[k] for k in ("path", "source_reason", "last_known_uri")}
                                                  for f in flags],
                                      "detail": "These files were not found under the configured roots or in Unity "
                                                "by hash and size. They stay sources of this candidate, flagged; "
                                                "nothing was held back or moved."})
        carried = [f["payload"] for f in ws._query("SELECT payload FROM cs_finding WHERE container_id = $c;",
                                                   {"c": cid}) or []
                   if (f.get("payload") or {}).get("code") in ROUTE_FINDINGS]
        report.unresolved.extend(carried)
        row["route_findings_carried"] = len(carried)
        for p in packages:
            report.relationships.extend(p.relationships)
        new_ids = {p.id for p in packages}
        lost = [p["unit_id"] for p in old_packages
                if (p.get("selection") or "pending") != "pending" and p["unit_id"] not in new_ids]
        old_ids = {p["unit_id"] for p in old_packages}
        mentioned = [p.get("unit_id") for p in pending
                     if any(pid in json.dumps(p, default=str) for pid in old_ids)]
        affected_proposals.update(x for x in mentioned if x)
        row.update(status="rescanned" if apply else "would_rescan", packages_after=len(packages),
                   package_ids_changed=sorted(old_ids - new_ids)[:examples], selections_lost=lost[:examples],
                   pending_proposals=sorted(x for x in mentioned if x)[:examples])
        totals["packages_after"] += len(packages)
        totals["selections_lost"] += len(lost)
        if apply:
            row["saved"] = ws.save_report(report, source_label=container_row.get("source_label") or "rescan")["saved"]
            totals["rescanned"] += 1
        rows_out.append(row)
        if progress:
            progress(f"[{number}/{len(containers)}] {cid} ({row['provider']}): {row['status']}, "
                     f"{row['packages_before']} -> {len(packages)} packages, {stale} stale, {refound} re-found in "
                     f"Unity, {len(flags)} unresolved (flagged)")
    totals["pending_proposals_affected"] = len(affected_proposals)
    return {"applied": apply, "totals": totals, "containers": rows_out, "configuration": locations.public(),
            "source_files_modified": False}
