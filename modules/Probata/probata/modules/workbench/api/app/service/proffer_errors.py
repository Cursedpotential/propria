"""Compatibility re-export of the Proffer error type, which lives in `app.types.proffer_errors`.

The type moved down a layer so `app/repo/` can raise it without importing upward.
"""

from app.types.proffer_errors import ProfferError, upstream_payload

__all__ = ["ProfferError", "upstream_payload"]
