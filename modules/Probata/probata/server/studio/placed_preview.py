"""Open a whole Package file at its verified active storage revision."""

from __future__ import annotations

import re
from contextlib import contextmanager
from functools import partial
from pathlib import PurePosixPath
from threading import Lock
from urllib.parse import unquote, urlsplit

import httpx
from casebible_index.archive_members import RangedObjectFile
from casebible_index.object_store import ObjectStore, ObjectStoreError, canonical_query, configured_credentials
from propria_containerkit.locations import accepted_storage_schemes
from propria_containerkit.membership import MembershipError
from propria_containerkit.pins import primary_uri
from propria_containerkit.placement import PlacementStore
from propria_containerkit.preview import PinnedPreviewUnavailable

from server.studio.placement_locations import active_stores, recovered_locations, working_location


class _PlacementReads:
    """Share immutable receipt reads across the file visitors in one listing only."""

    def __init__(self, workspace):
        self.store = PlacementStore(workspace)
        self.plans = {}
        self.recoveries = {}
        self.lock = Lock()

    def load(self, plan_id):
        with self.lock:
            if plan_id not in self.plans:
                self.plans[plan_id] = self.store.get(plan_id), self.store.relocation(plan_id)
            plan, relocation = self.plans[plan_id]
            cell = plan["container_id"]
            if cell not in self.recoveries:
                self.recoveries[cell] = recovered_locations(self.store.membership, cell)
            return plan, relocation, self.recoveries[cell]


def placed_preview_reader(workspace, bucket_name: str):
    """Bind the host's existing placement workspace and configured source/upload buckets."""

    @contextmanager
    def open_placed_file(package: dict, member: dict, *, reads=None):
        uri = member["uri"]
        location = urlsplit(uri)
        key = unquote(location.path.removeprefix("/"))
        version = member.get("version_id")
        # The original URI identifies a saved placement. Only the resolved
        # location below is authorized for a storage read.
        if (not location.scheme or not location.netloc or "@" in location.netloc
                or location.query or location.fragment or not key
                or any(part in ("", ".", "..") for part in key.split("/"))):
            raise PinnedPreviewUnavailable("The placed file is outside the configured source bucket", 403)
        if not isinstance(version, str) or not version.strip() or version == "null":
            raise PinnedPreviewUnavailable("The placed file has no exact provider version", 409)

        plan_id = member["moved_from"]["plan_id"]
        try:
            plan, relocation, recoveries = (reads or _PlacementReads(workspace)).load(plan_id)
        except MembershipError as exc:
            raise PinnedPreviewUnavailable("The placed file's saved placement is unavailable", 409) from exc
        matches = [row for row in (relocation or {}).get("members", [])
                   if row["uri"] == uri and row["destination_version"] == version
                   and package["unit_id"] in row["package_ids"]]
        published = (plan.get("publication") or {}).get("members", [])
        if len(matches) != 1 or not 0 <= matches[0]["member_index"] < len(published):
            raise PinnedPreviewUnavailable("The placed file does not match its saved relocation", 409)
        receipt = published[matches[0]["member_index"]]
        size = receipt.get("size")
        if (receipt.get("storage_scheme", location.scheme) != location.scheme
                or (receipt["bucket"], receipt["destination"], receipt["destination_version"])
                != (location.netloc, key, version) or type(size) is not int or size < 0):
            raise PinnedPreviewUnavailable("The placed file does not match its saved publication", 409)

        stores = active_stores()
        active = [working_location(receipt, association_id, recoveries, stores) for association_id in receipt["association_ids"]]
        if not active or active[0] is None or any(item != active[0] for item in active):
            raise PinnedPreviewUnavailable("Original needs recovery", 409)
        provider, expected_bucket = active[0]["storage_scheme"], active[0]["bucket"]
        recovered = (provider, expected_bucket, active[0]["key"], active[0]["version"]) != (
            location.scheme, location.netloc, key, version
        )
        key, version = active[0]["key"], active[0]["version"]
        if provider not in accepted_storage_schemes() or (provider, expected_bucket) not in stores:
            raise PinnedPreviewUnavailable("Storage unavailable", 403)
        if (not isinstance(version, str) or not version.strip() or version == "null"
                or not isinstance(key, str) or any(part in ("", ".", "..") for part in key.split("/"))
                or (recovered and not re.fullmatch(r"[a-f0-9]{64}", str(active[0].get("sha256", ""))))
                or (receipt.get("destination_sha256") and active[0].get("sha256") != receipt["destination_sha256"])):
            raise PinnedPreviewUnavailable("Invalid recovery receipt", 409)
        try:
            with httpx.Client(timeout=httpx.Timeout(60, connect=20), follow_redirects=False) as client:
                creds = configured_credentials(provider)
                from casebible_index.gdrive_store import GDriveCredentials, open_gdrive_pinned_file

                if isinstance(creds, GDriveCredentials):
                    try:
                        stream = open_gdrive_pinned_file(creds, version, size, client)
                    except FileNotFoundError as exc:
                        raise PinnedPreviewUnavailable("The placed Drive version is unavailable", 404) from exc
                    except ValueError as exc:
                        raise PinnedPreviewUnavailable("Drive returned a different file version or size", 409) from exc
                    with stream:
                        yield size, stream, version, primary_uri(expected_bucket, key, scheme=provider)
                    return

                # The ranged reader uses ObjectStore's signer with this same synchronous client.
                signer = ObjectStore(creds, expected_bucket, client)  # type: ignore[arg-type]
                if provider == "linode" and re.fullmatch(r"sms-[0-9]+\.xml", PurePosixPath(key).name):
                    current = client.head(signer._url(key), headers=signer._headers("HEAD", key))
                    if current.status_code != 200:
                        raise PinnedPreviewUnavailable("The current SMS backup is unavailable", current.status_code)
                    if current.headers.get("x-amz-version-id") != version:
                        from server.tools.repair.sms_backup import verified_root_repair

                        pack_key = str(PurePosixPath(key).parent / ".PACK" / "repair.json")
                        metadata = client.get(signer._url(pack_key), headers=signer._headers("GET", pack_key))
                        try:
                            repaired = verified_root_repair(metadata.json(), bucket=expected_bucket, key=key,
                                                            version=version, size=size) if metadata.status_code == 200 else None
                        except ValueError:
                            repaired = None
                        if (not repaired or current.headers.get("x-amz-version-id") != repaired["version"]
                                or current.headers.get("content-length") != str(repaired["size"])):
                            raise PinnedPreviewUnavailable("The current SMS backup lacks a verified repair receipt", 409)
                        version, size = repaired["version"], repaired["size"]
                query = {"versionId": version}
                head = client.head(signer._url(key, query),
                                   headers=signer._headers("HEAD", key, query=canonical_query(query)))
                if head.status_code == 404:
                    raise PinnedPreviewUnavailable("The placed object version is unavailable", 404)
                if head.status_code != 200:
                    raise PinnedPreviewUnavailable("Object store could not open the placed file version", 502)
                if head.headers.get("x-amz-version-id") != version or head.headers.get("content-length") != str(size):
                    raise PinnedPreviewUnavailable("Object store returned a different file version or size", 409)

                with RangedObjectFile(signer, key, size, client, version_id=version) as stream:
                    yield size, stream, version, primary_uri(expected_bucket, key, scheme=provider)
        except (httpx.HTTPError, ObjectStoreError) as exc:
            raise PinnedPreviewUnavailable("Could not read the placed file version", 502) from exc

    open_placed_file.for_tree = lambda: partial(open_placed_file, reads=_PlacementReads(workspace))
    return open_placed_file
