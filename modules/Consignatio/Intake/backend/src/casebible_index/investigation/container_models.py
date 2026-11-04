"""Name containers, packages, roots and manifest objects (ADR-0101) without touching a store.

Inputs: a configured source root and owner-selected paths. Outputs: validated identities,
bounded request bodies and the exact B2 key of every manifest. Effects: none; nothing here
reads or writes a bucket, so each rule is testable on its own.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass
from pathlib import PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .synapse import MAX_PAYLOAD_BYTES
from .unit_catalog import SCOPE

ROOTS_ENV = "SOURCE_ROOTS_JSON"
# The same owner-declared default root the Workbench BFF uses (workbench app/types/source_roots.py),
# so an unset SOURCE_ROOTS_JSON means the same root on both sides.
DEFAULT_ROOTS = ({"id": "b2-vault", "label": "B2 / salem-data", "url": "b2://salem-data/"},)
# Archive formats the inventory step can read; others are still marked, with the gap recorded.
INVENTORY_SUFFIXES = (".zip", ".tar.gz", ".tgz", ".tar")
ARCHIVE_SUFFIXES = (*INVENTORY_SUFFIXES, ".7z", ".rar", ".gz", ".bz2", ".xz")
MANIFEST_SUFFIX = ".propria.json"
MAX_PACKAGE_BODY_BYTES = MAX_PAYLOAD_BYTES  # the Temporal payload limit, the one real bound
_SCHEME = re.compile(r"^[a-z][a-z0-9]{0,15}$")


@dataclass(frozen=True)
class ContainerRoot:
    """One configured selectable root: ``<scheme>://<bucket>/<prefix/>``.

    Inputs: SOURCE_ROOTS_JSON entry. Output: coordinates that confine every key. Effects: none;
    browser-relative paths never leave ``prefix``.
    """

    root_id: str
    label: str
    scheme: str
    bucket: str
    prefix: str

    def key(self, relative: str) -> str:
        """Return the bucket key for a root-relative path."""
        return self.prefix + relative

    def uri(self, relative: str) -> str:
        """Return the source locator for a root-relative path."""
        return f"{self.scheme}://{self.bucket}/{self.prefix}{relative}"


def configured_roots(raw: str | None = None) -> dict[str, ContainerRoot]:
    """Read the selectable roots (B2 only) from SOURCE_ROOTS_JSON or the owner default.

    Inputs: optional raw JSON, else the environment. Output: roots by id. Effects: environment
    read only; a malformed entry raises ValueError. Only ``b2`` roots are selectable because
    containers are written to and versioned in B2; the retired R2 roots are never offered.
    """
    text = os.environ.get(ROOTS_ENV, "") if raw is None else raw
    entries = json.loads(text) if text.strip() else list(DEFAULT_ROOTS)
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"{ROOTS_ENV} must be a non-empty JSON array")
    roots: dict[str, ContainerRoot] = {}
    for entry in entries:
        root_id, label, url = (str(entry.get(k, "")).strip() for k in ("id", "label", "url"))
        scheme, separator, rest = url.partition("://")
        bucket, _, prefix = rest.partition("/")
        if not root_id or not label or not separator or not bucket or root_id in roots:
            raise ValueError("every source root needs a unique id, a label and a url")
        if not _SCHEME.fullmatch(scheme) or "@" in bucket or "?" in url or "#" in url:
            raise ValueError(f"source root {root_id} has an invalid url")
        segments = prefix.split("/")
        if prefix and (not prefix.endswith("/") or ".." in segments or "." in segments):
            raise ValueError(f"source root {root_id} prefix must end in / and hold no dot segments")
        if scheme == "b2":
            roots[root_id] = ContainerRoot(root_id, label, scheme, bucket, prefix)
    return roots


def clean_path(path: str, *, allow_empty: bool = False) -> str:
    """Validate a root-relative path and drop one trailing slash.

    Inputs: owner-supplied path. Output: normalized relative path. Effects: none; raises
    ValueError for escapes, absolute paths, backslashes and control characters.
    """
    text = path.strip()
    if not text:
        if allow_empty:
            return ""
        raise ValueError("path is required")
    trimmed = text.rstrip("/")
    parts = trimmed.split("/")
    if (
        len(text) > 1024
        or text.startswith("/")
        or "\\" in text
        or any(part in {"", ".", ".."} for part in parts)
        or any(ord(character) < 32 for character in text)
    ):
        raise ValueError("path must stay inside the selected root")
    return trimmed


def archive_suffix(path: str) -> str | None:
    """Return the archive suffix of a path (``.tar.gz`` before ``.gz``) or None for a folder
    name."""
    lowered = path.lower()
    return next((s for s in ARCHIVE_SUFFIXES if lowered.endswith(s)), None)


def container_base(path: str) -> str:
    """Return a container's name base: the path with any archive suffix removed.

    Inputs: selected folder or archive path. Output: ``<name>`` so ``Export.zip`` and ``Export/``
    are one container. Effects: none.
    """
    suffix = archive_suffix(path)
    return path[: -len(suffix)] if suffix else path


def container_uuid(matter: str, root_id: str, base: str) -> str:
    """Derive the stable container ID for one matter, root and name base.

    Inputs: trusted matter, root ID and base. Output: UUIDv5. Effects: none; selecting the same
    export again (folder or archive), by any signed-in subject, addresses the same container,
    which is a refresh. The subject is marking attribution only, never identity (Codex P2, PR 49).
    Containers marked before this carry a subject-derived ID; ``create_container`` reuses the
    stored ID of a container at the same base, so they stay one container.
    """
    seed = json.dumps([SCOPE, "container", matter, root_id, base], separators=(",", ":"))
    return str(uuid.uuid5(uuid.NAMESPACE_OID, seed))


def package_uuid(subject: str, matter: str, container_id: str, request_key: str) -> str:
    """Derive the package (unit) ID for a request key inside one container.

    Inputs: trusted actor/matter, container ID, request key. Output: UUIDv5 used as the unit ID.
    Effects: none; the same request key returns the same package.
    """
    seed = json.dumps(
        [SCOPE, "package", subject, matter, container_id, request_key], separators=(",", ":")
    )
    return str(uuid.uuid5(uuid.NAMESPACE_OID, seed))


def slug(name: str) -> str:
    """Make a name safe for an object key: letters, digits, dot, dash, underscore."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name.strip()).strip("-.")
    return cleaned[:96] or "package"


@dataclass(frozen=True)
class ManifestKeys:
    """Root-relative object keys for one container's manifests (ADR-0101 section 4)."""

    container: str
    package_dir: str

    def package(self, package_name: str) -> str:
        """Return the key of a package manifest inside ``<name>.packages/``."""
        return f"{self.package_dir}{slug(package_name)}{MANIFEST_SUFFIX}"


def manifest_keys(base: str) -> ManifestKeys:
    """Name the manifests that sit next to a container.

    Inputs: container base such as ``a/Export``. Output: ``a/Export.propria.json`` and the
    ``a/Export.packages/`` directory. Effects: none; this is the only place the names are built.
    """
    return ManifestKeys(base + MANIFEST_SUFFIX, base + ".packages/")


def is_manifest_key(relative: str) -> bool:
    """Whether a root-relative key is one Propria may write: ``*.propria.json`` and nothing else."""
    name = PurePosixPath(relative).name
    return (
        name.endswith(MANIFEST_SUFFIX) and len(name) > len(MANIFEST_SUFFIX) and ".." not in relative
    )


class CreateContainerBody(BaseModel):
    """Validate a mark-container request: a folder or archive inside a root.

    Inputs: root ID, path, optional label, request key. Output: validated body. Effects: none.
    """

    model_config = ConfigDict(extra="forbid")
    root: str = Field(min_length=1, max_length=128)
    path: str = Field(min_length=1, max_length=1024)
    label: str | None = Field(default=None, max_length=256)
    request_key: str = Field(min_length=1, max_length=256)

    @field_validator("path")
    @classmethod
    def relative(cls, value: str) -> str:
        """Reject paths that leave the root."""
        return clean_path(value)


class PackageMember(BaseModel):
    """One container member, or a folder prefix (trailing ``/``) that selects everything below
    it."""

    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=1024)


class CreatePackageBody(BaseModel):
    """Validate a mark-package request.

    Inputs: name, member selectors, request key. Output: validated body. Effects: none. A selector
    ending in ``/`` selects every container member beneath that folder, so a large package needs
    only a small body (the member list is paged server-side, never sent whole).
    """

    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=256)
    members: list[PackageMember] = Field(min_length=1)
    request_key: str = Field(min_length=1, max_length=256)

    @field_validator("name")
    @classmethod
    def printable(cls, value: str) -> str:
        """Require a visible name."""
        if not value.strip() or any(ord(character) < 32 for character in value):
            raise ValueError("package name must be printable text")
        return value.strip()
