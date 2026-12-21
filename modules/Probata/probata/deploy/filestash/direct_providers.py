"""Provider calls for the registered, read-only Holdings roots."""

import base64
import json
import re
from threading import Lock
from urllib.parse import quote, urlencode

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import credentials, service_account

from holdings_access import AccessError, _open, open_b2_version, open_drive_revision
from provider_credentials import DRIVE_SCOPE


DRIVE_API = "https://www.googleapis.com/drive/v3/files"
DRIVE_FOLDER = "application/vnd.google-apps.folder"
DRIVE_FIELDS = "id,name,mimeType,size,modifiedTime,headRevisionId,sha256Checksum,capabilities(canDownload)"
DRIVE_FOLDER_ID = re.compile(r"[A-Za-z0-9_-]{1,1024}")


def _json(url, token, data=None):
    headers = {"Authorization": token}
    payload = None
    if data is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(data).encode()
    with _open(url, headers, data=payload) as response:
        return json.load(response)


class B2Root:
    def __init__(self, secret, account, prefix):
        if secret["bucket"] != account or secret["name_prefix"] != prefix:
            raise AccessError("forbidden")
        self.bucket = secret["bucket_id"]
        self.prefix = prefix
        basic = base64.b64encode(
            f"{secret['application_key_id']}:{secret['application_key']}".encode()
        ).decode()
        grant = _json("https://api.backblazeb2.com/b2api/v4/b2_authorize_account", f"Basic {basic}")
        self.token = grant["authorizationToken"]
        api = grant["apiInfo"]["storageApi"]
        scope = api["allowed"]
        if (
            set(scope["capabilities"]) != {"listFiles", "readFiles"}
            or (scope["namePrefix"] or "") != prefix
            or [(b["id"], b["name"]) for b in scope["buckets"]] != [(self.bucket, account)]
        ):
            raise AccessError("forbidden")
        self.api_url, self.download_url = api["apiUrl"], api["downloadUrl"]

    def list(self, directory):
        prefix = self.prefix + ("/".join(directory) + "/" if directory else "")
        args = {"bucketId": self.bucket, "prefix": prefix, "delimiter": "/", "maxFileCount": 1000}
        entries = []
        while True:
            page = _json(f"{self.api_url}/b2api/v4/b2_list_file_names", self.token, args)
            for item in page["files"]:
                name = item["fileName"]
                if not name.startswith(prefix):
                    raise AccessError("forbidden")
                name = name[len(prefix):].rstrip("/")
                if name and "/" not in name:
                    entries.append({"name": name, "type": "directory" if item["action"] == "folder" else "file",
                                    "size": item.get("contentLength", 0)})
            cursor = page.get("nextFileName")
            if not cursor:
                return entries
            if not cursor.startswith(prefix) or cursor == args.get("startFileName"):
                raise AccessError("unavailable")
            args["startFileName"] = cursor

    def open(self, occurrence, locator, byte_range):
        if occurrence.native_id != occurrence.version:
            raise AccessError("stale_version")
        return open_b2_version(self.download_url, self.token, occurrence.version, locator, byte_range)

    def current(self, locator):
        if not locator.startswith(self.prefix):
            raise AccessError("not_found")
        args = {"bucketId": self.bucket, "prefix": locator, "startFileName": locator, "maxFileCount": 1}
        page = _json(f"{self.api_url}/b2api/v4/b2_list_file_names", self.token, args)
        files = page.get("files", [])
        if not files or files[0].get("fileName") != locator or files[0].get("action") != "upload":
            raise AccessError("not_found")
        current = files[0]
        if current.get("bucketId") != self.bucket or not current.get("fileId"):
            raise AccessError("unavailable")
        return {"native_id": current["fileId"], "version": current["fileId"],
                "version_source": "b2_file_id", "kind": "file", "locator": locator}


class DriveRoot:
    def __init__(self, secret, folder_id, managed_directories=()):
        self.folder_id = folder_id
        self.managed_directories = frozenset(managed_directories)
        if secret["type"] == "authorized_user":
            self.credentials = credentials.Credentials.from_authorized_user_info(secret)
        else:
            self.credentials = service_account.Credentials.from_service_account_info(
                secret, scopes=[DRIVE_SCOPE],
            )
        self._lock = Lock()

    def _access_token(self):
        with self._lock:
            if not self.credentials.valid:
                try:
                    self.credentials.refresh(Request())
                except GoogleAuthError:
                    raise AccessError("unavailable") from None
            return self.credentials.token

    def _children(self, folder):
        if not isinstance(folder, str) or not DRIVE_FOLDER_ID.fullmatch(folder):
            raise AccessError("not_found")
        query = {"q": f"'{folder}' in parents and trashed = false",
                 "fields": f"nextPageToken,files({DRIVE_FIELDS})", "pageSize": 1000,
                 "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
        token = self._access_token()
        while True:
            page = _json(f"{DRIVE_API}?{urlencode(query)}", f"Bearer {token}")
            for row in page["files"]:
                if folder == self.folder_id and row["name"] in self.managed_directories:
                    continue
                yield row
            cursor = page.get("nextPageToken")
            if not cursor:
                return
            if cursor == query.get("pageToken"):
                raise AccessError("unavailable")
            query["pageToken"] = cursor

    def _resolve(self, directory):
        folder = self.folder_id
        for part in directory:
            match = self._match(folder, part)
            if match["mimeType"] != DRIVE_FOLDER:
                raise AccessError("not_found")
            folder = match["id"]
        return folder

    def _match(self, folder, name, *, native_id=None):
        candidates = [row for row in self._children(folder) if row["name"] == name]
        if candidates and native_id is not None:
            candidates = [row for row in candidates if row["id"] == native_id]
            if not candidates:
                raise AccessError("ambiguous_identity")
        if len(candidates) != 1:
            raise AccessError("ambiguous_identity" if candidates else "not_found")
        return candidates[0]

    def list(self, directory):
        return [
            {"name": row["name"], "type": "directory" if row["mimeType"] == DRIVE_FOLDER else "file",
             "size": int(row.get("size", "0")), "time": row.get("modifiedTime")}
            for row in self._children(self._resolve(directory))
        ]

    def lookup_path(self, path):
        if not path:
            raise AccessError("not_found")
        item = self._match(self._resolve(path[:-1]), path[-1])
        current = self._current(item["id"], allow_duplicate_leaf=False)
        if current["relative_path"] != list(path):
            raise AccessError("unavailable")
        return current

    def open(self, occurrence, path, byte_range):
        file = self.current(occurrence.native_id)
        if file["relative_path"] != list(path) or file["version"] != occurrence.version:
            raise AccessError("stale_version")
        if file["kind"] != "file" or file["version_source"] != "drive_head_revision":
            raise AccessError("unsupported_capability")
        if not file["can_download"]:
            raise AccessError("forbidden")
        media = open_drive_revision(self._access_token(), occurrence.native_id, occurrence.version, byte_range)
        try:
            if self.current(occurrence.native_id) != file:
                raise AccessError("stale_version")
        except Exception:
            media.body.close()
            raise
        return media

    def current(self, native_id):
        return self._current(native_id, allow_duplicate_leaf=True)

    def _current(self, native_id, *, allow_duplicate_leaf):
        token = self._access_token()
        fields = "id,name,mimeType,parents,trashed,headRevisionId,version,capabilities(canDownload)"

        def metadata(file_id):
            query = urlencode({"fields": fields, "supportsAllDrives": "true"})
            return _json(f"{DRIVE_API}/{quote(file_id, safe='')}?{query}", f"Bearer {token}")

        root_id = self.folder_id
        if root_id == "root":
            root_id = metadata("root").get("id")
        if not isinstance(root_id, str) or not DRIVE_FOLDER_ID.fullmatch(root_id):
            raise AccessError("unavailable")
        row = metadata(native_id)
        if row.get("id") != native_id or row.get("trashed"):
            raise AccessError("not_found")
        mime_type = row.get("mimeType", "")
        kind = "directory" if mime_type == DRIVE_FOLDER else (
            "google_document" if mime_type.startswith("application/vnd.google-apps.") else "file"
        )
        version = row.get("headRevisionId") or row.get("version")
        version_source = "drive_head_revision" if row.get("headRevisionId") else "drive_file_version"
        if not version:
            raise AccessError("unavailable")
        original = row
        names = []
        visited = set()
        ancestry = []
        while row.get("id") != root_id:
            current_id = row.get("id")
            name = row.get("name")
            parents = row.get("parents", [])
            if (
                not isinstance(current_id, str) or current_id in visited or len(visited) >= 32
                or not isinstance(name, str) or not name or name in (".", "..")
                or any(char in name for char in "/\\\0")
                or not isinstance(parents, list) or len(parents) != 1
                or not isinstance(parents[0], str) or not DRIVE_FOLDER_ID.fullmatch(parents[0])
            ):
                raise AccessError("not_found")
            visited.add(current_id)
            names.append(name)
            parent_id = parents[0]
            ancestry.append((row, parent_id))
            if parent_id == root_id:
                break
            row = metadata(parent_id)
            if row.get("id") != parent_id or row.get("trashed") or row.get("mimeType") != DRIVE_FOLDER:
                raise AccessError("not_found")
        if not names:
            raise AccessError("not_found")
        anchor = metadata(root_id)
        if anchor.get("id") != root_id or anchor.get("trashed") or anchor.get("mimeType") != DRIVE_FOLDER:
            raise AccessError("not_found")
        for snapshot, parent_id in reversed(ancestry):
            final = metadata(snapshot["id"])
            if any(final.get(field) != snapshot.get(field) for field in (
                "id", "name", "parents", "trashed", "mimeType", "headRevisionId", "version",
            )):
                raise AccessError("unavailable")
            leaf_id = native_id if allow_duplicate_leaf and snapshot["id"] == native_id else None
            if self._match(parent_id, snapshot["name"], native_id=leaf_id)["id"] != snapshot["id"]:
                raise AccessError("ambiguous_identity")
        return {"native_id": native_id, "version": version, "version_source": version_source,
                "kind": kind, "can_download": original.get("capabilities", {}).get("canDownload", False),
                "relative_path": list(reversed(names))}
