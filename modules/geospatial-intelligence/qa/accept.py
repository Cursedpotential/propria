"""Launch exactly the MCP configuration from a supplied plugin root."""

import json, asyncio, sys, pathlib
from mcp import Client, StdioServerParameters


async def main(root):
    manifest = json.loads((root / ".codex-plugin/plugin.json").read_text())
    skills = sorted(p.parent.name for p in root.rglob("SKILL.md"))
    print("entry points", skills)
    assert len(skills) == 6
    config = json.loads(
        (root / manifest["mcpServers"]).read_text().replace("${PLUGIN_ROOT}", str(root))
    )
    server = config["mcpServers"]["geospatial-intelligence"]
    async with Client(
        StdioServerParameters(command=server["command"], args=server["args"]),
        read_timeout_seconds=100,
    ) as client:
        names = [item.name for item in (await client.list_tools()).tools]
        print("tools", names)
        assert sorted(names) == ["geo_code_execute", "geo_code_search", "geo_open_workspace"]
        result = await client.call_tool("geo_code_search", {"operation": "episodes"})
        assert not result.is_error, result
        data = result.structured_content
        spec = data["operations"][0]
        print("discovered", spec["name"], spec["versions"], spec["available"])
        received = await client.call_tool("geo_code_execute", spec["example"])
        print("executed", received.structured_content)
        c = received.structured_content["result"]["clusters"][0]
        assert (
            c["span_s"] == 86520
            and c["supported_s"] == 240
            and c["continuous_s"] is None
        )
        all_ops = (await client.call_tool("geo_code_search", {})).structured_content[
            "operations"
        ]
        for op in all_ops:
            data = (
                await client.call_tool("geo_code_execute", op["example"])
            ).structured_content
            assert data["ok"], data
            print("call", op["name"], "PASS")
        composed = (
            await client.call_tool(
                "geo_code_execute",
                dict(code="a=geo.ndvi(red=vars.r,nir=0.6)\na.ndvi", vars={"r": 0.2}),
            )
        ).structured_content
        assert abs(composed["result"] - 0.5) < 1e-12
        print("bound result", composed)


asyncio.run(main(pathlib.Path(sys.argv[1]).resolve()))
