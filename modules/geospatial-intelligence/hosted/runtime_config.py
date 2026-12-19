"""Read the private deployment configuration shared by the host and loader."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit


def load_config():
    with Path(os.environ["GEO_RUNTIME_CONFIG"]).open(encoding="utf-8") as source:
        return json.load(source)


def deployment(config, name, *, engine=None):
    binding = config["deployments"].get(name)
    if binding is None or (engine is not None and binding["engine"] != engine):
        raise ValueError("Select an appropriate configured deployment.")
    return binding


def endpoint(binding, field):
    value = binding[field]
    url = urlsplit(value)
    is_loopback = url.hostname in {"127.0.0.1", "::1", "localhost"}
    if not url.hostname or url.username or url.password or (
        url.scheme != "https" and not (url.scheme == "http" and is_loopback)
    ):
        raise ValueError("Geo deployment endpoints require HTTPS or HTTP loopback.")
    return value


def secret(binding, field):
    value = Path(binding[field]).read_text(encoding="utf-8").strip()
    prefix = binding.get(field + "_key")
    if prefix:
        key, marker, value = value.partition("=")
        if not marker or key != prefix:
            raise ValueError("Geo credential file did not contain the configured key.")
    if not value:
        raise ValueError("Geo credential file is empty.")
    return value


def surreal_connection(binding):
    namespace, database = binding["namespace"], binding["database"]
    headers = {
        "Accept": "application/json",
        "Surreal-NS": namespace,
        "Surreal-DB": database,
        "Surreal-Auth-NS": namespace,
        "Surreal-Auth-DB": database,
    }
    return endpoint(binding, "rpc_url"), headers, (
        binding["username"], secret(binding, "password_file")
    )
