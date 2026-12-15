"""Read undecided exchanges from the exact SBV cache that produced the index."""
import json
import sqlite3
from contextlib import closing
from glob import escape
from pathlib import Path


def cached_sources(root: str) -> set[str]:
    """Only completed, still available SBV caches are review candidates."""
    sources = set()
    for path in Path(root).glob("*.sqlite"):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
                source, = db.execute("SELECT value FROM cache_meta WHERE key = 'source'").fetchone()
                sources.add(source.rsplit("@", 1)[0])
        except sqlite3.OperationalError:
            if path.exists():
                raise
    return sources


def add_previews(root: str, key: str, index: dict) -> None:
    pending = {t["thread_key"]: t for t in index["threads"] if t.get("decision") == "review"}
    for path in Path(root).glob(escape(Path(key).name) + "-*.sqlite"):
        if path.is_symlink() or not path.is_file():
            continue
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            meta = dict(db.execute("SELECT key, value FROM cache_meta"))
            if (meta["source"] != index["source"] or meta["built_at"] != index["built_at"]
                    or json.loads(meta["own_lines"]) != index["own_lines"]):
                continue
            for thread_key, thread in pending.items():
                rows = db.execute(
                    "SELECT row_data FROM cache_row WHERE thread_key = ? AND kind = 'messages' ORDER BY ordinal",
                    (thread_key,),
                )
                messages = [{field: row.get(field) for field in ("date", "type", "body", "record_type", "sender")}
                            for row in map(lambda record: json.loads(record[0]), rows)]
                thread["preview"] = sorted(messages, key=lambda message: message["date"] or 0)
            return
