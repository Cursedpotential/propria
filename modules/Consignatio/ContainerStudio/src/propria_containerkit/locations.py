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

When files move again, only that configuration changes. ``check_candidate_sources`` fails loudly (a non-zero CLI exit)
when a candidate's source does not resolve to a present file, and ``rescan_candidates`` re-runs today's detectors on
each stored candidate container over the resolved files and rewrites its candidate rows with current locations. The
rescan is a dry run unless ``apply`` is set. It never touches a created (working) container, an adopted package or
a source file. Detectors follow the HARD RULE (``docs/OWNER-RULES.md``): they only detect; packages stay whole.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

DEFAULT_BUCKET = "salem-data"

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
    """Resolve candidate sources against the configured roots. Read-only: it only stats files under those roots."""

    roots: Mapping[str, Path]
    prefixes: Mapping[str, str] = field(default_factory=dict)
    mount_aliases: Mapping[str, str] = field(default_factory=dict)
    retired_prefixes: Mapping[str, str] = field(default_factory=dict)
    bucket: str = DEFAULT_BUCKET

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> "SourceLocations":
        """Build from the four settings in the module docstring; raises ValueError naming a malformed setting."""
        from .api import configured_roots, superindex_prefixes
        from .preview import mount_aliases

        env = environ if environ is not None else os.environ
        return cls(roots=configured_roots(env), prefixes=superindex_prefixes(env), mount_aliases=mount_aliases(env),
                   retired_prefixes=retired_key_prefixes(env),
                   bucket=env.get("CS_SOURCE_BUCKET") or DEFAULT_BUCKET)

    def public(self) -> dict:
        """The configuration in force (root folders, prefixes, aliases), for a report. Holds no secret."""
        return {"roots": {k: str(v) for k, v in sorted(self.roots.items())}, "prefixes": dict(self.prefixes),
                "mount_aliases": dict(self.mount_aliases), "retired_prefixes": dict(self.retired_prefixes),
                "bucket": self.bucket}

    # -- the pieces --------------------------------------------------------------------------------------------
    def _inside(self, path: Path) -> tuple[str, Path] | None:
        """The (root ID, root folder) that holds ``path``, deepest root first; None when no root holds it."""
        resolved = path.resolve()
        for root_id, base in sorted(self.roots.items(), key=lambda kv: len(str(kv[1])), reverse=True):
            if resolved == base or resolved.is_relative_to(base):
                return root_id, base
        return None

    def _key_prefix(self, root_id: str) -> str | None:
        """The current B2 key prefix of a root (or of its expanded child root), or None."""
        from .api import superindex_prefix

        return superindex_prefix(root_id, self.roots, self.prefixes)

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

    def _from_uri(self, uri: str | None) -> tuple[str, Path, str] | None:
        """(root ID, local file, relative path) from a stored ``file://`` or ``b2://`` URI, through aliases and prefixes."""
        if not uri:
            return None
        from .preview import aliased, prefix_base

        parsed = urlparse(uri)
        if parsed.scheme == "file":
            local = Path(url2pathname(aliased(parsed.path, self.mount_aliases)))
            hit = self._inside(local)
            return (hit[0], local, local.resolve().relative_to(hit[1]).as_posix()) if hit else None
        if parsed.scheme in ("b2", "s3"):
            key = current_key(unquote(parsed.path).lstrip("/"), self.retired_prefixes)
            for root_id, prefix in sorted(self.prefixes.items(), key=lambda kv: len(kv[1]), reverse=True):
                base = prefix_base(self.roots, root_id) if key.startswith(prefix) else None
                if base is not None:
                    rel = key[len(prefix):]
                    return root_id, base.joinpath(*rel.split("/")), rel
        return None

    def _uri_for(self, root_id: str, relative: str, local: Path, scheme: str) -> str:
        """The current URI in the stored URI's scheme: ``b2://bucket/<current prefix><path>`` or the local file URI."""
        if scheme in ("b2", "s3"):
            prefix = self._key_prefix(root_id)
            if prefix is not None:
                return f"b2://{self.bucket}/{prefix}{relative}"
        return local.as_uri()

    # -- the contract ------------------------------------------------------------------------------------------
    def resolve(self, *, path: str, uri: str | None = None, source_identity: str | None = None) -> Resolved:
        """Return where one candidate source is now; raise SourceUnresolved when it is nowhere the roots allow.

        Inputs: the member ``path`` (relative to its scan), the stored ``uri`` (a hint) and the container's
        ``source_identity``. Tries the identity first (root + path, independent of any prefix), then the stored URI
        through the mount aliases and retired key prefixes. A location counts only when the file exists under an
        authorized root. Output: Resolved with ``stale`` True when the current URI differs from the stored one.
        Reads: one ``stat`` per try. Writes nothing.
        """
        scheme = urlparse(uri or "").scheme or "file"
        tried: list[str] = []
        for basis, hit in (("scan_root_and_path", self._from_identity(source_identity, path)),
                           ("stored_uri_through_config", self._from_uri(uri))):
            if hit is None:
                continue
            root_id, local, relative = hit
            tried.append(str(local))
            inside = self._inside(local)
            if inside is None or not local.is_file():
                continue
            current = self._uri_for(root_id, relative, local, scheme)
            return Resolved(root_id, relative, local.resolve(), current, basis, current != uri)
        raise SourceUnresolved(path, uri, tried)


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


def _occurrences(ws, container_id: str) -> list[dict]:
    """Every stored occurrence row of one container (package members and container sources), paged."""
    rows: list[dict] = []
    after = ""
    while True:
        page = ws._query("SELECT unit_id, package_id, uri, path, role, payload FROM cs_occurrence WHERE container_id = $c "
                         "AND unit_id > $after ORDER BY unit_id LIMIT 5000;", {"c": container_id, "after": after}) or []
        rows += page
        if len(page) < 5000:
            return rows
        after = page[-1]["unit_id"]


def _identity(row: dict) -> str | None:
    """The scan identity saved with a candidate container (``payload.metadata.source_identity``)."""
    return ((row.get("payload") or {}).get("metadata") or {}).get("source_identity")


def check_candidate_sources(ws, locations: SourceLocations, *, container_ids: list[str] | None = None,
                            examples: int = 50) -> dict:
    """Resolve every stored candidate source and report which are current, stale or missing. Fails loudly via ``ok``.

    Inputs: an open SurrealWorkspace, the SourceLocations and optional container IDs. Output: ``{ok, containers,
    sources, current, stale, unresolved, unresolved_examples, stale_examples, configuration}``; ``ok`` is False when
    any source does not resolve (the CLI exits 3). Read-only: database SELECTs and one ``stat`` per source.
    """
    out = {"containers": 0, "sources": 0, "current": 0, "stale": 0, "unresolved": 0,
           "unresolved_examples": [], "stale_examples": [], "configuration": locations.public()}
    for container in _candidate_containers(ws, container_ids):
        out["containers"] += 1
        identity = _identity(container)
        for row in _occurrences(ws, container["unit_id"]):
            out["sources"] += 1
            try:
                hit = locations.resolve(path=row.get("path") or "", uri=row.get("uri"), source_identity=identity)
            except SourceUnresolved as exc:
                out["unresolved"] += 1
                if len(out["unresolved_examples"]) < examples:
                    out["unresolved_examples"].append({"container_id": container["unit_id"], "path": exc.path,
                                                       "stored_uri": exc.stored_uri, "tried": exc.tried})
                continue
            if hit.stale:
                out["stale"] += 1
                if len(out["stale_examples"]) < examples:
                    out["stale_examples"].append({"container_id": container["unit_id"], "path": row.get("path"),
                                                  "stored_uri": row.get("uri"), "current_uri": hit.uri})
            else:
                out["current"] += 1
    out["ok"] = out["unresolved"] == 0
    return out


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


def rescan_candidates(ws, locations: SourceLocations, *, container_ids: list[str] | None = None,
                      apply: bool = False, examples: int = 50) -> dict:
    """Re-run today's detectors on stored candidate containers over their sources' current locations.

    Inputs: an open SurrealWorkspace, the SourceLocations, optional container IDs and ``apply``. For each candidate
    container: skip it when its provider is not in ``RESCANNED_PROVIDERS`` or any of its packages was adopted (a
    ``package_revision`` or a ``package`` document naming it); carry the ``ROUTE_FINDINGS`` over; resolve every member;
    when any member does not resolve, block that container (its old rows stay) and list the misses; otherwise run
    ``engine.redetect`` over a read-only CatalogStorage of the resolved files. Output: per-container rows and totals:
    packages before and after, stale and unresolved sources, triage selections that would be lost (package IDs that
    the new detector no longer produces), and pending proposals that mention an old package ID. Side effects: none
    unless ``apply``; with ``apply`` each unblocked container's candidate rows are replaced through
    ``SurrealWorkspace.save_report`` (same container ID, same source label). Never writes a source file.
    """
    from .engine import redetect
    from .models import DiscoveryReport, InventoryRow
    from .reader import SourceReader
    from .reassembly import CatalogStorage

    proposals = ws._query("SELECT * FROM cs_proposal LIMIT 5000;") or []
    pending = [p for p in proposals if (p.get("state") or p.get("status")) == "pending"]
    totals = {"containers": 0, "rescanned": 0, "blocked_unresolved": 0, "skipped_adopted": 0,
              "skipped_detector_unchanged": 0, "packages_before": 0,
              "packages_after": 0, "sources": 0, "stale_sources": 0, "unresolved_sources": 0, "selections_lost": 0,
              "pending_proposals_affected": 0}
    rows_out: list[dict] = []
    affected_proposals: set[str] = set()
    for container_row in _candidate_containers(ws, container_ids):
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
            stored.setdefault(occ.get("path") or "", occ)
        resolved, missing = {}, []
        for path in container.members:
            hint = stored.get(path) or {}
            try:
                resolved[path] = locations.resolve(path=path, uri=hint.get("uri"), source_identity=identity)
            except SourceUnresolved as exc:
                missing.append({"path": path, "stored_uri": exc.stored_uri, "tried": exc.tried})
        stale = sum(1 for r in resolved.values() if r.stale)
        totals["sources"] += len(container.members)
        totals["stale_sources"] += stale
        totals["unresolved_sources"] += len(missing)
        row.update(sources=len(container.members), stale_sources=stale, unresolved_sources=len(missing))
        if missing:
            row.update(status="blocked_unresolved", unresolved_examples=missing[:examples])
            totals["blocked_unresolved"] += 1
            rows_out.append(row)
            continue
        inventory = []
        for path, hit in sorted(resolved.items()):
            meta = dict(((stored.get(path) or {}).get("payload") or {}).get("metadata") or {})
            # A carried catalog key must follow the current location too, or the old prefix survives the rescan.
            meta.pop("key", None)
            if hit.uri.startswith("b2://"):
                meta["bucket"], _, meta["key"] = hit.uri[len("b2://"):].partition("/")
            meta.update(resolved_from=hit.basis, root_id=hit.root_id, relative_path=hit.relative_path)
            version = ((stored.get(path) or {}).get("payload") or {}).get("version_id")
            inventory.append(InventoryRow(uri=hit.uri, path=path, size=hit.local.stat().st_size,
                                          version_id=None if hit.stale else version, metadata=meta))
        storage = CatalogStorage(inventory, lambda rel: open(resolved[rel].local, "rb"), identity=identity or cid)
        packages, issues = redetect(container, SourceReader(storage),
                                    sniff_ai_chats=container.provider == "generic")
        report = DiscoveryReport(containers=[container], packages=packages, inventory=inventory,
                                 source_observations=len(inventory), status="rescan_proposal",
                                 unresolved=[{**i, "container_id": cid} for i in issues])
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
    totals["pending_proposals_affected"] = len(affected_proposals)
    return {"applied": apply, "totals": totals, "containers": rows_out, "configuration": locations.public(),
            "source_files_modified": False}
