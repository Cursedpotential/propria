"""Seal local preparation inputs without uploading or executing any Linux job."""
import json
from pathlib import Path
from common import digest, write_new


def seal(root):
    """Create one new manifest binding every input, including the raw source archive."""
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("preparation inputs must not be symlinks")
        if path.is_file():
            name = path.relative_to(root).as_posix()
            if name == "plan-seal.json" or "__pycache__" in path.parts:
                raise ValueError("existing seal or bytecode requires a separate reviewed preparation")
            files[name] = digest(path)
    write_new(root / "plan-seal.json", dict(schema="u05-preparation-seal/v1", files=files))
    print(json.dumps(dict(plan_sha256=digest(root / "plan-seal.json"), files=len(files),
                         input_bytes=sum((root / name).stat().st_size for name in files))))


if __name__ == "__main__":
    seal(Path(__file__).resolve().parent)
