"""Check the compiler input manifest before assembling a private runtime."""
from hashlib import file_digest
import json
from pathlib import Path
import sys


def verify(component, receipt):
    root = Path(__file__).resolve().parent
    paths = json.loads((root / "inputs.json").read_text())[component]
    inputs = {root / (component + ".Dockerfile")}
    for name in paths:
        source = root.parents[1] / name
        if source.is_file():
            inputs.add(source)
        else:
            inputs.update(p for p in source.rglob("*") if p.is_file())
    expected = {}
    for line in receipt.read_text().splitlines():
        digest, name = line.split("  ", 1)
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or path in expected:
            raise ValueError("Invalid compiler manifest")
        expected[path] = digest
    checked = set()
    for path in sorted(inputs):
        name = path.relative_to(Path.cwd())
        if path.is_symlink() or name not in expected:
            raise ValueError(f"Unbuilt input {name}. Compile a new {component} image.")
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected[name]:
                raise ValueError(f"Changed input {name}. Compile a new {component} image.")
        checked.add(name)
    if set(expected) != checked:
        raise ValueError("Removed inputs. Compile a new image before deployment.")
    print(f"Verified {len(checked)} {component} build inputs")


if __name__ == "__main__":
    verify(sys.argv[1], Path(sys.argv[2]))
