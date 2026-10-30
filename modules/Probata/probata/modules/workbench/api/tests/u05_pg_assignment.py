"""Offline validation for explicitly assigned U05 synthetic PostgreSQL targets."""
import json
import re
from pathlib import Path

def load_assignment(path):
    """Validate explicit U05 target/ownership metadata without connecting or reading secrets.

    Inputs: parent-created JSON path. Output: validated assignment; invalid data fails.
    Effects: reads that file only. Use before either setup or repository connections.
    """
    target = json.loads(Path(path).read_text(encoding="utf-8"))
    required = {"owner", "owner_chat", "authorization", "target_id", "host", "port", "database",
                "setup_role", "read_role", "context_schema", "working_schema",
                "setup_password_file", "read_password_file", "expected_server_address"}
    if not isinstance(target, dict) or set(target) != required:
        raise ValueError("an exact, complete U05 assignment is required")
    if target["owner"] != "U05" or target["owner_chat"] != "01a13a49-2627-7e40-809e-7d71d43177b6":
        raise ValueError("assignment must identify U05 and its parent owner")
    if target["authorization"] != "U05 retained SMS synthetic PostgreSQL verification":
        raise ValueError("explicit synthetic verification authorization is required")
    if type(target["port"]) is not int or not 1 <= target["port"] <= 65535:
        raise ValueError("explicit valid port is required")
    for key in required - {"port"}:
        if not isinstance(target[key], str) or not target[key].strip():
            raise ValueError("assignment fields must be nonempty strings")
    for key in ("host", "database", "setup_role", "read_role", "context_schema", "working_schema"):
        if "u11" in target[key].lower() or target[key].lower() == "postgres":
            raise ValueError("no U11 or postgres fallback is permitted")
    for key in ("setup_role", "read_role", "context_schema", "working_schema"):
        if not re.fullmatch(r"wb_u05_[a-z0-9_]{1,48}", target[key]):
            raise ValueError("roles and schemas must be explicitly U05 owned")
    if target["setup_role"] == target["read_role"] or target["context_schema"] == target["working_schema"]:
        raise ValueError("setup/read roles and context/working schemas must be distinct")
    for key in ("setup_password_file", "read_password_file"):
        if not Path(target[key]).is_absolute():
            raise ValueError("password references must be absolute paths")
    return target


def bind_schemas(sql, target):
    """Bind validated U05 schema identifiers; return SQL without executing it."""
    return sql.replace("wb_u05_context.", target["context_schema"] + ".").replace(
        "wb_u05_working.", target["working_schema"] + ".")


