"""Prepare a local raw-Git tar and manifest; never contact or allocate on Linux."""
import argparse
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path, PurePosixPath
from common import digest, write_new

COMMIT = "834584cbc1b91f75ef66079b03442fef394affcb"
PREFIX = "modules/Probata/probata/modules/workbench/"


def prepare(repo, output):
    """Read pinned Git objects, preserving raw bytes/modes, into new local artifacts."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    listing = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-r", "-z", COMMIT, "--", PREFIX])
    entries = []
    with tarfile.open(output / "source.tar", "x", format=tarfile.PAX_FORMAT) as archive:
        for record in listing.split(b"\0"):
            if not record:
                continue
            meta, encoded_path = record.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            path = encoded_path.decode("utf-8")
            if kind != "blob" or mode not in {"100644", "100755", "120000"}:
                raise ValueError(f"unsupported Git object: {path}")
            if not path.startswith(PREFIX) or ".." in PurePosixPath(path).parts:
                raise ValueError("unsafe source path")
            data = subprocess.check_output(["git", "-C", str(repo), "cat-file", "blob", oid])
            info = tarfile.TarInfo(path)
            info.uid = info.gid = 1000
            info.mtime = 0
            info.mode = 0o755 if mode == "100755" else 0o644
            if mode == "120000":
                target = data.decode("utf-8")
                if PurePosixPath(target).is_absolute() or ".." in PurePosixPath(target).parts:
                    raise ValueError("source link requires separate review")
                info.type = tarfile.SYMTYPE
                info.linkname = target
                archive.addfile(info)
            else:
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
            entries.append(dict(path=path, mode=mode, git_blob=oid, size=len(data), sha256=hashlib.sha256(data).hexdigest()))
    if len(entries) != 654 or sum(e["size"] for e in entries) != 17787788:
        raise ValueError("pinned source inventory changed")
    manifest = dict(commit=COMMIT, prefix=PREFIX, archive_sha256=digest(output / "source.tar"),
                    archive_bytes=(output / "source.tar").stat().st_size, files=entries)
    write_new(output / "source-manifest.json", manifest)
    print(json.dumps({k: v for k, v in manifest.items() if k != "files"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    prepare(args.repo, args.output)
