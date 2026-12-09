"""Reproduce the Linode private startup mounts from verified Docker inspect exports."""

import json
import os
from pathlib import Path
import re
import shlex
import sys
from urllib.parse import urlsplit, urlunsplit


APPS = (
    ("logto", "DB_URL", "logto"),
    ("litellm", "DATABASE_URL", "litellm_admin"),
)


def prepare_app(bundle, output, app, dsn_key, database):
    config = json.loads((bundle / "config" / f"{app}.container-inspect.json").read_text())[0]["Config"]
    groups = {"": 0, "0": 0, "root": 0, "0:0": 0, "root:root": 0, "65532:65532": 65532}
    if config["User"] not in groups:
        raise ValueError(f"Mount permissions need review for {app}")
    group = groups[config["User"]]
    env = dict(line.split("=", 1) for line in config["Env"])
    source = urlsplit(env[dsn_key])
    if source.path != "/" + database or "@" not in source.netloc:
        raise ValueError(f"Unexpected database route in {app}")
    userinfo = source.netloc.rsplit("@", 1)[0]
    env[dsn_key] = urlunsplit(source._replace(netloc=userinfo + "@probata-db:5432"))
    argv = (config.get("Entrypoint") or []) + (config.get("Cmd") or [])
    if not argv or any(f"{source.hostname}:5432/{database}" in value for value in argv):
        raise ValueError(f"Review the startup database arguments for {app}")
    env = {key: value for key, value in env.items() if not key.startswith("COOLIFY_")}
    if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) for key in env):
        raise ValueError(f"Unsupported environment name in {app}")
    content = "#!/bin/sh\nset -eu\n"
    content += "".join(f"export {key}={shlex.quote(value)}\n" for key, value in env.items())
    content += f"exec {shlex.join(argv)}\n"
    target = output / f"{app}-start.sh"
    if target.exists():
        if target.read_text() != content:
            raise ValueError(f"Existing mount differs for {app}; stage changes in a separate directory")
    else:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write(content)
    os.chown(target, 0, group)
    os.chmod(target, 0o640 if group else 0o600)
    print(f"Prepared {app} startup mount")


def main():
    logto_only = len(sys.argv) == 4 and sys.argv[1] == "--logto-only"
    if not logto_only and len(sys.argv) != 3:
        raise SystemExit("Usage: prepare-auth-mounts.py [--logto-only] <verified-bundle> <private-output-directory>")
    bundle, output = map(Path, sys.argv[2:] if logto_only else sys.argv[1:])
    if logto_only and not re.fullmatch(r"logto-final-[0-9]{8}T[0-9]{6}Z", bundle.name):
        raise SystemExit("Expected a fresh Logto-only snapshot.")
    output.mkdir(parents=True, mode=0o700, exist_ok=True)
    for app, dsn_key, database in APPS:
        if not logto_only or app == "logto":
            prepare_app(bundle, output, app, dsn_key, database)


if __name__ == "__main__":
    main()
