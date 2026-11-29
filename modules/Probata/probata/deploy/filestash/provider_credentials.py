"""Read credentials selected by a trusted provider registry binding."""

import json
import re


DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
CREDENTIAL_FILE = re.compile(r"[a-z][a-z0-9-]*\.json")


def credential_path(secrets_dir, binding):
    filename = binding.get("credential_file", f"{binding['provider']}-native.json")
    if not isinstance(filename, str) or not CREDENTIAL_FILE.fullmatch(filename):
        raise ValueError("Invalid provider credential filename")
    return secrets_dir / filename


def credential(secrets_dir, binding):
    value = json.loads(credential_path(secrets_dir, binding).read_bytes())
    if binding["provider"] == "gdrive":
        if value.get("token_uri") != GOOGLE_TOKEN_URL:
            raise ValueError("Invalid Drive token endpoint")
        if value.get("type") == "authorized_user":
            if value.get("scopes") != [DRIVE_SCOPE]:
                raise ValueError("Drive OAuth credential is not read-only")
        elif value.get("type") != "service_account":
            raise ValueError("Unsupported Drive credential type")
    return value


def dav_login_key(binding):
    return binding.get("dav_login", binding["provider"])
