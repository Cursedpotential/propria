"""Source-bound continuation cursors for whole-package review pages.

Inputs: query coordinates (category/source/section/revision) and a last-row key.
Outputs: opaque cursors and the validated last key. Effects: none; a cursor from a
different query raises `ProfferError` 409 before any reader call.
"""
import base64
import json

from app.types.proffer_errors import ProfferError


def encode_cursor(binding: dict, last: str | int) -> str:
    """Encode a continuation tied to its exact category/source/section/revision.

    Inputs: query coordinates and last key. Output: opaque cursor. Effects: none;
    choose over offsets that can accidentally cross packages or extraction attempts.
    """
    return base64.urlsafe_b64encode(json.dumps({"binding": binding, "last": last}, sort_keys=True).encode()).decode()


def decode_cursor(cursor: str | None, binding: dict, default=""):
    """Reject malformed and cross-query cursors before any reader call.

    Inputs: supplied cursor and current query. Output: last key. Effects: none;
    extraction/reference changes require restarting the page from its first row.
    """
    if not cursor:
        return default
    try:
        value = json.loads(base64.b64decode(cursor, altchars=b"-_", validate=True))
        if value["binding"] != binding or not isinstance(value["last"], (str, int)):
            raise ValueError()
        return value["last"]
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise ProfferError("Cursor does not belong to this package/category revision", 409) from None
