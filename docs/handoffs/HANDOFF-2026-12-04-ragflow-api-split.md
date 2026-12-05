# RAGFlow API split handoff

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c

- **DEAD** — Keep the current retired systems out of the integration. [System register](../DEAD-PIVOTED.md)
- **PIVOTED** — RAGFlow is the application basis. The source split now provides an independent React/Vite donor and a separate Go backend donor. [Donor register](../DONORS.md)
- **RULINGS** — One Platform API and a Go agent per application section, with Propria's existing custom workflows, libraries and services. The API-first split and audit were requested on December 4. Verbatim owner messages were read back in Engram `conv_t3VeXlqb3pDYYi0Oe2yPK`.
- **UNCOMMITTED** — This increment concerns the source audit and donor packaging. Prior unrelated Claude extraction SQL experiments remain in the shared checkout.
- **BLOCKED ON OWNER** — None for the audit and donor split. Continue under the existing Platform API contract. The Chats plan describes passage search, exact reopening and indexing coverage. The corresponding operation paths and types still need to be specified in the same OpenAPI before consumer wiring.

The two licensed source trees and cross-application audit are on main at `3fbf68655`. The source is pinned to upstream `551ef9272a37521f63714d41e73371af0c07e9fe`. Both donors built independently on the VPS devbox. The frontend produced `web/dist/index.html`, and the native Go backend produced the server and CLI binaries. The server's help command verified its process modes. Thirty pinned upstream references and 28 local audit/guide links resolved. See the audit for the build evidence and open integration checks.

Use the [API integration audit](../reviews/2026-12-04-ragflow-platform-api-audit.md) for the exact call chains and conflicts. Start the approved application implementation with one real source, eligible P2 chunk IDs, scoped lexical/vector retrieval, and exactly pinned source reopening through the shared API. The existing [native Chats API receipt](HANDOFF-2026-12-03-chats-graphrag-go-agent.md#native-conversation-api-acceptance) proves direct conversation reads. Continue integration under the existing [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22), [TASK-11](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-11), and [donor source audit](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-71) lanes.
