"""Project the two Think launchers for the registered private graph app only."""

import importlib.util
from pathlib import Path

from patch_docstore_picker import replace_once


def patch(package: Path) -> None:
    path = package / "services/mcp_apps.py"
    source = path.read_text(encoding="utf-8")
    updated = replace_once(
        source,
        '    if docstore_picker:\n'
        '        meta["openai/ui"] = {"entrypoints": [{"type": "thread"}]}\n',
        '    if docstore_picker:\n'
        '        meta["openai/ui"] = {"entrypoints": [{"type": "thread"}]}\n'
        '    elif (gateway_id == "8c6f65b984844ec0aae5c7b151bb787a"\n'
        '          and payload.get("name") == "think-private-upstream-graph-open"\n'
        '          and resource_uri == "ui://think/graph.html"):\n'
        '        meta["openai/ui"] = {"entrypoints": [{"type": "global"}, {"type": "thread"}]}\n',
    )
    compile(updated, str(path), "exec")
    path.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    spec = importlib.util.find_spec("mcpgateway")
    if spec is None or spec.origin is None:
        raise RuntimeError("Cannot find the installed ContextForge package")
    patch(Path(spec.origin).parent)
