"""Run against the built ContextForge image before switching the existing gateway."""

import os
import secrets
import unittest
from unittest.mock import patch

# The gateway validates settings on import. Keep test credentials process-local.
def load_projection():
    fields = ("JWT_SECRET_KEY", "AUTH_ENCRYPTION_SECRET", "PLATFORM_ADMIN_PASSWORD",
              "DEFAULT_USER_PASSWORD", "BASIC_AUTH_PASSWORD")
    with patch.dict(os.environ, {field: "Aa1!" + secrets.token_urlsafe(48) for field in fields}):
        from mcpgateway.services import mcp_apps
    return mcp_apps


mcp_apps = load_projection()

THINK_GATEWAY = "8c6f65b984844ec0aae5c7b151bb787a"
TOOL = "think-private-upstream-graph-open"
RESOURCE = "ui://think/graph.html"


def project(gateway=THINK_GATEWAY, name=TOOL, uri=RESOURCE, enabled=True):
    descriptor = {"name": name}
    metadata = {mcp_apps.MCP_UI_EXTENSION: {"resourceUri": uri}}
    with patch.object(mcp_apps, "mcp_apps_enabled", return_value=enabled):
        mcp_apps.apply_tool_meta(descriptor, metadata, gateway_id=gateway)
    return descriptor.get("_meta", {})


class ThinkLaunchTests(unittest.TestCase):
    def test_registered_app(self):
        projected = project()
        self.assertEqual(projected["ui"]["resourceUri"], RESOURCE)
        self.assertEqual(projected["ui"]["visibility"], ["model"])
        self.assertEqual(projected["openai/ui"]["entrypoints"], [{"type": "global"}, {"type": "thread"}])

    def test_other_apps_and_tools(self):
        for kwargs in ({"gateway": "other"}, {"name": "other-open"}, {"uri": "ui://other/view"}):
            with self.subTest(**kwargs):
                self.assertNotIn("openai/ui", project(**kwargs))
        self.assertEqual(project(enabled=False), {})

    def test_docstore_unchanged(self):
        projected = project(mcp_apps.DOCSTORE_GATEWAY_ID, "docstore-open", mcp_apps.DOCSTORE_PICKER_URI, False)
        self.assertEqual(projected["openai/ui"]["entrypoints"], [{"type": "thread"}])


if __name__ == "__main__":
    unittest.main()
