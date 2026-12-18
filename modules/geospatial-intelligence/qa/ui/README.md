# Workspace browser acceptance

Run on the devbox from the task directory with the locked release virtual environment installed, and with Playwright plus Chromium available from the pinned QA tile package. The harness starts the actual release MCP server over stdio via the MCP Python client SDK. A loopback host forwards JSON-RPC iframe tool calls to that session. No analytical result or catalog entry is stubbed.

    node qa/ui/browser.mjs

The test covers the default fixture, editing arguments, gap timeline rendering, Code Mode with bound variables and a projected scalar, reading every registered skill, reading a shared reference, filtering the library, conditional deployment selector visibility, and a 390 px layout. The private connection path requires a configured deployment. The browser harness does not initiate connections to private endpoints.

Run `npm ci` and `npx playwright install chromium` in qa/tiles first.
