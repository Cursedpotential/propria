"""Register a container's volume in Unity Catalog: one EXTERNAL volume per container, at its B2 home.

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-09_

Owner ruling (2026-11-09 15:06): the volume for container ``ctr_x`` sits at
``s3://salem-data/consignatio/casevault/containers/ctr_x/`` and is registered in Unity at that exact path
(Unity calls that an EXTERNAL volume), named for the container, in ``casevault.containers``. Unity's own
managed placement (``__unitystorage``) is not used. Unity 0.7.0 accepts a volume at ``containers/<ctr_id>/`` and
rejects one at ``containers/`` itself (checked live 2026-11-09 17:30).

This is a thin client for Unity's REST API (``/volumes``); it holds no state and creates no catalog or schema.
The host builds it from settings with :func:`from_environment`; the kit stays free of Platform API imports.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Mapping

DEFAULT_CATALOG = "casevault"
DEFAULT_SCHEMA = "containers"
DEFAULT_STORAGE_ROOT = "s3://salem-data/consignatio/casevault/containers"


class UnityError(RuntimeError):
    """A Unity Catalog call failed or answered something other than what the container needs."""


class UnityVolumes:
    """Create, read and remove per-container EXTERNAL volumes through Unity's REST API."""

    def __init__(self, base_url: str, *, catalog: str = DEFAULT_CATALOG, schema: str = DEFAULT_SCHEMA,
                 storage_root: str = DEFAULT_STORAGE_ROOT, timeout: float = 20.0):
        self.base_url = base_url.rstrip("/")
        self.catalog, self.schema = catalog, schema
        self.storage_root = storage_root.rstrip("/")
        self.timeout = timeout

    @classmethod
    def from_environment(cls, env: Mapping[str, str]) -> "UnityVolumes":
        """Build from settings: ``UNITY_CATALOG_URL`` (required), ``UNITY_CATALOG_NAME``, ``UNITY_SCHEMA_NAME``,
        ``UNITY_STORAGE_ROOT`` (optional, defaults above). Raises UnityError naming the missing setting."""
        url = (env.get("UNITY_CATALOG_URL") or "").strip()
        if not url:
            raise UnityError("UNITY_CATALOG_URL is not set (e.g. http://100.91.190.107:8078/api/2.1/unity-catalog)")
        return cls(url, catalog=env.get("UNITY_CATALOG_NAME") or DEFAULT_CATALOG,
                   schema=env.get("UNITY_SCHEMA_NAME") or DEFAULT_SCHEMA,
                   storage_root=env.get("UNITY_STORAGE_ROOT") or DEFAULT_STORAGE_ROOT)

    def full_name(self, container_id: str) -> str:
        """The volume's three-part Unity name for a container ID."""
        return f"{self.catalog}.{self.schema}.{container_id}"

    def location(self, container_id: str) -> str:
        """The volume's storage location: the container's home folder in B2."""
        return f"{self.storage_root}/{container_id}/"

    def _call(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        """One JSON request; returns (HTTP status, parsed body). Network failure raises UnityError."""
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base_url + path, data=data, method=method,
                                         headers={"content-type": "application/json", "accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            try:
                return exc.code, json.loads(raw) if raw else {}
            except ValueError:
                return exc.code, {"message": raw.decode("utf-8", "replace")[:300]}
        except (urllib.error.URLError, OSError) as exc:
            raise UnityError(f"Unity Catalog at {self.base_url} is unreachable: {exc}") from exc

    def get(self, container_id: str) -> dict | None:
        """Read the container's volume from Unity, or None when it is not registered. Read-only."""
        status, body = self._call("GET", "/volumes/" + self.full_name(container_id))
        if status == 404:
            return None
        if status != 200:
            raise UnityError(f"Unity GET volume returned HTTP {status}: {body.get('message', body)}")
        return body

    def register(self, container_id: str) -> dict:
        """Register the container's EXTERNAL volume at its B2 home; safe to repeat.

        Output: ``{full_name, volume_id, volume_type, storage_location, state}`` with state ``created`` or
        ``existing``. An existing volume at a different location raises UnityError rather than being changed.
        Side effect: one volume row in Unity; no bytes are written to B2.
        """
        wanted = self.location(container_id)
        found = self.get(container_id)
        state = "existing"
        if found is None:
            status, body = self._call("POST", "/volumes", {
                "catalog_name": self.catalog, "schema_name": self.schema, "name": container_id,
                "volume_type": "EXTERNAL", "storage_location": wanted,
                "comment": "Container Studio container volume"})
            if status != 200:
                raise UnityError(f"Unity POST volume returned HTTP {status}: {body.get('message', body)}")
            found, state = body, "created"
        if found.get("volume_type") != "EXTERNAL" or (found.get("storage_location") or "").rstrip("/") != wanted.rstrip("/"):
            raise UnityError(f"Unity volume {self.full_name(container_id)} exists at "
                             f"{found.get('storage_location')} ({found.get('volume_type')}), expected {wanted}")
        return {"full_name": found.get("full_name") or self.full_name(container_id),
                "volume_id": found.get("volume_id"), "volume_type": found.get("volume_type"),
                "storage_location": found.get("storage_location"), "state": state}

    def remove(self, container_id: str) -> bool:
        """Remove the container's volume registration (not its B2 files). True if one was removed."""
        status, body = self._call("DELETE", "/volumes/" + self.full_name(container_id))
        if status == 404:
            return False
        if status != 200:
            raise UnityError(f"Unity DELETE volume returned HTTP {status}: {body.get('message', body)}")
        return True


class UnavailableVolumes:
    """Stands in when Unity is not configured: every call fails with the reason, so create names the step."""

    def __init__(self, reason: str):
        self.reason = reason

    def get(self, container_id: str):
        raise UnityError(self.reason)

    def register(self, container_id: str):
        raise UnityError(self.reason)

    def remove(self, container_id: str):
        raise UnityError(self.reason)


def volumes_from_environment(env: Mapping[str, str]) -> UnityVolumes | UnavailableVolumes:
    """Build the Unity client, or one that reports the missing setting on every call."""
    try:
        return UnityVolumes.from_environment(env)
    except UnityError as exc:
        return UnavailableVolumes(str(exc))
