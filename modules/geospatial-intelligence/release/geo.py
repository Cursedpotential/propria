"""Three MCP tools over one typed operation registry."""

import ast, json, sys
from typing import Any
from mcp.server.mcpserver import MCPServer
from pydantic import ValidationError
from registry import OPS, RELEASE
import quality, spatial  # noqa: F401
from library import SKILLS, FILES, ROOT, SkillsExtension
from mcp.types import ToolAnnotations
from typing import Literal

server = MCPServer(
    "geospatial-intelligence", version=RELEASE, extensions=[SkillsExtension()]
)


URI = "ui://geo/workspace.html"
UI = {"visibility": ["app", "model"]}


def hints(title, writes=False):
    return ToolAnnotations(
        title=title,
        readOnlyHint=not writes,
        destructiveHint=writes,
        idempotentHint=not writes,
        openWorldHint=writes,
    )


@server.tool(meta={"ui": UI}, annotations=hints("Find operations, skills and files"))
def geo_code_search(
    query: str = "",
    operation: str | None = None,
    kind: Literal["all", "operations", "skills", "files"] = "all",
) -> dict[str, Any]:
    """Search the registry for exact operation schemas, skills or reference files. Use kind to narrow the response."""

    def matches(value):
        return all(t in value.lower() for t in query.lower().split())

    result = {}
    if kind in ("all", "operations"):
        result["operations"] = [
            s
            for k, (_, _, _, s) in OPS.items()
            if (operation is None or operation == k)
            and matches(k + " " + s["description"])
        ]
    if operation is None and kind in ("all", "skills"):
        result["skills"] = [
            v for k, v in sorted(SKILLS.items()) if matches(k + " " + v["description"])
        ]
    if operation is None and kind in ("all", "files"):
        result["files"] = [dict(path=k) for k in sorted(FILES) if matches(k)]
    return result


@server.tool(
    meta={
        "ui": {**UI, "resourceUri": URI},
        "ui/resourceUri": URI,
        "openai/outputTemplate": URI,
        "openai/ui": {"entrypoints": [{"type": "global"}, {"type": "thread"}]},
    },
    annotations=hints("Geospatial Intelligence"),
)
def geo_open_workspace() -> dict[str, Any]:
    """Open the interactive geospatial data quality workspace, Code Mode editor and skill library."""
    return {"operation": "episodes", "skills": sorted(SKILLS), "version": RELEASE}


@server.resource(
    URI,
    name="Geospatial Intelligence",
    mime_type="text/html;profile=mcp-app",
    meta={
        "ui": {
            "prefersBorder": True,
            "csp": {"connectDomains": [], "resourceDomains": []},
        },
        "openai/ui": {
            "availableDisplayModes": ["inline", "fullscreen"],
            "preferredDisplayMode": "inline",
        },
    },
)
def workspace() -> str:
    return (ROOT / "workspace.html").read_text(encoding="utf-8")


def expose(entry):
    @server.resource(
        entry["uri"],
        name=entry["name"],
        mime_type="text/markdown",
        description=entry["description"],
    )
    def content() -> str:
        return FILES[entry["path"]].read_text(encoding="utf-8")


for entry in SKILLS.values():
    expose(entry)


def program(code, bindings, invoke):
    # Deliberately interpret only bindings, projection, literals and direct geo calls.
    if len(code) > 32768:
        raise ValueError("Program exceeds 32768 characters")
    nodes = ast.parse(code).body
    if not 1 <= len(nodes) <= 20 or not isinstance(nodes[-1], ast.Expr):
        raise ValueError("Use at most 20 statements ending with a result expression")
    env = {"vars": bindings}

    budget = 1000000

    def checked(value):
        nonlocal budget
        budget -= len(json.dumps(value, allow_nan=False))
        if budget < 0:
            raise ValueError("Reduce intermediate results or narrow the batch")
        return value

    def read(n):
        if isinstance(n, ast.Constant) and type(n.value) in (
            str,
            int,
            float,
            bool,
            type(None),
        ):
            return n.value
        if (
            isinstance(n, ast.UnaryOp)
            and isinstance(n.op, ast.USub)
            and isinstance(n.operand, ast.Constant)
            and type(n.operand.value) in (int, float)
        ):
            return -n.operand.value
        if isinstance(n, ast.Name) and n.id in env:
            return checked(env[n.id])
        if isinstance(n, ast.Subscript):
            return read(n.value)[read(n.slice)]
        if isinstance(n, ast.Attribute):
            item = read(n.value)
            if isinstance(item, dict):
                return item[n.attr]
        if isinstance(n, ast.Dict):
            return {read(k): read(v) for k, v in zip(n.keys, n.values)}
        if isinstance(n, ast.List):
            return [read(t) for t in n.elts]
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id == "geo"
            and not n.args
        ):
            if any(k.arg is None for k in n.keywords) or len(
                {k.arg for k in n.keywords}
            ) != len(n.keywords):
                raise ValueError("Pass distinct named arguments")
            return invoke(n.func.attr, {k.arg: read(k.value) for k in n.keywords})
        raise ValueError(
            "Use geo.name(key=value), vars.key, field projection and JSON-like literals"
        )

    for stmt in nodes[:-1]:
        if (
            not isinstance(stmt, ast.Assign)
            or len(stmt.targets) != 1
            or not isinstance(stmt.targets[0], ast.Name)
            or stmt.targets[0].id in ("vars", "geo")
        ):
            raise ValueError("Only simple name bindings before final expression")
        env[stmt.targets[0].id] = read(stmt.value)
    return read(nodes[-1].value)


@server.tool(meta={"ui": UI}, annotations=hints("Run geospatial Code Mode", writes="query" in OPS))
def geo_code_execute(
    operation: str | None = None,
    arguments: dict[str, Any] | None = None,
    code: str | None = None,
    vars: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute operations including writes where supported. Earlier writes may persist if a later step fails. Compose calls, e.g. r=geo.ndvi(red=vars.r,nir=0.6) followed by a newline and r.ndvi."""
    trace = []

    def invoke(name, data):
        if name not in OPS:
            raise ValueError(
                "Unknown operation. Discover exact names with geo_code_search"
            )
        fn, params, result, spec = OPS[name]
        if not spec["available"]:
            raise ValueError(
                "Missing optional dependency. Include uv extra(s) "
                + ", ".join(spec["extras"])
            )
        args = params.model_validate(data)
        trace.append(
            dict(
                operation=name,
                settings=({"name": args.name} if name == "query" else args.model_dump(mode="json")),
                versions=spec["versions"],
                release=spec["release"],
            )
        )
        return result.model_validate(fn(args)).model_dump(mode="json")

    try:
        if operation and code is None and vars is None:
            value = invoke(operation, arguments or {})
        elif code and operation is None and arguments is None:
            value = program(code, vars or {}, invoke)
            if not trace:
                raise ValueError("Include a registered operation")
        else:
            raise ValueError("Choose operation with arguments or code with vars")
        if len(json.dumps([value, trace], allow_nan=False)) > 52000:
            raise ValueError(
                "Result too large. Writes may already have committed. Check the database before retrying. Narrow the projection."
            )
        return dict(ok=True, result=value, steps=trace)
    except ValidationError as err:
        return dict(
            ok=False,
            error="Check operation schema",
            details=err.errors(
                include_url=False, include_context=False, include_input=False
            ),
        )
    except Exception as err:
        return dict(
            ok=False,
            error=type(err).__name__,
            details=str(err)[:500],
            hint="Inspect geo_code_search and verify CRS, field names, units and dependencies",
        )


if __name__ == "__main__":
    if "--catalog" in sys.argv:
        print(json.dumps(geo_code_search(), indent=2))
    else:
        server.run(transport="streamable-http" if "--http" in sys.argv else "stdio")
