# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.27.0"]
# ///

import json
import os
import secrets
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import UUID

from mcp.server.fastmcp import FastMCP

bundle = Path(__file__).resolve().parent / "seafile-pro-development"
manifest = json.loads((bundle / "plugin.json").read_text(encoding="utf-8"))
pages = {
    file.relative_to(bundle).as_posix(): file.read_text(encoding="utf-8")
    for file in sorted((bundle / "skills").rglob("*.md"))
}
mcp = FastMCP("seafile-pro")


def connection() -> tuple[str, str]:
    path = Path(os.environ.get("SEAFILE_CONNECTION_FILE", Path(__file__).with_name("connection.json")))
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError("The live Seafile connection is not configured.") from None
    return config["base_url"].rstrip("/"), config["api_token"]


def seafile_request(
    url: str, token: str = "", data: bytes | None = None,
    content_type: str = "application/x-www-form-urlencoded", limit: int = 4_194_304,
) -> bytes:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Token {token}"
    if data is not None:
        headers["Content-Type"] = content_type
    try:
        with urlopen(Request(url, data, headers), timeout=30) as response:
            body = response.read(limit + 1)
    except HTTPError as error:
        raise ValueError(f"Seafile returned HTTP {error.code}.") from None
    except URLError:
        raise ValueError("The Seafile instance is unreachable from this runtime.") from None
    if len(body) > limit:
        raise ValueError(f"Seafile response exceeds the {limit}-byte tool limit.")
    return body


def file_transfer_url(base: str, link: str) -> str:
    parts = urlsplit(link)
    if not parts.path.startswith("/seafhttp/"):
        raise ValueError("Seafile returned an unrecognized file transfer path.")
    return base + parts.path + ("?" + parts.query if parts.query else "")


@mcp.tool()
def seafile_instance(
    operation: Literal["status", "libraries", "create_library", "directory", "read_text", "write_text"],
    library_id: str = "", path: str = "/", name: str = "", text: str = "", replace: bool = False,
    storage_id: str = "",
) -> dict:
    """Read Seafile health and libraries, create a library, list a folder, or read and write UTF-8 files.

    For create_library, storage_id selects a configured server storage class.
    For files, path is the absolute library path. Write creates a file by default. Set replace to update it.
    """
    base, token = connection()
    api = base + "/api2"

    def get(path: str):
        return json.loads(seafile_request(api + path, token))

    if operation == "status":
        ping = get("/ping/")
        get("/account/info/")
        return {"connected": ping == "pong", "authenticated": True}
    if operation == "libraries":
        return {"libraries": get("/repos/")}
    if operation == "create_library":
        if not name.strip():
            raise ValueError("Provide a library name.")
        fields = {"name": name}
        if storage_id:
            fields["storage_id"] = storage_id
        return {"library": json.loads(seafile_request(api + "/repos/", token, urlencode(fields).encode()))}

    repo = f"/repos/{UUID(library_id)}/"
    if not path.startswith("/"):
        raise ValueError("Provide an absolute library path.")
    if operation == "directory":
        return {"path": path, "entries": get(repo + "dir/?" + urlencode({"p": path}))}
    if operation == "read_text":
        link = get(repo + "file/?" + urlencode({"p": path}))
        return {"path": path, "text": seafile_request(file_transfer_url(base, link)).decode("utf-8")}

    directory, _, filename = path.rpartition("/")
    if not filename or any(character in filename for character in '\r\n"\\'):
        raise ValueError("Provide a valid filename in the library path.")
    link = get(repo + "upload-link/?" + urlencode({"p": directory or "/"}))
    boundary = "seafile-" + secrets.token_hex(16)
    body = bytearray()
    for field, value in (("parent_dir", directory or "/"), ("replace", "1" if replace else "0")):
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"\r\n\r\n{value}\r\n'.encode())
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                f'Content-Type: text/plain; charset=utf-8\r\n\r\n{text}\r\n--{boundary}--\r\n'.encode())
    target = file_transfer_url(base, link)
    result = seafile_request(target, data=bytes(body), content_type=f"multipart/form-data; boundary={boundary}")
    return {"path": path, "result": result.decode()}


@mcp.tool()
def seafile_docs(query: str = "", page: str = "") -> dict:
    """List Seafile Pro skills, search their runbooks, or return one Markdown page by path."""
    if page:
        if page not in pages:
            raise ValueError(f"Unknown documentation page: {page}")
        return {"version": manifest["version"], "page": page, "markdown": pages[page]}

    terms = query.casefold().split()
    matches = []
    for name, markdown in pages.items():
        if not terms and not name.endswith("/SKILL.md"):
            continue
        if terms and not all(term in f"{name}\n{markdown}".casefold() for term in terms):
            continue
        heading = next(line[2:] for line in markdown.splitlines() if line.startswith("# "))
        matches.append({"page": name, "title": heading})
    return {"version": manifest["version"], "pages": matches}


if __name__ == "__main__":
    mcp.run(transport="stdio")
