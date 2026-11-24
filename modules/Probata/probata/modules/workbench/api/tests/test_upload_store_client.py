"""B2 multipart upload helpers: key checks, part math, presigned request shapes, complete and abort.

Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload).

A real botocore S3 client signs against a stub endpoint (``https://b2.stub.invalid``) with throwaway credentials;
botocore's Stubber answers the server-side calls, so no request leaves the process and B2 is never touched.
"""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import boto3
import pytest
from app.repo import upload_store_client as uploads
from botocore.config import Config
from botocore.stub import Stubber

KEY = "uploads/2026-11-23/upl_0123456789abcdef0123456789abcdef/Export/photo 1.jpg"


@pytest.fixture
def s3(monkeypatch):
    """A real S3 client on a stub endpoint, path-style as object_store_factory builds it, wired in as the b2 store."""
    client = boto3.client("s3", endpoint_url="https://b2.stub.invalid", region_name="us-west-004",
                          aws_access_key_id="AKIDSTUB", aws_secret_access_key="stub-secret",
                          config=Config(signature_version="s3v4", s3={"addressing_style": "path"}))
    calls = []
    monkeypatch.setattr(uploads, "get_store_client", lambda scheme: calls.append(scheme) or client)
    yield client, calls


def test_upload_keys_must_sit_under_uploads_and_are_never_rewritten():
    assert uploads.validate_upload_key(KEY) == KEY
    for bad in ("vault/x", "uploads/../vault/x", "uploads/a\\b", "uploads/a\nb", "uploads/a\x00b", " uploads/a",
                "uploads/a ", "uploads//a", "uploads/./a", "/uploads/a", "uploads/" + "é" * 600):
        with pytest.raises(ValueError):
            uploads.validate_upload_key(bad)


@pytest.mark.parametrize(("size", "part", "count"), [
    (0, 64 << 20, 1),
    (1, 64 << 20, 1),
    (64 << 20, 64 << 20, 1),
    ((64 << 20) + 1, 64 << 20, 2),
    (50 * 10**9, 64 << 20, 746),
    (10 * 10**12, 954 << 20, 9997),
])
def test_part_math_stays_within_s3_limits(size, part, count):
    assert uploads.part_plan(size) == (part, count)
    assert uploads.MIN_PART_BYTES <= part <= uploads.MAX_PART_BYTES and count <= uploads.MAX_PARTS
    assert (count - 1) * part < max(size, 1) <= count * part or size == 0


def test_part_math_refuses_impossible_sizes():
    for size in (-1, 10 * 10**12 + 1, 1.5):
        with pytest.raises(ValueError):
            uploads.part_plan(size)


def test_presigned_upload_part_urls_name_the_bucket_key_upload_and_part(s3):
    _, calls = s3
    parts = uploads.presign_parts(KEY, "UPLOAD-ID", first=745, count=10, part_count=746)
    assert [p["part_number"] for p in parts] == [745, 746] and calls == ["b2"]
    url = urlsplit(parts[0]["url"])
    assert url.netloc == "b2.stub.invalid"
    assert url.path == "/salem-data/uploads/2026-11-23/upl_0123456789abcdef0123456789abcdef/Export/photo%201.jpg"
    query = parse_qs(url.query)
    assert query["partNumber"] == ["745"] and query["uploadId"] == ["UPLOAD-ID"]
    assert query["X-Amz-Expires"] == [str(uploads.PRESIGN_SECONDS)] and query["X-Amz-SignedHeaders"] == ["host"]
    assert "stub-secret" not in parts[0]["url"]
    assert len(uploads.presign_parts(KEY, "U", first=1, count=500, part_count=746)) == uploads.MAX_URLS_PER_PAGE
    with pytest.raises(ValueError):
        uploads.presign_parts("vault/x", "U", first=1, count=1, part_count=1)


def test_create_complete_and_abort_send_the_expected_requests(s3):
    client, _ = s3
    with Stubber(client) as stub:
        stub.add_response("create_multipart_upload", {"UploadId": "U1"},
                          {"Bucket": "salem-data", "Key": KEY, "ContentType": "image/jpeg"})
        stub.add_response("complete_multipart_upload", {"VersionId": "4_z_v1", "ETag": '"multi-2"'},
                          {"Bucket": "salem-data", "Key": KEY, "UploadId": "U1",
                           "MultipartUpload": {"Parts": [{"PartNumber": 1, "ETag": '"a"'},
                                                         {"PartNumber": 2, "ETag": '"b"'}]}})
        stub.add_response("head_object", {"ContentLength": 70 << 20, "VersionId": "4_z_v1"},
                          {"Bucket": "salem-data", "Key": KEY, "VersionId": "4_z_v1"})
        stub.add_response("abort_multipart_upload", {}, {"Bucket": "salem-data", "Key": KEY, "UploadId": "U2"})
        stub.add_client_error("abort_multipart_upload", "NoSuchUpload", http_status_code=404,
                              expected_params={"Bucket": "salem-data", "Key": KEY, "UploadId": "U3"})
        assert uploads.create_upload(KEY, "image/jpeg") == "U1"
        done = uploads.complete_upload(KEY, "U1", [{"part_number": 2, "etag": '"b"'}, {"part_number": 1, "etag": '"a"'}])
        assert done == {"version_id": "4_z_v1", "etag": '"multi-2"', "size": 70 << 20}
        uploads.abort_upload(KEY, "U2")
        uploads.abort_upload(KEY, "U3")  # already gone counts as aborted
        stub.assert_no_pending_responses()


def test_head_upload_reads_the_current_version_or_none(s3):
    client, _ = s3
    with Stubber(client) as stub:
        stub.add_response("head_object", {"ContentLength": 9, "VersionId": "4_z_v2"}, {"Bucket": "salem-data", "Key": KEY})
        stub.add_client_error("head_object", "404", http_status_code=404,
                              expected_params={"Bucket": "salem-data", "Key": KEY})
        assert uploads.head_upload(KEY) == {"version_id": "4_z_v2", "size": 9}
        assert uploads.head_upload(KEY) is None


def test_missing_parts_are_refused_before_b2_is_called(s3):
    with pytest.raises(uploads.UploadStoreError) as refused:
        uploads.complete_upload(KEY, "U1", [{"part_number": 1, "etag": "a"}, {"part_number": 3, "etag": "c"}])
    assert refused.value.code == "parts_incomplete" and not refused.value.retryable


def test_provider_errors_say_whether_a_retry_helps(s3):
    client, _ = s3
    with Stubber(client) as stub:
        stub.add_client_error("list_parts", "NoSuchUpload", http_status_code=404)
        stub.add_client_error("create_multipart_upload", "InternalError", http_status_code=500)
        with pytest.raises(uploads.UploadStoreError) as gone:
            uploads.list_parts(KEY, "U9")
        assert gone.value.status == 404 and not gone.value.retryable
        with pytest.raises(uploads.UploadStoreError) as busy:
            uploads.create_upload(KEY, None)
        assert busy.value.status == 502 and busy.value.retryable


def test_list_parts_reads_every_page(s3):
    client, _ = s3
    with Stubber(client) as stub:
        stub.add_response("list_parts", {"Parts": [{"PartNumber": 1, "ETag": '"a"', "Size": 5}],
                                         "IsTruncated": True, "NextPartNumberMarker": 1},
                          {"Bucket": "salem-data", "Key": KEY, "UploadId": "U", "MaxParts": 1000})
        stub.add_response("list_parts", {"Parts": [{"PartNumber": 2, "ETag": '"b"', "Size": 3}], "IsTruncated": False},
                          {"Bucket": "salem-data", "Key": KEY, "UploadId": "U", "MaxParts": 1000,
                           "PartNumberMarker": 1})
        assert uploads.list_parts(KEY, "U") == [{"part_number": 1, "etag": '"a"', "size": 5},
                                                {"part_number": 2, "etag": '"b"', "size": 3}]
