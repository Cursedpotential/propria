"""Repoint local MCP client configs from the tool-runner short addresses to the per-server ContextForge hosts.

Edits are exact-string replacements so the files keep their formatting. Dry run without --apply.
"""
import re, sys, pathlib

APPLY = "--apply" in sys.argv
HOST = "https://{}.mcp.mitechconsult.com/mcp"
MAP = {  # old short address -> new host
    "https://mcp.mitechconsult.com/context7/mcp": HOST.format("context7"),
    "https://mcp.mitechconsult.com/n8n-docs/mcp": HOST.format("n8n-docs"),
    "https://mcp.mitechconsult.com/n8n/mcp": HOST.format("n8n"),
    "https://mcp.mitechconsult.com/cloudflare-docs/mcp": HOST.format("cloudflare-docs"),
    "https://mcp.mitechconsult.com/glide/mcp": HOST.format("glide"),
    "https://mcp.mitechconsult.com/dev-docs/mcp": HOST.format("dev-docs"),
    "https://mcp.mitechconsult.com/surrealdb/mcp": HOST.format("surrealdb"),
    "https://mcp.mitechconsult.com/storage/mcp": HOST.format("surrealdb"),
    "https://mcp.mitechconsult.com/coolify/mcp": HOST.format("coolify"),
    "https://mcp.mitechconsult.com/admin/mcp": HOST.format("coolify"),
    "https://mcp.mitechconsult.com/memsearch/mcp": HOST.format("memsearch"),
    "https://mcp.mitechconsult.com/court/mcp": HOST.format("court"),
    "https://mcp.mitechconsult.com/search/mcp": HOST.format("search"),
    "https://mcp.mitechconsult.com/platform/mcp": HOST.format("advocatio"),
    "https://mcp.mitechconsult.com/advocatio/mcp": HOST.format("advocatio"),
    "https://mcp.mitechconsult.com/atomic/mcp": HOST.format("tools"),
    "https://mcp.mitechconsult.com/processing/mcp": HOST.format("tools"),
    "https://mcp.mitechconsult.com/codex/mcp": HOST.format("codex"),
    "https://mcp.mitechconsult.com/docstore/mcp": HOST.format("docstore"),
    # raw server addresses in ~/.claude.json
    "https://mcp.mitechconsult.com/servers/c961807d29e24cd790987ff05d940e7c/mcp": HOST.format("n8n"),
    "https://mcp.mitechconsult.com/servers/e6bf594590134686a2f10990c244f97b/mcp": HOST.format("dev-docs"),
}
FILES = [pathlib.Path.home() / ".codex/config.toml", pathlib.Path.home() / ".claude.json",
         pathlib.Path("E:/AI_Workspace/plugins/plugins/propria-docstore/.mcp.json")]
for f in FILES:
    raw = f.read_bytes()
    text = raw.decode("utf-8")
    new = text
    for old, repl in MAP.items():
        new = new.replace(old, repl)
    if f.name == "config.toml":
        # The /mcp hub block (contextforge-propria): the hub server is retired with the propria virtual server.
        new = re.sub(r"\[mcp_servers\.contextforge-propria\]\n(?:(?!\[)[^\n]*\n)*", "", new)
    changed = sum(1 for a, b in zip(text.splitlines(), new.splitlines()) if a != b) + abs(len(text.splitlines()) - len(new.splitlines()))
    print(f"{f}: {changed} changed lines")
    if APPLY and new != text:
        f.write_bytes(new.encode("utf-8"))
print("applied" if APPLY else "dry run")
