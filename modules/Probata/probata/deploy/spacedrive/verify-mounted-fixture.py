"""Exercise the retained public Holdings package through the real daemon."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener


MANIFEST = {
    "SHA256SUMS": (177, "5ba49bd15d8e2ab42818b2ddf142f93c33d954b96ccab4382d153b8e9e438d0a"),
    "docs/README.md": (14_854, "9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79"),
    "sd-server-linux-x86_64.tar.gz": (
        19_439_662,
        "1faa857b474f1f41d6a77b1a0f530b88d2e2ea674a7e400aea2371534c811ef6",
    ),
}
ARCHIVE = "sd-server-linux-x86_64.tar.gz"
RANGE_SHA256 = "7ea0c02d57f37e62e014b6ef33781112d81d402dd667db24fa7c2c4728a777f6"


def cli_json(args, *command):
    command = [str(args.cli), "--data-dir", str(args.data_dir), "--format", "json", *command]
    return json.loads(subprocess.check_output(command, timeout=30))


def verify_provider(args, root, source):
    if not source["attached"]:
        raise ValueError(f"Spacedrive source is detached at {root}")
    files = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    if files != MANIFEST.keys():
        raise ValueError(f"Fixture membership differs at {root}")
    for relative, (size, sha256) in MANIFEST.items():
        path = root / relative
        with path.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
        if path.stat().st_size != size or actual != sha256:
            raise ValueError(f"Fixture bytes differ at {path}")

    search = cli_json(args, "search", "content", "indexing", str(root))
    if search["pending_files"] or [hit["path"] for hit in search["hits"]] != ["docs/README.md"]:
        raise ValueError(f"Spacedrive search differs at {root}")
    key = {"Physical": {"device_slug": args.device_slug, "path": str(root / ARCHIVE)}}
    stream = cli_json(args, "op", "files.stream_url", "--json", json.dumps({"path": key}))
    url = stream["url"]
    if urlsplit(url).hostname not in {"127.0.0.1", "::1", "localhost"}:
        raise ValueError("Expected a loopback Spacedrive stream")
    request = Request(url, headers={"Range": "bytes=4096-4351"})
    with build_opener(ProxyHandler({})).open(request, timeout=15) as response:
        data = response.read(257)
        if response.status != 206 or response.headers["Content-Range"] != "bytes 4096-4351/19439662":
            raise ValueError(f"Spacedrive returned an unexpected range at {root}")
    if len(data) != 256 or hashlib.sha256(data).hexdigest() != RANGE_SHA256:
        raise ValueError(f"Spacedrive range bytes differ at {root}")
    return {
        "source_id": source["id"],
        "members": len(MANIFEST),
        "bytes": sum(size for size, _ in MANIFEST.values()),
        "search_hit": search["hits"][0]["path"],
        "range_sha256": RANGE_SHA256,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", required=True, type=Path)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--device-slug", required=True)
    parser.add_argument("--b2-root", required=True, type=Path)
    parser.add_argument("--drive-root", required=True, type=Path)
    args = parser.parse_args()
    sources = {Path(source["root"]): source for source in cli_json(args, "sources", "list")}
    roots = {"b2": args.b2_root.resolve(strict=True), "drive": args.drive_root.resolve(strict=True)}
    if roots["b2"] == roots["drive"]:
        parser.error("B2 and Drive require distinct source roots")
    receipt = {
        provider: verify_provider(args, root, sources[root]) for provider, root in roots.items()
    }
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
