"""Keep single-use transfer capabilities out of Temporal history and logs."""
import base64
import hmac
import os
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet


def link_cipher():
    token = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_bytes().strip()
    if not token:
        raise ValueError("Vault credential unavailable")
    return Fernet(base64.urlsafe_b64encode(hmac.digest(token, b"studio.seafile-link/v1", "sha256")))


def transfer_path(url):
    parts = urlsplit(url)
    if not parts.path.startswith("/seafhttp/") or "\\" in parts.path or ".." in parts.path.split("/"):
        raise ValueError("Invalid Seafile download")
    return parts.path + ("?" + parts.query if parts.query else "")
