"""Prepare the scoped Logto role export for a PostgreSQL 18 restore."""

import os
from pathlib import Path
import re
import sys


IDENTIFIER = r'"(?:[^"]|"")+"|[a-z_][a-z0-9_]*'
DOLLAR_TAG = "$propria_role_restore$"


def ensure_role(identifier):
    name = identifier[1:-1].replace('""', '"') if identifier.startswith('"') else identifier
    literal = "'" + name.replace("'", "''") + "'"
    return (
        f"DO {DOLLAR_TAG} BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = {literal}) "
        f"THEN CREATE ROLE {identifier}; END IF; END {DOLLAR_TAG};"
    )


def logto_roles(source):
    bootstrap = re.findall(
        rf"^ALTER ROLE ({IDENTIFIER}).*\bSUPERUSER\b", source, re.M
    )
    if len(bootstrap) != 1:
        raise ValueError("The Logto export must contain its original bootstrap role")
    updated, roles = re.subn(
        rf"^CREATE ROLE ({IDENTIFIER});$",
        lambda match: ensure_role(match.group(1)),
        source,
        flags=re.M,
    )
    if roles < 1:
        raise ValueError("The Logto export did not contain role definitions")
    updated, grants = re.subn(
        r"^(GRANT .*) GRANTED BY " + re.escape(bootstrap[0]) + r";$",
        r"\1;",
        updated,
        flags=re.M,
    )
    return updated, roles, grants


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: prepare-auth-roles.py <verified-logto-final-bundle> <private-output-file>")
    bundle, output = map(Path, sys.argv[1:])
    if not re.fullmatch(r"logto-final-[0-9]{8}T[0-9]{6}Z", bundle.name):
        raise SystemExit("Only a fresh Logto-only snapshot is eligible for restore.")
    if (bundle / "litellm_admin.dump").exists() or (bundle / "litellm_admin-role.sql").exists():
        raise SystemExit("Rejecting a paired snapshot. LiteLLM is authoritative on Linode.")
    logto, roles, grants = logto_roles((bundle / "logto-roles.sql").read_text())
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(logto.rstrip() + "\n")
    print(f"Prepared {roles} Logto roles, mapping {grants} historical grantors.")


if __name__ == "__main__":
    main()
