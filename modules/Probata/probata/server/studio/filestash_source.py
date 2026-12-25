"""Read and retire exact Studio source versions through Filestash's native Drive connection."""

import hashlib
import os
from urllib.parse import quote

import httpx


class DriveSource:
    def __init__(self, client, profile, pin):
        self.client = client
        self.pin = pin
        self.auth = httpx.BasicAuth(os.environ["FILESTASH_SEAFILE_S3_ACCESS_KEY_ID"],
                                    os.environ["FILESTASH_SEAFILE_S3_SECRET_ACCESS_KEY"])
        key = pin["key"]
        if any(part in ("", ".", "..") for part in key.split("/")) or not (pin["sha256"] or pin.get("retain_source") and pin.get("provider_md5")):
            raise ValueError("Invalid Studio Drive source")
        base = os.environ["PROPRIA_FILESTASH_ORIGIN"].rstrip("/")
        self.url = f"{base}/source/{quote(profile, safe='')}/{quote(key)}"
        self.headers = {"X-Propria-Source-Version": pin["version"], "X-Propria-SHA256": pin["sha256"],
                        "Accept-Encoding": "identity"}
        if pin.get("retain_source"):
            self.headers["X-Propria-Retain-Source"] = "true"
            self.headers["X-Propria-MD5"] = pin["provider_md5"]

    def check(self, response, key, version, *, streaming=False):
        if response.status_code != 410:
            response.raise_for_status()
        if (key != self.pin["key"] or version != self.pin["version"]
                or response.headers["X-Propria-Source-Version"] != version
                or (self.pin["sha256"] and response.headers["X-Propria-SHA256"] != self.pin["sha256"])
                or (self.pin.get("retain_source") and response.headers.get("X-Propria-MD5", "") != self.pin["provider_md5"])):
            raise ValueError("Filestash Drive revision mismatch")
        if response.status_code not in (204, 410):
            length = response.headers.get("content-length")
            if (response.status_code != 200 or (length is None and not streaming)
                    or (length is not None and int(length) != self.pin["size"])):
                raise ValueError("Filestash Drive length mismatch")

    async def head_optional(self, key):
        response = await self.client.head(self.url, headers=self.headers, auth=self.auth)
        self.check(response, key, self.pin["version"])
        if response.status_code == 410:
            return None
        return dict(version=self.pin["version"], size=self.pin["size"],
                    can_trash=response.headers["X-Propria-Can-Trash"] == "true",
                    **({"provider_md5": self.pin["provider_md5"]} if self.pin.get("retain_source") else {}))

    async def stream(self, key, *, version_id):
        async with self.client.stream("GET", self.url, headers=self.headers, auth=self.auth) as response:
            self.check(response, key, version_id, streaming=True)
            response.raise_for_status()
            digest = hashlib.sha256()
            md5 = hashlib.md5(usedforsecurity=False) if self.pin.get("provider_md5") else None
            size = 0
            async for chunk in response.aiter_raw():
                size += len(chunk)
                if size > self.pin["size"]:
                    raise ValueError("Filestash Drive stream exceeded the pinned length")
                digest.update(chunk)
                if md5 is not None:
                    md5.update(chunk)
                yield chunk
            if (size != self.pin["size"] or self.pin["sha256"] and digest.hexdigest() != self.pin["sha256"]
                    or md5 is not None and md5.hexdigest() != self.pin["provider_md5"]):
                raise ValueError("Filestash Drive stream does not match the source pin")

    async def hide_version(self, key, version):
        if self.pin.get("retain_source"):
            raise ValueError("Retained archive must never be removed")
        if key != self.pin["key"] or version != self.pin["version"]:
            raise ValueError("Drive source changed before retirement")
        pin = await self.head_optional(key)
        if pin:
            if not pin["can_trash"]:
                raise ValueError("Drive source cannot be moved to Trash")
            response = await self.client.delete(self.url, headers=self.headers, auth=self.auth)
            self.check(response, key, version)
            if response.status_code != 204:
                raise ValueError("Drive trash unconfirmed")
        return {"state": "hidden" if pin else "already_hidden",
                "delete_marker_version": "trash:" + version.split(":", 1)[0]}
