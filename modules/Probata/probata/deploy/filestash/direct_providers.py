"""Provider calls for the registered, read-only Holdings roots."""

import base64
import json
import re
from threading import Lock
from urllib.parse import urlencode

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import credentials, service_account

from holdings_access import AccessError, _open, open_b2_version, open_drive_revision
from provider_credentials import DRIVE_SCOPE


DRIVE_API = "https://www.googleapis.com/drive/v3/files"
DRIVE_FOLDER = "application/vnd.google-apps.folder"
DRIVE_FIELDS = "id,name,mimeType,size,modifiedTime,headRevisionId,capabilities(canDownload)"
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


class DriveRoot:
    def __init__(self, secret, folder_id):
        self.folder_id = folder_id
        if secret["type"] == "authorized_user":
            self.credentials = credentials.Credentials.from_authorized_user_info(
                secret, scopes=[DRIVE_SCOPE],
            )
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
            granted = getattr(self.credentials, "granted_scopes", None)
            if granted and set(granted) != {DRIVE_SCOPE}:
                raise AccessError("forbidden")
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
            yield from page["files"]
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

    def _match(self, folder, name):
        candidates = [row for row in self._children(folder) if row["name"] == name]
        if len(candidates) != 1:
            raise AccessError("ambiguous_identity" if candidates else "not_found")
        return candidates[0]

    def list(self, directory):
        return [
            {"name": row["name"], "type": "directory" if row["mimeType"] == DRIVE_FOLDER else "file",
             "size": int(row.get("size", "0")), "time": row.get("modifiedTime")}
            for row in self._children(self._resolve(directory))
        ]

    def open(self, occurrence, path, byte_range):
        file = self._match(self._resolve(path[:-1]), path[-1])
        if file["id"] != occurrence.native_id or file.get("headRevisionId") != occurrence.version:
            raise AccessError("stale_version")
        if not file.get("capabilities", {}).get("canDownload"):
            raise AccessError("forbidden")
        return open_drive_revision(self._access_token(), occurrence.native_id, occurrence.version, byte_range)
