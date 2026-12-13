# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.27.0"]
# ///

import json
from pathlib import Path

from mcp.server.fastmcp import FastMCP

bundle = Path(__file__).resolve().parent / "seafile-pro-development"
manifest = json.loads((bundle / "plugin.json").read_text(encoding="utf-8"))
pages = {
    file.relative_to(bundle).as_posix(): file.read_text(encoding="utf-8")
    for file in sorted((bundle / "skills").rglob("*.md"))
}
mcp = FastMCP("seafile-pro")


@mcp.tool()
def seafile_docs(query: str = "", page: str = "") -> dict:
    """List Seafile Pro skills, search their runbooks, or return one Markdown page by path."""
    if page:
        if page not in pages:
            raise ValueError(f"Unknown documentation page: {page}")
        return {"version": manifest["version"], "page": page, "markdown": pages[page]}

    terms = query.casefold().split()
    matches = []
    for name, markdown in pages.items():
        if not terms and not name.endswith("/SKILL.md"):
            continue
        if terms and not all(term in f"{name}\n{markdown}".casefold() for term in terms):
            continue
        heading = next(line[2:] for line in markdown.splitlines() if line.startswith("# "))
        matches.append({"page": name, "title": heading})
    return {"version": manifest["version"], "pages": matches}


if __name__ == "__main__":
    mcp.run(transport="stdio")
