"""Exercise transfer scope and multipart boundaries without mocks or provider writes."""

import pytest

from casebible_index.investigation.container_placement_transfer import (
    DEFAULT_PART,
    MAX_PART,
    MAX_PARTS,
    MIN_PART,
    part_ranges,
    transfer_identity,
)

HOME = "consignatio/casevault/containers/test/placement-fixture/"
MEMBER = {
    "bucket": "salem-data",
    "key": "consignatio/vault/v1/test/placement-fixture.txt",
    "b2_version": "fixture-provider-version",
    "size": 4,
    "destination": HOME + "uncompressed/fixture.txt",
}


@pytest.mark.parametrize("field,value", [
    ("bucket", "different-bucket"),
    ("b2_version", ""),
    ("b2_version", "null"),
    ("b2_version", None),
    ("size", True),
    ("size", -1),
    ("size", 1.5),
    ("destination", HOME + ".propria/manifest.json"),
    ("destination", HOME + ".propria"),
    ("destination", HOME + "%2epropria/manifest.json"),
    ("destination", HOME + "../outside.txt"),
    ("destination", HOME + "%2e%2e/outside.txt"),
    ("destination", HOME + "folder%2f..%2foutside.txt"),
    ("destination", HOME + "folder\\outside.txt"),
    ("destination", HOME + "folder//outside.txt"),
    ("destination", HOME + "bad\nname.txt"),
    ("destination", HOME.rstrip("/") + "-other/file.txt"),
])
def test_rejects_unsafe_or_unpinned_member(field, value):
    """Invalid coordinates fail without constructing an executable transfer identity."""
    with pytest.raises(ValueError):
        transfer_identity(HOME, "operation-fixture", MEMBER | {field: value})


@pytest.mark.parametrize("home", [
    "consignatio/casevault/containers/",
    "consignatio/casevault/containers-other/fixture/",
    "consignatio/casevault/containers/../fixture/",
    "consignatio/casevault/containers/fixture",
])
def test_requires_a_distinct_container_directory(home):
    """A shared volume root or sibling prefix cannot be used as a container home."""
    with pytest.raises(ValueError):
        transfer_identity(home, "operation-fixture", MEMBER)


@pytest.mark.parametrize("operation", ["", "../other", "a/b", "bad\nheader", "x" * 129])
def test_operation_cannot_escape_receipt_directory(operation):
    """Receipt paths accept only bounded opaque operation identifiers."""
    with pytest.raises(ValueError):
        transfer_identity(HOME, operation, MEMBER)


def test_identity_binds_version_destination_size_and_operation():
    """Changing any physical transfer coordinate produces a different receipt identity."""
    first = transfer_identity(HOME, "operation-fixture", MEMBER)
    assert first == transfer_identity(HOME, "operation-fixture", dict(reversed(MEMBER.items())))
    changed = [
        transfer_identity(HOME, "operation-next", MEMBER),
        transfer_identity(HOME, "operation-fixture", MEMBER | {"b2_version": "next-version"}),
        transfer_identity(HOME, "operation-fixture", MEMBER | {"size": 5}),
        transfer_identity(HOME, "operation-fixture", MEMBER | {"destination": HOME + "next.txt"}),
    ]
    assert all(value["member_digest"] != first["member_digest"] for value in changed)
    assert first["member"] == MEMBER


def test_multipart_ranges_cover_every_byte_once():
    """Part boundaries are inclusive, contiguous and never emit an empty final part."""
    for size in (1, MIN_PART, DEFAULT_PART, DEFAULT_PART + 1, 5_000_000_001):
        ranges = part_ranges(size)
        assert ranges[0] == (1, 0, min(size, DEFAULT_PART) - 1)
        assert ranges[-1][2] == size - 1
        assert sum(end - start + 1 for _, start, end in ranges) == size
        assert all(previous[2] + 1 == current[1]
                   for previous, current in zip(ranges, ranges[1:], strict=False))
        assert all(MIN_PART <= end - start + 1 <= MAX_PART for _, start, end in ranges[:-1])


def test_part_size_grows_to_keep_large_files_within_provider_part_limit():
    """Large input uses larger parts instead of exceeding the 10,000-part limit."""
    size = DEFAULT_PART * MAX_PARTS + 1
    ranges = part_ranges(size)
    assert len(ranges) == MAX_PARTS
    assert ranges[0][2] + 1 > DEFAULT_PART
    assert ranges[-1][2] + 1 == size
    assert len(part_ranges(MAX_PART * MAX_PARTS)) == MAX_PARTS


@pytest.mark.parametrize("size,preferred", [
    (0, DEFAULT_PART), (-1, DEFAULT_PART), (True, DEFAULT_PART),
    (1, MIN_PART - 1), (1, MAX_PART + 1), (1, True),
    (MAX_PART * MAX_PARTS + 1, DEFAULT_PART),
])
def test_invalid_multipart_policy_fails_before_any_upload(size, preferred):
    """Invalid lengths and provider capacity overflow are rejected without mutation."""
    with pytest.raises(ValueError):
        part_ranges(size, preferred)
