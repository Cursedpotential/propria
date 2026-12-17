# People Discovery

People Discovery ingests selected documents into an embedded SurrealKV workspace and opens them in an MCP App for source review and notes. A LangChain Go executor runs the document loader for each selected file. The batch routes document contents directly into the private workspace. Each source version has a SHA-256 and its extracted text keeps the page or record position.

## Install on the shared MCP host

Build this module with `go build -o people-discovery .` from the Propria checkout on the existing devbox. The Linode MCP runtime supervises the resulting program alongside its other tools. Put the executable, `store.py`, `code_mode.py` and `requirements.txt` in `/srv/mcp/people-discovery`. From inside the existing MCP container, use UV to create a Python 3.12 virtual environment there and install the pinned requirements. Store data, uploads, configuration and the virtual environment on that same persistent bind mount.

Use the [shared runtime registration procedure](../Probata/probata/modules/engine/cmd/mcp-runtime/README.md). Register one HTTP entry with name `people-discovery`, working directory `/srv/mcp/people-discovery`, command pointing to the installed binary or launch script, path `/mcp`, and an unused loopback port. The runtime already exposes `/people-discovery/mcp` on its existing Tailscale node after it loads the entry. A private ContextForge server can forward requests to that endpoint using the tool’s upstream bearer credential. Keep the workspace route restricted to the owner.

| Setting | Purpose |
| --- | --- |
| `PEOPLE_STORE_DIR` | Absolute location for SurrealKV on the persistent volume |
| `PEOPLE_MCP_TOKEN_FILE` | Owner-only file with the required upstream bearer credential |
| `PEOPLE_PYTHON` | Optional Python executable, default `.venv/bin/python` in the tool directory |
| `PEOPLE_UPLOADS_DIR` | Absolute directory for uploaded originals, retained by hash |
| `PEOPLE_SOURCE_ROOT` | Operator-selected path or folder intake within this root |
| `PEOPLE_WATCH_DIR` | Optional incoming folder. Files are considered after two stable scans |
| `PEOPLE_DRIVE_CREDENTIAL_FILE` | Optional scoped Drive OAuth JSON in the existing acquisition format |
| `PEOPLE_S3_CREDENTIAL_FILE` | Optional scoped S3 credentials in the existing acquisition format |
| `PEOPLE_DEST_URL`, `PEOPLE_DEST_USER`, `PEOPLE_DEST_PASSWORD` | Optional credential configuration for copying the workspace to a dedicated SurrealDB database |

Place settings in the existing host’s private service configuration. The host assigns `PORT`. Use one instance and one workspace for the Linode data path. A later migration can copy the workspace to a dedicated database or restore an export on the Hetzner MCP host.

## Intake and export

- Select mounted paths or explicitly identify Drive files and S3 objects. Drive currently accepts downloadable binary files. S3 keeps the version ID where the source is versioned, or an entity tag and the captured digest otherwise.
- Upload directly in the App for files up to 8 MiB per call. Put larger files in the watched folder or select them from the mount. Each decoder admits up to 128 MiB per file. PDFs without usable text are reported as needing OCR. JPEG and PNG inputs establish format, dimensions and the image locator.
- Open an imported page or record and save notes against that version. A workspace export includes extracted data and note revisions and can be restored into another embedded instance. Export original files separately when the receiving instance cannot reach the source.
- Export selected note revisions for review with their exact pins. Publishing into shared Reference and Analysis needs the reviewed writer tracked in [TASK-326](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-326).

## Code Mode (TASK-332 first increment)

Three model-visible workflows: open the workspace, Search, and Execute.
The existing app-visible operations remain available. Search returns the operation
catalogue, read/write classifications, examples and workflow load expressions.
Execute accepts restricted Python expressions with assignments, JSON values, calls
and projections. It invokes the same embedded store worker as the app; earlier
writes persist if a later statement fails.

```python
items = discovery.list()
items[0]["id"]
```

Use a selected source ID and ordinal with `discovery.note` to save a working note.
Export and restore operate on the discovery workspace, not reviewed Analysis.
The dedicated destination is still governed by the existing configuration.
The physical database identifiers intentionally remain unchanged in this increment;
see Stele KNOW-335 for the prefix convention and migration prerequisite.

Run `python -m unittest test_code_mode` from the module for evaluator tests.
Full Go build, authenticated host acceptance and graph editing remain subsequent work.
