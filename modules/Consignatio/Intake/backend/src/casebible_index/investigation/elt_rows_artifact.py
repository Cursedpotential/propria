"""Keep provisional ELT rows in the existing B2 container vault, never server files."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import threading
from uuid import uuid4

import httpx
from temporalio.exceptions import ApplicationError

from ..gdrive_store import GDriveCredentials, GoogleDriveStore, RangedGDriveFile, open_gdrive_pinned_file

PART_BYTES = 8 * 1024 * 1024
READ_BYTES = 1024 * 1024


class _GDriveObjectBody(RangedGDriveFile):
    """Seekable pinned Drive body that closes its dedicated sync httpx.Client on close()."""

    @classmethod
    def from_pinned(cls, pinned: RangedGDriveFile) -> _GDriveObjectBody:
        return cls(
            pinned._credentials,
            pinned._token,
            pinned._file_id,
            pinned._rev_id,
            pinned._is_head,
            pinned._size,
            pinned._client,
        )

    def iter_chunks(self, chunk_size: int = READ_BYTES):
        while chunk := self.read(chunk_size):
            yield chunk

    def close(self) -> None:
        try:
            super().close()
        finally:
            self._client.close()


class _GDriveArtifactClient:
    """S3-compatible subset adapter over GoogleDriveStore for B2ContainerArtifact."""

    def __init__(
        self,
        credentials: GDriveCredentials,
        *,
        transport: httpx.BaseTransport | httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._credentials = credentials
        self._transport = transport
        self._state_lock = threading.Lock()
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0
        self._folder_cache: dict[str, str] = {}
        self._uploads: dict[str, dict] = {}

    def _run(self, bucket: str, coro_factory):
        async def _execute():
            kwargs: dict = {"timeout": httpx.Timeout(120, connect=20), "follow_redirects": False}
            if self._transport is not None:
                kwargs["transport"] = self._transport
            async with httpx.AsyncClient(**kwargs) as http:
                store = GoogleDriveStore(self._credentials, bucket, http)
                with self._state_lock:
                    store._access_token = self._access_token
                    store._token_expires_at = self._token_expires_at
                    store._folder_cache = dict(self._folder_cache)
                try:
                    return await coro_factory(store)
                finally:
                    with self._state_lock:
                        if store._access_token is not None:
                            self._access_token = store._access_token
                            self._token_expires_at = store._token_expires_at
                        self._folder_cache = dict(store._folder_cache)

        return asyncio.run(_execute())

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes | bytearray | memoryview = b"",
        ContentType: str = "application/octet-stream",
        **_kwargs,
    ) -> dict[str, str]:
        payload = bytes(Body)
        version_id = self._run(
            Bucket,
            lambda store: store.put_bytes(Key, payload, content_type=ContentType),
        )
        return {"VersionId": version_id}

    def create_multipart_upload(
        self,
        *,
        Bucket: str,
        Key: str,
        ContentType: str = "application/octet-stream",
        **_kwargs,
    ) -> dict[str, str]:
        upload_id = uuid4().hex
        with self._state_lock:
            self._uploads[upload_id] = {
                "bucket": Bucket,
                "key": Key,
                "content_type": ContentType,
                "parts": {},
            }
        return {"UploadId": upload_id}

    def upload_part(
        self,
        *,
        Bucket: str,
        Key: str,
        UploadId: str,
        PartNumber: int,
        Body: bytes | bytearray | memoryview,
        **_kwargs,
    ) -> dict[str, str]:
        payload = bytes(Body)
        etag = f'"{hashlib.md5(payload).hexdigest()}"'
        with self._state_lock:
            upload = self._uploads.get(UploadId)
            if upload is None or upload["bucket"] != Bucket or upload["key"] != Key:
                raise ValueError(f"Unknown Google Drive multipart upload: {UploadId}")
            upload["parts"][PartNumber] = (etag, payload)
        return {"ETag": etag}

    def complete_multipart_upload(
        self,
        *,
        Bucket: str,
        Key: str,
        UploadId: str,
        MultipartUpload: dict,
        **_kwargs,
    ) -> dict[str, str]:
        with self._state_lock:
            upload = self._uploads.pop(UploadId, None)
        if upload is None or upload["bucket"] != Bucket or upload["key"] != Key:
            raise ValueError(f"Unknown Google Drive multipart upload: {UploadId}")
        ordered_parts = sorted(MultipartUpload.get("Parts") or [], key=lambda p: p["PartNumber"])
        if not ordered_parts:
            raise ValueError("Multipart upload requires at least one part")
        chunks: list[bytes] = []
        parts_map = upload["parts"]
        for entry in ordered_parts:
            part_num = entry["PartNumber"]
            stored = parts_map.get(part_num)
            if stored is None or stored[0] != entry.get("ETag"):
                raise ValueError(f"Invalid part {part_num} for Google Drive multipart upload")
            chunks.append(stored[1])
        payload = b"".join(chunks)
        del chunks
        parts_map.clear()
        version_id = self._run(
            Bucket,
            lambda store: store.put_bytes(Key, payload, content_type=upload["content_type"]),
        )
        return {"VersionId": version_id}

    def head_object(
        self,
        *,
        Bucket: str,
        Key: str,
        VersionId: str | None = None,
        **_kwargs,
    ) -> dict[str, object]:
        info = self._run(Bucket, lambda store: store.head_object(Key, version_id=VersionId))
        return {
            "VersionId": str(info["version_id"]),
            "ContentLength": int(info["size"]),
            "ETag": str(info.get("etag") or ""),
        }

    def get_object(
        self,
        *,
        Bucket: str,
        Key: str,
        VersionId: str | None = None,
        **_kwargs,
    ) -> dict[str, object]:
        info = self._run(Bucket, lambda store: store.head_object(Key, version_id=VersionId))
        version = str(info["version_id"])
        size = int(info["size"])
        sync_kwargs: dict = {"timeout": httpx.Timeout(120, connect=20), "follow_redirects": False}
        if self._transport is not None:
            sync_kwargs["transport"] = self._transport
        sync_client = httpx.Client(**sync_kwargs)
        try:
            pinned = open_gdrive_pinned_file(self._credentials, version, size, sync_client)
            body = _GDriveObjectBody.from_pinned(pinned)
        except Exception:
            sync_client.close()
            raise
        return {
            "VersionId": version,
            "ContentLength": size,
            "Body": body,
        }


def existing_b2_client():
    """Open the existing primary object-store credential binding; no credentials enter receipts.

    Inputs: the existing OBJECT_STORES_JSON/INTAKE_OBJECT_STORE_CREDENTIALS.
    Output: an S3 client or Google Drive adapter for that same provider. Effects: reads the existing
    credential file only; network operations happen at their explicit callers.
    """
    from ..object_store import configured_credentials

    credentials = configured_credentials()
    if isinstance(credentials, GDriveCredentials):
        return _GDriveArtifactClient(credentials)

    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=credentials.endpoint_url,
        region_name=credentials.region,
        aws_access_key_id=credentials.access_key_id,
        aws_secret_access_key=credentials.secret_access_key,
        config=Config(
            signature_version="s3v4",
            connect_timeout=20,
            read_timeout=120,
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
            s3={"addressing_style": "path"},
        ),
    )


# Home folder per container, filled by ``resolve_home_folder`` before any artifact is built. A stored folder never
# changes, so the cache cannot go stale; a container that was not resolved is refused rather than written under the
# wrong folder (Matt 2026-11-23 08:36: Name + ID folders, stored at creation).
HOME_FOLDERS: dict[str, str] = {}


async def resolve_home_folder(container_id: str, folder: str | None = None) -> str:
    """Record and return a container's stored home folder; ``folder`` when the caller already read it."""
    if folder is None:
        folder = HOME_FOLDERS.get(container_id)
    if folder is None:
        from .studio_membership import container_home_folder

        folder = await container_home_folder(container_id)
    HOME_FOLDERS[container_id] = folder
    return folder


class B2ContainerArtifact:
    """Stream one attempt's output to a versioned artifact in its existing B2 container.

    Inputs: existing B2 client and created container/package/generation identities.
    Output: exact object/version/size/digest on finish. Effects: new derived B2
    objects only. Memory is one row plus an 8 MiB upload buffer. Failed multipart
    attempts are left retained; no original, completed artifact or part is deleted.
    """

    def __init__(
        self,
        client,
        container_id: str,
        package_id: str,
        generation_id: str,
        *,
        relative_name: str = "native-rows.ndjson",
        area: str = "derived/elt",
        operation_ref: str | None = None,
        content_type: str = "application/x-ndjson",
    ):
        from propria_containerkit.listing import home_of
        from propria_containerkit.paths import safe_key

        if not all(
            re.fullmatch(r"[A-Za-z0-9:_-]{1,512}", v or "")
            for v in (container_id, package_id, generation_id)
        ):
            raise ApplicationError(
                "Exact container/package/generation required for derived ELT output",
                non_retryable=True,
            )
        self.client = client
        if container_id not in HOME_FOLDERS:
            raise ApplicationError(
                "Container home folder was not resolved before building its artifact", non_retryable=True
            )
        home = home_of(container_id, HOME_FOLDERS[container_id])
        self.bucket = home["bucket"]
        if area not in {"derived/elt", "extracted"}:
            raise ValueError("Artifact area must remain derived ELT or selected-package extraction")
        attempt = operation_ref or uuid4().hex
        if re.fullmatch(r"[A-Za-z0-9_-]{1,128}", attempt) is None:
            raise ValueError("Artifact operation reference is invalid")
        self.key = (
            home["prefix"]
            + f"{area}/{package_id}/{generation_id}/{attempt}/"
            + safe_key(relative_name)
        )
        self.content_type = content_type
        self.buffer = bytearray()
        self.parts = []
        self.upload_id = None
        self.byte_length = 0
        self.digest = hashlib.sha256()
        self.ref = None

    async def call(self, operation: str, **arguments):
        """Run one provider operation off the Activity event loop, with safe failure detail."""
        try:
            return await asyncio.to_thread(getattr(self.client, operation), **arguments)
        except Exception as error:
            code = getattr(error, "response", {}).get("Error", {}).get("Code", type(error).__name__)
            raise ApplicationError(
                f"B2 artifact {operation} failed ({code}); check container-vault B2 access"
            ) from None

    async def write(self, data: bytes) -> None:
        """Append one row, flushing bounded multipart pieces; never writes a server file."""
        if self.ref is not None:
            raise RuntimeError("ELT artifact is already complete")
        self.digest.update(data)
        self.byte_length += len(data)
        self.buffer.extend(data)
        while len(self.buffer) >= PART_BYTES:
            if self.upload_id is None:
                answer = await self.call(
                    "create_multipart_upload",
                    Bucket=self.bucket,
                    Key=self.key,
                    ContentType=self.content_type,
                )
                self.upload_id = answer["UploadId"]
            await self._part(bytes(self.buffer[:PART_BYTES]))
            del self.buffer[:PART_BYTES]

    async def _part(self, data: bytes) -> None:
        number = len(self.parts) + 1
        if number > 10000:
            raise ApplicationError(
                "ELT artifact reached the provider multipart limit; increase part size",
                non_retryable=True,
            )
        answer = await self.call(
            "upload_part",
            Bucket=self.bucket,
            Key=self.key,
            UploadId=self.upload_id,
            PartNumber=number,
            Body=data,
        )
        self.parts.append({"PartNumber": number, "ETag": answer["ETag"]})

    async def finish(self) -> dict:
        """Complete and HEAD-check this artifact only after the caller verifies the ELT footer."""
        if self.ref is not None:
            return self.ref
        if self.upload_id is None:
            answer = await self.call(
                "put_object",
                Bucket=self.bucket,
                Key=self.key,
                Body=bytes(self.buffer),
                ContentType=self.content_type,
            )
        else:
            if self.buffer:
                await self._part(bytes(self.buffer))
            answer = await self.call(
                "complete_multipart_upload",
                Bucket=self.bucket,
                Key=self.key,
                UploadId=self.upload_id,
                MultipartUpload={"Parts": self.parts},
            )
        version = answer.get("VersionId")
        if not version:
            # Some S3-compatible write responses omit the version header. Correlate
            # HEAD to this write's ETag before accepting its exact provider version.
            head = await self.call("head_object", Bucket=self.bucket, Key=self.key)
            if not answer.get("ETag") or head.get("ETag") != answer["ETag"]:
                raise ApplicationError(
                    "B2 write cannot be correlated to its exact readback", non_retryable=True
                )
            version = head.get("VersionId")
        else:
            head = await self.call(
                "head_object", Bucket=self.bucket, Key=self.key, VersionId=version
            )
        if not version or version == "null":
            raise ApplicationError("Derived artifact has no exact B2 version", non_retryable=True)
        if head.get("VersionId") != version or head.get("ContentLength") != self.byte_length:
            raise ApplicationError(
                "Derived ELT artifact readback differs from its write receipt", non_retryable=True
            )
        from propria_containerkit.locations import primary_storage_scheme

        self.buffer.clear()
        self.ref = {
            "source_ref": f"{primary_storage_scheme()}://{self.bucket}/{self.key}",
            "bucket": self.bucket,
            "key": self.key,
            "provider_version_id": version,
            "byte_length": self.byte_length,
            "sha256": self.digest.hexdigest(),
            "content_type": self.content_type,
        }
        return self.ref

    async def records(self):
        """Reopen the exact completed version and yield unchanged rows with bounded reads.

        Inputs: this artifact's completed receipt. Output: row/encoded-length
        pairs in source order. Effects: B2 reads only. Full byte count/digest are
        checked at EOF; callers digest once before publishing and reopen for writes.
        """
        if self.ref is None:
            raise RuntimeError("ELT artifact is not complete")
        answer = await self.call(
            "get_object",
            Bucket=self.bucket,
            Key=self.key,
            VersionId=self.ref["provider_version_id"],
        )
        body = answer["Body"]
        if (
            answer.get("VersionId") != self.ref["provider_version_id"]
            or answer.get("ContentLength") != self.byte_length
        ):
            body.close()
            raise ApplicationError("Derived ELT artifact version/size differs", non_retryable=True)
        pending = bytearray()
        digest = hashlib.sha256()
        count = 0
        try:
            while chunk := await asyncio.to_thread(body.read, READ_BYTES):
                count += len(chunk)
                digest.update(chunk)
                pending.extend(chunk)
                while (end := pending.find(b"\n")) >= 0:
                    line = bytes(pending[:end])
                    del pending[: end + 1]
                    yield json.loads(line)["record"], len(line) + 1
            if pending or count != self.byte_length or digest.hexdigest() != self.ref["sha256"]:
                raise ApplicationError(
                    "Derived ELT artifact is incomplete or its digest differs", non_retryable=True
                )
        finally:
            await asyncio.to_thread(body.close)

    @classmethod
    def reopen(cls, client, container_id: str, package_id: str, generation_id: str, ref: dict):
        """Reopen a saved generation's exact artifact without writing or widening its home.

        Inputs: trusted generation receipt and its owning identities. Output: read-only
        artifact handle. Effects: none until records() reads the pinned B2 version.
        Choose on retries; immutable generation metadata keeps the first complete output.
        """
        from propria_containerkit.locations import accepted_storage_schemes

        artifact = cls(client, container_id, package_id, generation_id)
        prefix = artifact.key.rsplit("/", 2)[0] + "/"
        if (
            ref.get("bucket") != artifact.bucket
            or not isinstance(ref.get("key"), str)
            or not ref["key"].startswith(prefix)
            or ref.get("source_ref") not in {f"{s}://{artifact.bucket}/{ref['key']}" for s in accepted_storage_schemes()}
            or not ref.get("provider_version_id")
            or type(ref.get("byte_length")) is not int
            or ref["byte_length"] < 0
            or re.fullmatch(r"[a-f0-9]{64}", ref.get("sha256", "")) is None
        ):
            raise ApplicationError(
                "Saved ELT artifact differs from its container/generation home", non_retryable=True
            )
        artifact.key = ref["key"]
        artifact.byte_length = ref["byte_length"]
        artifact.ref = ref
        return artifact


# Kept as the narrow name for callers that stream provisional NDJSON rows.
ELTRowsArtifact = B2ContainerArtifact
