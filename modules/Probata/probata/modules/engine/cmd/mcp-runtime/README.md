# mcp-runtime

One Coolify app that runs our custom MCP servers on one tailnet name,
`mcp-runtime` (tagged `tag:docker`, no inbound auth inside the tailnet).
Each server answers at `http://mcp-runtime.<tailnet>.ts.net/<name>/mcp`.
Stele TASK-301. Image: `deploy/docker/mcp-runtime/Dockerfile` (Go + Node + uv, built once).

## Add a server (no rebuild)

1. In Coolify, open the `mcp-runtime` app, Persistent Storage, and edit
   `/srv/mcp/servers.json`. Add one entry:
   - stdio server: `{"name": "time", "transport": "stdio", "command": "uvx", "args": ["mcp-server-time"]}`
   - HTTP server: `{"name": "x", "transport": "http", "command": "npx", "args": ["-y", "pkg"], "port": 3002, "path": "/mcp"}`
     (the runtime sets `PORT` for it and proxies `/<name>/mcp` to `127.0.0.1:<port><path>`).
   - Local code: put it under `/srv/mcp/<folder>` and set `"dir"`.
   - Secrets: add the value as a Coolify variable and list only its NAME in `"env": ["VAR"]`.
2. Restart the app in Coolify (restart, not redeploy).
3. Register it in ContextForge:
   `python cf.py add-remote <name> http://mcp-runtime.<tailnet>.ts.net/<name>/mcp --transport STREAMABLEHTTP`
   and add its tools to a virtual server with `cf.py server-tools`.

## Variables

None to set. The `tag:docker` auth key is a Coolify file storage on this app,
mounted read-only at `/run/secrets/tsnet-authkey` (`TSNET_AUTHKEY_FILE`); the owner's copy
is the workstation file `~/.secrets/tsnet-authkey`. It is used only on first registration;
tsnet state is kept in `/srv/mcp/tsnet`.

## Add a tool (a folder; no Go change)

A tool is a plain program. The router starts it, streams the request body to its stdin, passes named string
parameters in its environment, and returns its stdout. The program runs with the tool's own folder as its
working directory and only `PATH`, `HOME`, the variables named in `env`, and its parameters in its environment.

1. Make a folder under the tools root (`MCP_RUNTIME_TOOLS`; the image sets `/opt/mcp/tools`, default `./tools`).
   The shipped tools live in `deploy/docker/mcp-runtime/tools/` and are copied into the image.
2. Put a `tool.json` in it (JSON, unknown fields are refused):

   ```json
   {
     "name": "xml-lint-lxml",
     "job": "lint",
     "description": "what it does, in a sentence",
     "command": "python3",
     "args": ["xml_lint.py"],
     "env": ["NAMES_OF_VARIABLES_TO_PASS_THROUGH"],
     "input": {"stdin": true, "params": [{"name": "command", "description": "...", "required": true}]},
     "output": "json",
     "content_type": "application/xml",
     "report": false,
     "timeout_seconds": 0
   }
   ```

   - `name` and `job`: lower case letters, digits, `.`, `_`, `-`. Several tools may share a job (lint, repair,
     convert, run); that is how a couple are run on the same input and the best is picked.
   - `output`: `json` (stdout must be one JSON value) or `bytes` (stdout is streamed back as `content_type`).
   - `input.params`: parameter `foo` reaches the program as `TOOL_PARAM_FOO`, and is a query parameter on the route.
   - `report: true`: stderr of every run is kept and retrievable at `GET /runs/{run id}/report` (the run id is in the
     `X-Run-Id` response header, the path in `X-Run-Report`). `xml-repair-lxml` writes the problems it got past there,
     as JSON lines `{line, column, message}`.
   - A non-zero exit becomes a `500 application/problem+json` response that carries stderr.
3. Call `POST /rescan` (or restart). A folder with a bad manifest or a repeated name is listed under `problems`
   in `GET /tools`; it does not stop the other tools.

## Routes (all in `/openapi.json`, regenerated on every scan)

| Route | What it does |
|---|---|
| `GET /tools[?job=]` | the discovered tools, the jobs, the scan problems |
| `GET /tools/{name}` | describe one tool |
| `POST /tools/{name}/run?param=...` | one route per tool: body to stdin, stdout back |
| `POST /jobs/{job}/run[?tools=a,b]` | one route per job: the same input to every tool of the job (or those named), one labelled result each; bytes outputs are inlined as base64 up to 8 MiB |
| `POST /rescan` | rescan the tools root, rebuild the routes |
| `GET /runs/{id}/report` | the stderr kept for a run of a `report` tool |

`run` is itself an ordinary tool (`command` parameter, `args` as a JSON array): the programmatic "docker exec".

## The run record

One JSON line per run in `runs.jsonl` under `MCP_RUNTIME_RUNS` (default: `runs/` beside `servers.json`, on the
persistent volume): id, time, tool, job, caller (the tailnet login when tsnet names it), mode, input bytes, exit
code, duration, start error. Never file contents.

## Not here yet

The inside door for the platform worker (RPC over the Docker network, no HTTP) is not built: the router's run
path is `Tool.Run` in `tools.go`, and the RPC server calls the same function.
