"""Forward browser-harness tool calls to an actual stdio MCP session."""
import asyncio
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    root = Path(__file__).resolve().parents[2] / "release"
    server = StdioServerParameters(command=sys.executable, args=[str(root / "geo.py")], cwd=str(root))
    async with stdio_client(server) as streams, ClientSession(*streams) as session:
        await session.initialize()
        while line := await asyncio.to_thread(sys.stdin.readline):
            request = json.loads(line)
            try:
                result = await session.call_tool(request["name"], request["args"])
                packet = {"result": result.model_dump(mode="json", by_alias=True)}
            except Exception as error:
                packet = {"error": str(error)}
            print(json.dumps({"id": request["id"], **packet}), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
