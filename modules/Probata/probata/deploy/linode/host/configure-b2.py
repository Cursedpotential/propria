#!/usr/bin/env python3
"""Create the host's private B2 rclone config from the existing application secret."""
import json
import os
from pathlib import Path

source = Path("/data/probata/secrets/casebible-b2.json")
target = Path("/etc/rclone/b2.conf")
secret = json.loads(source.read_text())
options = {
    "type": "s3",
    "provider": "Other",
    "env_auth": "false",
    "access_key_id": secret["access_key_id"],
    "secret_access_key": secret["secret_access_key"],
    "endpoint": secret["endpoint_url"],
    "region": secret["region"],
    "no_check_bucket": "true",
}
if any("\n" in value or "\r" in value for value in options.values()):
    raise ValueError("A B2 configuration value contains a newline")
body = "[b2]\n" + "".join(f"{key} = {value}\n" for key, value in options.items())
target.parent.mkdir(parents=True, exist_ok=True)
temporary = target.with_name(target.name + ".new")
fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as stream:
    stream.write(body)
os.chmod(temporary, 0o600)
os.replace(temporary, target)
print("Private B2 configuration written.")
