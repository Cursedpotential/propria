"""Open a whole Package file at its exact B2 placement version for Studio preview."""

from __future__ import annotations

from contextlib import contextmanager
from urllib.parse import unquote, urlsplit

import httpx
from casebible_index.archive_members import RangedObjectFile
from casebible_index.object_store import ObjectStore, ObjectStoreError, canonical_query, configured_credentials
from propria_containerkit.locations import accepted_storage_schemes
from propria_containerkit.membership import MembershipError
from propria_containerkit.placement import PlacementStore
from propria_containerkit.preview import PinnedPreviewUnavailable


def placed_preview_reader(workspace, bucket_name: str):
    """Bind the host's existing placement workspace and configured B2 bucket."""

    @contextmanager
    def open_placed_file(package: dict, member: dict):
        uri = member["uri"]
        location = urlsplit(uri)
        key = unquote(location.path.removeprefix("/"))
        version = member.get("version_id")
        if (location.scheme not in accepted_storage_schemes() or location.netloc != bucket_name
                or location.query or location.fragment or not key
                or any(part in ("", ".", "..") for part in key.split("/"))):
            raise PinnedPreviewUnavailable("The placed file is outside the configured B2 bucket", 403)
        if not isinstance(version, str) or not version.strip() or version == "null":
            raise PinnedPreviewUnavailable("The placed file has no exact B2 version", 409)

        store = PlacementStore(workspace)
        plan_id = member["moved_from"]["plan_id"]
        try:
            plan = store.get(plan_id)
            relocation = store.relocation(plan_id)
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
        if ((receipt["bucket"], receipt["destination"], receipt["destination_version"])
                != (bucket_name, key, version) or type(size) is not int or size < 0):
            raise PinnedPreviewUnavailable("The placed file does not match its saved publication", 409)

        query = {"versionId": version}
        try:
            with httpx.Client(timeout=httpx.Timeout(60, connect=20), follow_redirects=False) as client:
                creds = configured_credentials() if location.scheme == "s3" else configured_credentials(location.scheme)
                from casebible_index.gdrive_store import GDriveCredentials, open_gdrive_pinned_file

                if isinstance(creds, GDriveCredentials):
                    try:
                        stream = open_gdrive_pinned_file(creds, version, size, client)
                    except FileNotFoundError as exc:
                        raise PinnedPreviewUnavailable("The placed Drive version is unavailable", 404) from exc
                    except ValueError as exc:
                        raise PinnedPreviewUnavailable("Drive returned a different file version or size", 409) from exc
                    with stream:
                        yield size, stream
                    return

                # The ranged reader uses ObjectStore's signer with this same synchronous client.
                signer = ObjectStore(creds, bucket_name, client)  # type: ignore[arg-type]
                head = client.head(signer._url(key, query),
                                   headers=signer._headers("HEAD", key, query=canonical_query(query)))
                if head.status_code == 404:
                    raise PinnedPreviewUnavailable("The placed object version is unavailable", 404)
                if head.status_code != 200:
                    raise PinnedPreviewUnavailable("Object store could not open the placed file version", 502)
                if head.headers.get("x-amz-version-id") != version or head.headers.get("content-length") != str(size):
                    raise PinnedPreviewUnavailable("Object store returned a different file version or size", 409)

                with RangedObjectFile(signer, key, size, client, version_id=version) as stream:
                    yield size, stream
        except (httpx.HTTPError, ObjectStoreError) as exc:
            raise PinnedPreviewUnavailable("Could not read the placed file version", 502) from exc

    return open_placed_file
