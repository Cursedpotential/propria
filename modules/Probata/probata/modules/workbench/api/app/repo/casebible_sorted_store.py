"""Read-only helpers for the fixed Case Bible Sorted source root.

Inputs: browser-supplied object keys, prefixes, continuation tokens and optional range/ETag pins.
Outputs: bounded listings, object coordinates and source streams from the `r2-sorted` root.
Effects: read-only object-store requests via `app.repo.object_store_client`; the caller
can never choose a bucket or provider. Pick these over the generic `*_source_object`
functions when the root is fixed to Case Bible Sorted.
"""

from __future__ import annotations

from app.repo.object_store_client import (
    CASEBIBLE_SORTED_ROOT_ID,
    head_source_object,
    list_source_objects,
    open_source_object,
    validate_source_key,
)


def list_casebible_sorted_objects(
    *, prefix: str = "", continuation_token: str | None = None, max_keys: int = 100
) -> dict:
    """List one delimiter-bounded page from the fixed Case Bible Sorted bucket."""
    return list_source_objects(
        root_id=CASEBIBLE_SORTED_ROOT_ID,
        prefix=prefix,
        continuation_token=continuation_token,
        max_keys=max_keys,
    )


def validate_casebible_sorted_key(key: str) -> str:
    """Validate one browser-supplied coordinate inside the fixed source bucket."""
    try:
        return validate_source_key(key)
    except ValueError:
        raise ValueError("invalid Case Bible Sorted object key") from None


def head_casebible_sorted_object(key: str) -> dict:
    """Read immutable-object coordinates from the fixed source bucket."""
    return head_source_object(CASEBIBLE_SORTED_ROOT_ID, validate_casebible_sorted_key(key))


def open_casebible_sorted_object(
    key: str,
    *,
    if_match: str | None = None,
    byte_range: str | None = None,
) -> dict:
    """Open a source stream without allowing the caller to choose storage scope."""
    return open_source_object(
        CASEBIBLE_SORTED_ROOT_ID,
        validate_casebible_sorted_key(key),
        if_match=if_match,
        byte_range=byte_range,
    )
