"""Retained ZIP originals and explicit version-pinned selected member extraction."""
import asyncio
import hashlib
import io
import zipfile
import zlib
from contextlib import asynccontextmanager
from pathlib import PurePosixPath

import pytest
from server.studio.vault_archive import extract, selected_members, validate_selection
from server.studio.seafile_client import copy_verified

PATH = "/Cell/Package/Original.zip"
COMMIT = "a" * 40


def pin(name, payload):
    return {"member": name, "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
            "crc32": f"{zlib.crc32(payload):08x}"}


def test_scope_rejects_unsafe_duplicate_and_conflicting_paths():
    for scope in ([pin("../escape", b"x")], [pin(".PACK/manifest.json", b"x")],
                  [pin("x", b"a"), pin("X", b"b")], [pin("x", b"a"), pin("x/y", b"b")]):
        with pytest.raises(ValueError):
            validate_selection(scope)
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w") as archive:
        archive.writestr("same", b"x")
        with pytest.warns(UserWarning):
            archive.writestr("same", b"x")
    with zipfile.ZipFile(blob) as archive, pytest.raises(ValueError, match="ambiguous"):
        selected_members(archive, [pin("same", b"x")])


def test_selected_ranges_replay_and_skip_mismatch_without_writing_other_members():
    blob = io.BytesIO()
    files = {"first.bin": b"first", "second.bin": b"second", "large.bin": b"x" * (4 * 1024 * 1024)}
    with zipfile.ZipFile(blob, "w") as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    raw = blob.getvalue()
    original = {"path": PATH, "operation": "original", "source": {"storage_scheme": "gdrive", "retain_source": True},
                "commit": COMMIT, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    writes, latest, ranges = {}, {}, []
    verified = {"original": original}
    scope = [pin("first.bin", files["first.bin"]), pin("second.bin", files["second.bin"])]
    # A corrupted staged second member must remain unverified, while the other is retained.
    bad = "/Cell/Package/Original/second.bin"
    writes[bad] = b"corrupt"
    fail_once = True

    class Vault:
        _path = staticmethod(PurePosixPath)

        @asynccontextmanager
        async def read(self, path, commit, byte_range=None):
            assert path == PATH and commit == COMMIT and byte_range
            start, last = map(int, byte_range.removeprefix("bytes=").split("-"))
            assert last - start + 1 <= 1024 * 1024
            ranges.append((start, last))
            class Body:
                headers = {"content-range": f"bytes {start}-{last}/{len(raw)}"}
                async def aread(self):
                    return raw[start:last + 1]
            yield Body()

        async def api(self):
            return {"head_commit_id": COMMIT}

        async def prepare(self, path):
            return str(path) in writes

        async def upload(self, path, chunks, size):
            nonlocal fail_once
            assert str(path) not in writes
            writes[str(path)] = b"".join([chunk async for chunk in chunks])
            if fail_once:
                fail_once = False
                raise OSError("interrupted after native upload")

        async def checksum(self, path, head):
            return hashlib.sha256(writes[path]).hexdigest(), len(writes[path])

    async def record(event, rows):
        for fields in rows:
            row = dict(fields, event=event)
            latest[row["operation"]] = row
            if event == "verified copy":
                verified[row["operation"]] = row

    async def failure(event, **row):
        await record(event, [row])

    data = {"archive_members": scope, "verified": verified, "latest": latest}
    with pytest.raises(OSError):
        asyncio.run(extract(Vault(), data, record, 2, record_failure=failure))
    assert len(latest) == 1 and not any(r.get("archive_operation") for r in verified.values())
    expected = asyncio.run(extract(Vault(), data, record, 2, record_failure=failure))
    assert len(expected) == 2
    assert len(verified) == 2
    skipped, = [row for row in latest.values() if row["event"] == "failed"]
    assert skipped["archive_member"] == "second.bin"
    assert writes == {bad: b"corrupt", "/Cell/Package/Original/first.bin": b"first"}
    assert sum(last-start+1 for start,last in ranges) < len(raw)
    assert asyncio.run(extract(Vault(), data, record, 2, record_failure=failure)) == expected


def test_copy_source_md5_and_independent_destination_sha():
    raw = b"synthetic original"
    class Source:
        async def stream(self, key, version_id):
            assert version_id == "file:rev"
            yield raw[:3]
            yield raw[3:]
    class Vault:
        async def prepare(self, path):
            return False
        async def upload(self, path, source, size):
            self.value = b"".join([part async for part in source])
        async def api(self):
            return {"head_commit_id": COMMIT}
        async def checksum(self, path, commit):
            return hashlib.sha256(self.value).hexdigest(), len(self.value)
    source = {"key": "original.zip", "version": "file:rev", "size": len(raw), "sha256": "",
              "provider_md5": hashlib.md5(raw, usedforsecurity=False).hexdigest()}
    receipt = asyncio.run(copy_verified(Vault(), Source(), source, PATH))
    assert receipt["sha256"] == hashlib.sha256(raw).hexdigest() and receipt["source_md5"] == source["provider_md5"]
    with pytest.raises(ValueError):
        asyncio.run(copy_verified(Vault(), Source(), dict(source, provider_md5="0"*32), PATH))


def test_retained_move_never_requires_or_accepts_source_removal():
    from tests.test_vault_in_place import fixture
    vault, receipt = fixture()
    source = vault.verified["o"]["source"]
    source.update(storage_scheme="gdrive", retain_source=True, provider_md5="b"*32)
    vault.verified["o"]["source_md5"] = source["provider_md5"]
    receipt["members"][0]["provider_source"] = dict(source)
    vault.latest["o"] = vault.verified["o"]
    vault._check_move(dict(receipt, placement_mode="copy_retained"), {"a"})
    with pytest.raises(ValueError):
        vault._check_move(dict(receipt, placement_mode=None), {"a"})
    vault.latest["o"] = dict(vault.verified["o"], event="source removal verified", source_state="absent")
    with pytest.raises(ValueError):
        vault._check_move(dict(receipt, placement_mode="copy_retained"), {"a"})


def test_apply_scope_preserves_legacy_fingerprint_and_seals_new_preview():
    from fastapi import HTTPException
    from propria_containerkit.membership import fingerprint
    from server.api.cell_apply import PackageApplyRequest, _apply_digest, _archive_scope, _check_archive_source
    original = {"name": "Package", "description": None, "request_key": "exact",
                "members": [{"occurrence_id": "source", "shown_version_id": "file:rev"}],
                "expected_membership_revision": "1"}
    legacy = PackageApplyRequest(**original)
    assert _apply_digest(legacy) == fingerprint(original)
    scope = [pin("x", b"payload")]
    selected = PackageApplyRequest(**original, extract_archive=True, archive_members=scope)
    assert _archive_scope(selected) == scope
    assert _apply_digest(selected) != _apply_digest(legacy)
    assert _apply_digest(selected) != _apply_digest(PackageApplyRequest(
        **original, extract_archive=True, archive_members=[pin("x", b"changed")]))
    members = [{"storage_scheme": "gdrive", "key": "fixture/Original.zip"}]
    _check_archive_source(selected, members, scope)
    with pytest.raises(HTTPException):
        _check_archive_source(PackageApplyRequest(**original, extract_archive=True), members, None)
    with pytest.raises(HTTPException):
        _archive_scope(PackageApplyRequest(**original, archive_members=scope))


def test_provider_preflight_requires_exact_revision_and_digest_not_trash():
    from casebible_index.gdrive_store import GoogleDriveStore
    from casebible_index.investigation.container_move import MoveFailed

    class Store:
        async def head_optional(self, key, version, *, include_provider_md5=False):
            assert (key, version, include_provider_md5) == ("original.zip", "file:rev", True)
            return {"size": 4, "version": version, "sha256": "", "provider_md5": "b"*32, "can_trash": False}
    receipt = asyncio.run(GoogleDriveStore.require_archive_source(Store(), "original.zip", "file:rev", 4))
    assert receipt == {"sha256": "", "provider_md5": "b"*32, "retain_source": True}
    with pytest.raises(MoveFailed):
        asyncio.run(GoogleDriveStore.require_archive_source(Store(), "original.zip", "file:rev", 5))


def test_drive_source_retained_stream_and_hide_refusal(monkeypatch):
    import httpx
    from server.studio.filestash_source import DriveSource
    raw = b"test"
    md5 = hashlib.md5(raw, usedforsecurity=False).hexdigest()
    for key, value in {"FILESTASH_SEAFILE_S3_ACCESS_KEY_ID": "fixture",
                       "FILESTASH_SEAFILE_S3_SECRET_ACCESS_KEY": "fixture",
                       "PROPRIA_FILESTASH_ORIGIN": "https://fixture.invalid"}.items():
        monkeypatch.setenv(key, value)

    async def check():
        def handler(request):
            assert request.headers["X-Propria-Retain-Source"] == "true"
            assert request.headers["X-Propria-MD5"] == md5 and request.method != "DELETE"
            return httpx.Response(200, headers={
                "X-Propria-Source-Version": "file:rev", "X-Propria-MD5": md5,
                "X-Propria-SHA256": "", "X-Propria-Can-Trash": "false", "content-length": "4"},
                stream=httpx.ByteStream(raw))
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            src = DriveSource(client, "fixture", {"key": "original.zip", "revision": "rev", "version": "file:rev",
                                                  "sha256": "", "provider_md5": md5, "retain_source": True, "size": 4})
            assert not (await src.head_optional("original.zip"))["can_trash"]
            assert b"".join([chunk async for chunk in src.stream("original.zip", version_id="file:rev")]) == raw
            with pytest.raises(ValueError):
                await src.hide_version("original.zip", "file:rev")
    asyncio.run(check())

def test_verified_derivative_resolver_refuses_other_archive_member_owner_or_pin(monkeypatch):
    from copy import deepcopy
    from fastapi import HTTPException
    from server.studio.sms_source import resolve
    from server.studio.vault_archive import archive_member_fields, archive_processing_lineage

    provider = {"storage_scheme":"gdrive", "bucket":"fixture", "key":"takeout/Original.zip",
                "version":"file:rev", "size":42, "sha256":"", "provider_md5":"b"*32, "retain_source":True}
    original = {"operation":"original-op", "path":PATH, "commit":COMMIT,"size":42,"sha256":"a"*64,
                "association_ids":["a"], "role":"original", "provider_source":provider,
                "provider_version":provider["version"], "provider_md5":provider["provider_md5"]}
    fields = archive_member_fields(original, "Takeout/Google Fi Wireless/records.txt", 5, "c"*64)
    derivative = fields | {"archive_crc32":"12345678", "commit":"d"*40,"role":"derivative","association_ids":[]}
    move = {"cell":"cell", "package":"pkg", "membership_revision":2, "operation":"move",
            "manifest":{"sha256":"e"*64, "path":"/Cell/Package/.PACK/manifest.json"}, "library":"library",
            "placement_mode":"copy_retained", "contract":"studio.vault-move/v1","event":"completed move",
            "backup_holder":"matt","members":[original, derivative]}

    class Vault:
        head = {"label":"sms"}
        home = {"prefix":"home/Cell/"}
        members = {"a":"pkg"}
        verified = {"original-op":{"source":provider}}
        def require_completed(self, pkg):
            assert pkg=="pkg"
            return self.move
    vault=Vault()
    vault.move=move
    request = dict(package="pkg", vault=vault, revision=(derivative["commit"],derivative["sha256"]),
                   archive_member_operation=derivative["operation"])
    actual=resolve(None,"cell",**request)
    assert actual.key.endswith("Original/Takeout/Google Fi Wireless/records.txt")
    assert actual.proof["archive_lineage"]["original"]["provider_source"] == provider
    assert actual.proof["archive_lineage"] == archive_processing_lineage(move,derivative)
    with pytest.raises(HTTPException):
        resolve(None,"cell",**(request|{"archive_member_operation":"forged"}))
    with pytest.raises(HTTPException):
        resolve(None,"cell",**(request|{"revision":("different", derivative["sha256"])}))
    for key,value in (("archive_member","forged"),("archive_operation","other"),("archive_crc32","bad"),("role","metadata")):
        vault.move=deepcopy(move)
        vault.move["members"][1][key]=value
        with pytest.raises(HTTPException):
            resolve(None,"cell",**request)
    vault.move=move
    vault.members={"a":"other"}
    with pytest.raises(HTTPException):
        resolve(None,"cell",**request)
    vault.members={"a":"pkg"}
    vault.head={"label":"katrina_data"}
    with pytest.raises(HTTPException):
        resolve(None,"cell",**request)

    # Worker re-resolves actual completed move and rejects forged proof independently.
    import httpx
    from server.studio.sms_vault import current_move
    original_client=httpx.AsyncClient
    def client(*args,**kwargs):
        return original_client(transport=httpx.MockTransport(lambda _: httpx.Response(200,json=move)))
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as temporary:
        token=Path(temporary)/"worker-token"
        token.write_text("fixture")
        monkeypatch.setenv("PROPRIA_WORKER_PLATFORM_URL","https://fixture.invalid")
        monkeypatch.setenv("PROPRIA_VAULT_WORKER_TOKEN_FILE",str(token))
        monkeypatch.setattr(httpx,"AsyncClient",client)
        assert asyncio.run(current_move(actual.proof)) == move
        forged=deepcopy(actual.proof)
        forged["archive_lineage"]["original"]["provider_source"]["version"]="other:rev"
        with pytest.raises(ValueError):
            asyncio.run(current_move(forged))
        forged=deepcopy(actual.proof)
        forged.pop("archive_lineage")
        with pytest.raises(ValueError):
            asyncio.run(current_move(forged))
