"""Read-only Filestash browsing and versioned media for the Holdings caller."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from http.client import HTTPException, HTTPResponse
from http.cookiejar import CookieJar
import hashlib
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener


class AccessError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Root:
    provider: str
    account: str
    root: str


@dataclass(frozen=True)
class Occurrence:
    occurrence_id: str
    root: Root
    native_id: str
    version: str


@dataclass(frozen=True)
class FilestashSession:
    # Constructed by the trusted session broker after authentication.
    origin: str
    cookie: str = field(repr=False)
    principal: str
    root: Root
    provider_prefix: str = "/"


@dataclass(frozen=True)
class Media:
    body: HTTPResponse
    status: int
    content_range: str | None
    content_length: int | None
    occurrence: Occurrence | None = None


def _open(
    url: str, headers: Mapping[str, str], *,
    data: bytes | None = None, cookies: CookieJar | None = None,
) -> HTTPResponse:
    opener = build_opener(NoRedirect(), HTTPCookieProcessor(cookies))
    try:
        return opener.open(Request(url, data=data, headers=dict(headers)), timeout=30)
    except HTTPError as exc:
        exc.close()
        code = {
            401: "auth_required", 403: "forbidden", 404: "not_found",
            409: "conflict", 412: "stale_version", 416: "invalid_range",
        }.get(exc.code, "unavailable")
        raise AccessError(code) from None
    except (URLError, TimeoutError, OSError):
        raise AccessError("retryable_io") from None


def connect(
    principal: str, roots: frozenset[Root], root: Root, origin: str,
    backend_path: str, *, username: str, password: str, dav_url: str | None = None,
) -> FilestashSession:
    """Authenticate using the caller's trusted, scoped provider configuration."""
    if not principal:
        raise AccessError("auth_required")
    if root not in roots:
        raise AccessError("not_found")
    if not backend_path.startswith("/"):
        raise AccessError("invalid_path")
    path = backend_path.rstrip("/") + "/"
    if path == "/" and not dav_url:
        raise AccessError("invalid_path")
    if path != "/" and any(
        not part or part in {".", ".."} or any(c in part for c in "\\\0")
        for part in path[1:-1].split("/")
    ):
        raise AccessError("invalid_path")
    params = {"path": path, "username": username, "password": password}
    if root.provider == "b2" and dav_url is None:
        params["type"] = "backblaze"
    elif root.provider in ("b2", "gdrive") and dav_url:
        params.update({"type": "webdav", "url": dav_url})
    else:
        raise AccessError("unsupported_capability")

    base = origin.rstrip("/")
    cookies = CookieJar()
    headers = {
        "Content-Type": "application/json",
        "Origin": base,
        "Referer": base + "/",
        "X-Requested-With": "XmlHttpRequest",
    }
    with _open(
        f"{base}/api/session", headers, data=json.dumps(params).encode(), cookies=cookies,
    ):
        probe = Request(f"{base}/api/files/ls")
        cookies.add_cookie_header(probe)
    cookie = probe.get_header("Cookie")
    if not cookie:
        raise AccessError("auth_required")
    return FilestashSession(base, cookie, principal, root)


def browse(
    principal: str,
    roots: frozenset[Root],
    root: Root,
    session: FilestashSession,
    directory: tuple[str, ...] = (),
) -> list[dict]:
    """List a directory using a brokered session for the authenticated root."""
    if not principal:
        raise AccessError("auth_required")
    if root not in roots or session.principal != principal or session.root != root:
        raise AccessError("not_found")
    if any(
        not part or part in {".", ".."} or any(c in part for c in "/\\\0")
        for part in directory
    ):
        raise AccessError("invalid_path")
    # Preserve exact provider spelling and leading bucket segments.
    path = session.provider_prefix.rstrip("/") + "/" + "/".join(directory)
    if not path.endswith("/"):
        path += "/"
    query = urlencode({"path": path})
    with _open(
        f"{session.origin.rstrip('/')}/api/files/ls?{query}",
        {"Cookie": session.cookie, "X-Requested-With": "XmlHttpRequest"},
    ) as response:
        # Directory metadata is bounded independently of streamed file size.
        data = response.read(8 * 1024 * 1024 + 1)
    if len(data) > 8 * 1024 * 1024:
        raise AccessError("incomplete_listing")
    try:
        listing = json.loads(data)
    except (ValueError, UnicodeError):
        raise AccessError("unavailable") from None
    if not isinstance(listing, dict) or listing.get("status") != "ok":
        raise AccessError("unavailable")
    results = listing.get("results")
    if not isinstance(results, list):
        raise AccessError("unavailable")
    return results


def open_occurrence(
    principal: str,
    roots: frozenset[Root],
    row: Occurrence | None,
    expected_version: str,
    open_native: Callable[[Occurrence, str | None], Media],
    byte_range: tuple[int, int] | None = None,
) -> Media:
    """Resolve a catalog identity and stream its exact native version.

    The native opener uses an immutable B2 file ID or Drive revision binding
    under the registered account. A path-only Filestash/DAV response cannot
    implement this contract. The caller owns and closes the returned body.
    """
    if not principal:
        raise AccessError("auth_required")
    if row is None or row.root not in roots:
        raise AccessError("not_found")
    if not expected_version or row.version != expected_version:
        raise AccessError("stale_version")
    if not row.native_id:
        raise AccessError("ambiguous_identity")
    if byte_range is None:
        media = open_native(row, None)
        if media.status == 200:
            return replace(media, occurrence=row)
    else:
        start, end = byte_range
        if type(start) is not int or type(end) is not int or start < 0 or end < start:
            raise AccessError("invalid_range")
        media = open_native(row, f"bytes={start}-{end}")
        match = re.fullmatch(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)", media.content_range or "")
        if media.status == 206 and match:
            first, last, size = map(int, match.groups())
            if first == start and first <= last == min(end, size - 1):
                if media.content_length is None or media.content_length == last - first + 1:
                    return replace(media, occurrence=row)
    media.body.close()
    raise AccessError("unavailable")


def verify_exact_media(media: Media, expected_length: int) -> tuple[str, int]:
    """Consume and close a fresh, unread full response, returning SHA-256 and byte count.

    The caller supplies the full object length and uses the exact-version opener
    to establish provider identity. A consumed unframed stream can appear to
    match a shorter expected length. EOF and the excess probe apply to the
    parsed HTTP body. Bytes beyond Content-Length fall outside that frame.
    """
    try:
        if media.body.closed:
            raise AccessError("unavailable")
        with media.body as body:
            if type(expected_length) is not int or expected_length < 0:
                raise AccessError("invalid_request")
            if media.status != 200 or media.content_range is not None:
                raise AccessError("unavailable")
            if media.occurrence is None or not (media.occurrence.native_id and media.occurrence.version):
                raise AccessError("ambiguous_identity")
            if media.content_length is not None and media.content_length != expected_length:
                raise AccessError("conflict")

            digest = hashlib.sha256()
            count = 0
            while chunk := body.read(min(1024 * 1024, expected_length - count + 1)):
                count += len(chunk)
                if count > expected_length:
                    raise AccessError("conflict")
                digest.update(chunk)
            if count != expected_length:
                raise AccessError("retryable_io")
            return digest.hexdigest(), count
    except (HTTPException, OSError):
        raise AccessError("retryable_io") from None


def _native_media(url: str, token: str, byte_range: str | None) -> Media:
    headers = {"Authorization": token, "Accept-Encoding": "identity"}
    if byte_range is not None:
        headers["Range"] = byte_range
    body = _open(url, headers)
    try:
        length = body.headers.get("Content-Length")
        return Media(
            body, body.status, body.headers.get("Content-Range"),
            int(length) if length is not None else None,
        )
    except (TypeError, ValueError):
        body.close()
        raise AccessError("unavailable") from None


def open_b2_version(
    download_origin: str, authorization_token: str, version_id: str,
    object_key: str, byte_range: str | None,
) -> Media:
    """Open B2 by immutable file ID and check the returned identity and key."""
    url = urlsplit(download_origin)
    if (
        url.scheme != "https" or not url.hostname
        or not url.hostname.endswith(".backblazeb2.com")
        or url.username or url.password or url.path not in ("", "/")
        or url.query or url.fragment or url.port not in (None, 443)
    ):
        raise AccessError("unsupported_capability")
    query = urlencode({"fileId": version_id})
    media = _native_media(
        f"{download_origin.rstrip('/')}/b2api/v2/b2_download_file_by_id?{query}",
        authorization_token, byte_range,
    )
    if (
        media.body.headers.get("X-Bz-File-Id") != version_id
        or unquote(media.body.headers.get("X-Bz-File-Name", "")) != object_key
    ):
        media.body.close()
        raise AccessError("stale_version")
    return media


def open_drive_revision(
    access_token: str, file_id: str, revision_id: str, byte_range: str | None,
) -> Media:
    """Open a downloadable Drive binary revision using the registered account."""
    if not file_id or not revision_id:
        raise AccessError("unsupported_capability")
    url = (
        "https://www.googleapis.com/drive/v3/files/"
        f"{quote(file_id, safe='')}/revisions/{quote(revision_id, safe='')}?alt=media"
    )
    return _native_media(url, f"Bearer {access_token}", byte_range)
