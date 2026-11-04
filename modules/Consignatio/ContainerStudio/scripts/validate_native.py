"""Fail-closed real-engine gate; run from the source checkout after installation."""
from importlib import metadata
from pathlib import Path
import os
import subprocess
import sys


def main() -> int:
    for name in ('surrealdb', 'surrealdb-embedded'):
        try:
            actual = metadata.version(name)
        except metadata.PackageNotFoundError:
            print(f'BLOCKED: missing {name}. Install .[embedded,ui,test].', file=sys.stderr)
            return 2
        if actual != '3.0.0b10':
            print(f'BLOCKED: {name} is {actual}; expected 3.0.0b10.', file=sys.stderr)
            return 2
    root = Path(__file__).resolve().parents[1]
    return subprocess.run(
        [sys.executable, '-m', 'pytest', '-q', '-s', 'tests/test_native_surrealkv.py'],
        cwd=root, env={**os.environ, 'PYTHONPATH':str(root/'src')}, check=False,
    ).returncode


if __name__ == '__main__':
    raise SystemExit(main())
