"""Project the existing Docstore picker metadata without enabling global MCP Apps."""

import importlib.util
from pathlib import Path


def replace_once(source: str, before: str, after: str) -> str:
    if source.count(before) != 1:
        raise RuntimeError(f"ContextForge source changed near {before.splitlines()[0]}")
    return source.replace(before, after, 1)


def patch(package: Path) -> None:
    changes = {
        "services/mcp_apps.py": (
            (
                'def apply_tool_meta(payload: Dict[str, Any], extension_metadata: Optional[Dict[str, Any]]) -> None:\n'
                '    """Project MCP Apps metadata into MCP tool descriptor _meta."""\n'
                '    if not mcp_apps_enabled():\n'
                '        return\n'
                '    ui = mcp_ui_metadata(extension_metadata)\n'
                '    resource_uri = ui.get("resourceUri") or ui.get("resource_uri")\n'
                '    if not resource_uri:',
                'DOCSTORE_GATEWAY_ID = "fd1736a804ea4dea94e672cd51b8b2af"\n'
                'DOCSTORE_PICKER_URI = "ui://propria-docstore/picker.html"\n'
                '\n\n'
                'def apply_tool_meta(\n'
                '    payload: Dict[str, Any], extension_metadata: Optional[Dict[str, Any]], *, gateway_id: Optional[str] = None\n'
                ') -> None:\n'
                '    """Project MCP Apps metadata into MCP tool descriptor _meta."""\n'
                '    ui = mcp_ui_metadata(extension_metadata)\n'
                '    resource_uri = ui.get("resourceUri") or ui.get("resource_uri")\n'
                '    docstore_picker = (\n'
                '        gateway_id == DOCSTORE_GATEWAY_ID\n'
                '        and payload.get("name") == "docstore-open"\n'
                '        and resource_uri == DOCSTORE_PICKER_URI\n'
                '    )\n'
                '    if not resource_uri or not (docstore_picker or mcp_apps_enabled()):',
            ),
            (
                '    ui_meta["resourceUri"] = resource_uri\n',
                '    ui_meta["resourceUri"] = resource_uri\n'
                '    if docstore_picker:\n'
                '        meta["openai/ui"] = {"entrypoints": [{"type": "thread"}]}\n',
            ),
            (
                'def apply_resource_meta(payload: Dict[str, Any], extension_metadata: Optional[Dict[str, Any]]) -> None:\n'
                '    """Project known UI resource metadata into MCP resource payload _meta."""\n'
                '    if not mcp_apps_enabled():\n'
                '        return\n'
                '    ui = mcp_ui_metadata(extension_metadata)\n'
                '    if not ui:',
                'def apply_resource_meta(\n'
                '    payload: Dict[str, Any], extension_metadata: Optional[Dict[str, Any]], *, gateway_id: Optional[str] = None\n'
                ') -> None:\n'
                '    """Project known UI resource metadata into MCP resource payload _meta."""\n'
                '    ui = mcp_ui_metadata(extension_metadata)\n'
                '    docstore_picker = (\n'
                '        gateway_id == DOCSTORE_GATEWAY_ID\n'
                '        and payload.get("uri") == DOCSTORE_PICKER_URI\n'
                '        and bool(ui.get("csp"))\n'
                '        and bool(ui.get("sandbox"))\n'
                '    )\n'
                '    if not ui or not (docstore_picker or mcp_apps_enabled()):',
            ),
        ),
        "transports/streamablehttp_transport.py": (
            (
                'apply_tool_meta(payload, getattr(tool, "extension_metadata", None))',
                'apply_tool_meta(payload, getattr(tool, "extension_metadata", None), gateway_id=getattr(tool, "gateway_id", None))',
            ),
            (
                'apply_resource_meta(payload, getattr(resource, "extension_metadata", None))',
                'apply_resource_meta(payload, getattr(resource, "extension_metadata", None), gateway_id=getattr(resource, "gateway_id", None))',
            ),
        ),
        "services/resource_service.py": (
            (
                'meta_payload: Dict[str, Any] = {}\n'
                '                    apply_resource_meta(meta_payload, resource_db.extension_metadata)',
                'meta_payload: Dict[str, Any] = {"uri": resource_db.uri}\n'
                '                    apply_resource_meta(meta_payload, resource_db.extension_metadata, gateway_id=resource_db.gateway_id)',
            ),
        ),
        "main.py": (
            (
                'apply_tool_meta(payload, extension_metadata)',
                'apply_tool_meta(payload, extension_metadata, gateway_id=data.get("gatewayId") or getattr(tool, "gateway_id", None))',
            ),
        ),
    }

    patched = {}
    for relative, replacements in changes.items():
        path = package / relative
        source = path.read_text(encoding="utf-8")
        for before, after in replacements:
            source = replace_once(source, before, after)
        compile(source, str(path), "exec")
        patched[path] = source
    for path, source in patched.items():
        path.write_text(source, encoding="utf-8")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        package = Path(sys.argv[1])
    else:
        spec = importlib.util.find_spec("mcpgateway")
        if spec is None or spec.origin is None:
            raise RuntimeError("Cannot find the installed ContextForge package")
        package = Path(spec.origin).parent
    patch(package)
