"""Check the one Unity volume that holds every container: ``casevault.placement.vault``.

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-09_

Owner ruling (2026-11-09 17:54): no managed storage; everything is external, and ONE external volume covers all
containers. It sits at ``s3://salem-data/vault`` (the vault and the container area); each container is its
``vault/propria-containers/<ctr_id>/`` folder inside it, told apart by Container Studio's own records. This module only reads
that volume from Unity and validates it, as ``placement.py`` expects; it never registers or changes anything.
The Unity address is the existing ``PROPRIA_PLACEMENT_UNITY_URL`` setting (the Unity host, no path).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Mapping

from .locations import primary_storage_volume_name, primary_storage_volume_root
from .placement import VOLUME_NAME, VOLUME_ROOT

API_PATH = "/api/2.1/unity-catalog"


class UnityError(RuntimeError):
    """Unity could not be reached, or its volume is not the one Container Studio expects."""


class ContainersVolume:
    """Read and validate the single external containers volume through Unity's REST API (read-only)."""

    def __init__(self, base_url: str, timeout: float = 20.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @classmethod
    def from_environment(cls, env: Mapping[str, str]) -> "ContainersVolume":
        """Build from ``PROPRIA_PLACEMENT_UNITY_URL`` (e.g. ``http://100.91.190.107:8078``); raises UnityError if unset."""
        url = (env.get("PROPRIA_PLACEMENT_UNITY_URL") or "").strip()
        if not url:
            raise UnityError("PROPRIA_PLACEMENT_UNITY_URL is not set (the Unity host, e.g. http://100.91.190.107:8078)")
        return cls(url)

    def check(self) -> dict:
        """Return ``{full_name, volume_id, volume_type, storage_location}`` for the one volume, validated.

        Raises UnityError when Unity is unreachable, the volume is missing, or its name, type (must be EXTERNAL)
        or location differs from ``placement.VOLUME_NAME`` / ``VOLUME_ROOT``. Read-only; one GET.
        """
        volume_name = primary_storage_volume_name()
        volume_root = primary_storage_volume_root()
        request = urllib.request.Request(f"{self.base_url}{API_PATH}/volumes/{volume_name}",
                                         headers={"accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                volume = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            raise UnityError(f"Unity volume {volume_name} is unavailable (HTTP {exc.code})") from exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise UnityError(f"Unity at {self.base_url} is unreachable: {exc}") from exc
        if (volume.get("full_name") != volume_name or volume.get("volume_type") != "EXTERNAL"
                or (volume.get("storage_location") or "").rstrip("/") != volume_root or not volume.get("volume_id")):
            raise UnityError(f"Unity volume {volume_name} differs from the approved external volume at {volume_root}")
        return {key: volume[key] for key in ("full_name", "volume_id", "volume_type", "storage_location")}


class UnavailableVolume:
    """Stands in when the Unity address is not set: ``check`` fails with the reason, so create names the step."""

    def __init__(self, reason: str):
        self.reason = reason

    def check(self) -> dict:
        raise UnityError(self.reason)


def volume_from_environment(env: Mapping[str, str]) -> ContainersVolume | UnavailableVolume:
    """Build the volume checker, or one that reports the missing setting on every call."""
    try:
        return ContainersVolume.from_environment(env)
    except UnityError as exc:
        return UnavailableVolume(str(exc))
