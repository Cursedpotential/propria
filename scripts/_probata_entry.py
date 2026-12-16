"""Keep the original root script file, module identity, arguments and relative paths."""
from pathlib import Path


def run_script(namespace):
    entry = Path(namespace["__file__"]).resolve()
    owner = Path(__file__).resolve().parents[1] / "modules" / "Probata" / "probata" / "scripts" / entry.name
    # Executing in the caller module keeps imports, dataclasses and __main__ behavior intact.
    code = compile(owner.read_bytes(), str(owner), "exec", dont_inherit=True)
    exec(code, namespace)
