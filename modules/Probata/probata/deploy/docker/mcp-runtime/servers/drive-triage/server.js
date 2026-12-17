import express from "express";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { z } from "zod";
import {
  listAuthenticatedAccounts,
  startDriveIndex,
  getIndexStatus,
  rankDuplicates,
  getTriageBatch,
  inspectSuspectActivity,
  createFolderAndMove,
  quarantineFlaggedFiles,
  exportNdjson
} from "./drive-core.js";

const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.HOST || "127.0.0.1";
const MCP_AUTH_TOKEN = process.env.MCP_AUTH_TOKEN || "";

function jsonResult(data) {
  return { content: [{ type: "text", text: JSON.stringify(data, null, 2) }] };
}

function errorResult(err) {
  return {
    content: [{ type: "text", text: `Error: ${err?.message || String(err)}` }],
    isError: true
  };
}

function createMcpServer() {
  const server = new McpServer({
    name: "drive-triage-mcp",
    version: "1.0.0"
  });

  server.registerTool(
    "list_accounts",
    {
      description: "List all authenticated Google account aliases available for Drive triage.",
      inputSchema: {}
    },
    async () => {
      try {
        return jsonResult(await listAuthenticatedAccounts());
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "start_drive_index",
    {
      description:
        "Start or resume a resumable Drive API v3 crawl for an account, computing folder paths, bundle locks, oldest legitimate dates, and metadata scores without flooding LLM context.",
      inputSchema: {
        account: z.string().describe("Authenticated account alias (e.g. primary, secondary)"),
        query: z
          .string()
          .optional()
          .describe("Google Drive v3 search query (defaults to all non-folder, non-trashed files)"),
        reset: z.boolean().optional().default(false).describe("Start a fresh scan from scratch"),
        page_size: z.number().int().min(10).max(500).optional().default(200),
        max_pages: z.number().int().min(1).max(100).optional().default(10)
      }
    },
    async ({ account, query, reset, page_size, max_pages }) => {
      try {
        const res = await startDriveIndex({
          account,
          query,
          reset,
          pageSize: page_size,
          maxPages: max_pages
        });
        return jsonResult(res);
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "get_index_status",
    {
      description: "Get summary counts and scan completion state for an account's local Drive index.",
      inputSchema: {
        account: z.string().describe("Authenticated account alias")
      }
    },
    async ({ account }) => {
      try {
        return jsonResult(await getIndexStatus(account));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "rank_duplicates",
    {
      description:
        "Rank MD5 duplicate groups (preserving locked bundles, oldest legitimate dates, and richest metadata) and flag 0-byte or block-aligned zero-filled corrupt files.",
      inputSchema: {
        account: z.string().describe("Authenticated account alias")
      }
    },
    async ({ account }) => {
      try {
        return jsonResult(await rankDuplicates(account));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "get_triage_batch",
    {
      description:
        "Fetch a small batch (default 10, max 25) of indexed Drive files for human-in-the-loop review.",
      inputSchema: {
        account: z.string().describe("Authenticated account alias"),
        status: z
          .string()
          .optional()
          .describe("Filter by triage_status (e.g. PENDING, KEEP_ORIGINAL, DUP_CANDIDATE, LOCKED_BUNDLE, SUSPECT_ZERO_BYTE)"),
        search: z.string().optional().describe("Case-insensitive substring match against filename or folder path"),
        mime_type_contains: z.string().optional().describe("Filter by MIME type substring (e.g. pdf, image, json)"),
        limit: z.number().int().min(1).max(25).optional().default(10),
        offset: z.number().int().min(0).optional().default(0)
      }
    },
    async ({ account, status, search, mime_type_contains, limit, offset }) => {
      try {
        return jsonResult(
          await getTriageBatch({
            account,
            status,
            search,
            mimeTypeContains: mime_type_contains,
            limit,
            offset
          })
        );
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "inspect_suspect_activity",
    {
      description:
        "Query Drive Activity API v2 for SUSPECT_ZERO_BYTE / SUSPECT_ZERO_FILLED files (or specific file IDs) to inspect recent edits and actors.",
      inputSchema: {
        account: z.string().describe("Authenticated account alias"),
        file_ids: z.array(z.string()).optional().describe("Optional explicit file IDs to inspect"),
        limit: z.number().int().min(1).max(50).optional().default(20)
      }
    },
    async ({ account, file_ids, limit }) => {
      try {
        const res = await inspectSuspectActivity({ account, fileIds: file_ids, limit });
        return jsonResult(res);
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "create_folder_and_move",
    {
      description:
        "Create (or reuse) a destination Drive folder and move ONLY explicitly user-approved file IDs into it without renaming or deleting anything.",
      inputSchema: {
        account: z.string().describe("Authenticated account alias"),
        file_ids: z.array(z.string()).min(1).describe("Explicitly approved Drive file IDs to move"),
        destination_folder_name: z.string().describe("Target Drive folder name"),
        parent_folder_id: z.string().optional().describe("Optional parent folder ID for the destination folder")
      }
    },
    async ({ account, file_ids, destination_folder_name, parent_folder_id }) => {
      try {
        const res = await createFolderAndMove({
          account,
          fileIds: file_ids,
          destinationFolderName: destination_folder_name,
          parentFolderId: parent_folder_id
        });
        return jsonResult(res);
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "quarantine_flagged_files",
    {
      description:
        "Move DUP_CANDIDATE, SUSPECT_ZERO_BYTE, and SUSPECT_ZERO_FILLED files into a quarantine review folder. Defaults to dry_run=true for safety.",
      inputSchema: {
        account: z.string().describe("Authenticated account alias"),
        dry_run: z.boolean().optional().default(true).describe("Preview only when true; move files only when false"),
        max_files: z.number().int().min(1).max(200).optional().default(50)
      }
    },
    async ({ account, dry_run, max_files }) => {
      try {
        const res = await quarantineFlaggedFiles({
          account,
          dryRun: dry_run,
          maxFiles: max_files
        });
        return jsonResult(res);
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  server.registerTool(
    "export_ndjson",
    {
      description:
        "Export the account's indexed files and bundles to local .ndjson files for DuckDB, DuckLake, or SurrealDB ingestion.",
      inputSchema: {
        account: z.string().describe("Authenticated account alias")
      }
    },
    async ({ account }) => {
      try {
        return jsonResult(await exportNdjson(account));
      } catch (err) {
        return errorResult(err);
      }
    }
  );

  return server;
}

const app = express();
app.use(express.json({ limit: "2mb" }));

function requireAuth(req, res, next) {
  if (!MCP_AUTH_TOKEN) return next();
  const header = req.headers.authorization || "";
  if (header === `Bearer ${MCP_AUTH_TOKEN}`) return next();
  return res.status(401).json({
    jsonrpc: "2.0",
    error: { code: -32001, message: "Unauthorized" },
    id: null
  });
}

app.get("/health", (_req, res) => {
  res.json({
    status: "ok",
    service: "drive-triage-mcp"
  });
});

app.post("/mcp", requireAuth, async (req, res) => {
  const server = createMcpServer();
  const transport = new StreamableHTTPServerTransport({
    sessionIdGenerator: undefined
  });

  res.on("close", () => {
    server.close().catch(() => {});
  });

  try {
    await server.connect(transport);
    await transport.handleRequest(req, res, req.body);
  } catch (err) {
    console.error("MCP request error:", err);
    if (!res.headersSent) {
      res.status(500).json({
        jsonrpc: "2.0",
        error: { code: -32603, message: "Internal server error" },
        id: null
      });
    }
  }
});

// Stateless server: GET/DELETE are not used for persistent SSE sessions
app.get("/mcp", requireAuth, (_req, res) => {
  res.status(405).json({
    jsonrpc: "2.0",
    error: { code: -32000, message: "Method not allowed in stateless mode" },
    id: null
  });
});

app.delete("/mcp", requireAuth, (_req, res) => {
  res.status(405).json({
    jsonrpc: "2.0",
    error: { code: -32000, message: "Method not allowed in stateless mode" },
    id: null
  });
});

app.listen(PORT, HOST, () => {
  console.error(`drive-triage-mcp listening on http://${HOST}:${PORT}/mcp`);
});
