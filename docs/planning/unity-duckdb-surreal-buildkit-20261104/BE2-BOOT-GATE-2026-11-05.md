# BE2 combined backend boot gate

Byline: Codex, 2026-11-05. Scope: the existing Intake mount tests and read-only derived-publication adapter. This is a source/runtime test receipt, not deployment or live workflow acceptance.

## Result

**20 passed, 8 existing startup-deprecation warnings, 11.47 seconds** on the existing Linux devbox. Ruff and scoped `git diff --check` passed. The exact FastAPI version assertion remains `0.141.1`.

Only `modules/Probata/probata/tests/test_intake_mount.py` changed. No application routing, authentication, production files, schema, service or deployment changed in this gate.

## Failure reconciliation

The earlier desktop run used FastAPI 0.136.3 instead of the required 0.141.1; its version failure was legitimate and was not relaxed.

The workspace route is already included by `app.runtime.proffer`, whose prefix is `/api/proffer`. Its effective public path is `/api/proffer/workspaces/units/{unit_id}/revisions/{revision}`. Inspecting `WORKBENCH_ROUTERS` alone initially led to an incorrect missing-mount diagnosis. A proposed two-line direct mount was tested, found unnecessary, and fully withdrawn; `assembly.py` has no resulting change.

The old test helper recursed into FastAPI 0.141's lazy `original_router` without its inclusion context, losing parent prefixes. This made its workspace assertion appear to pass on 0.141 while disagreeing with the actual URL and the eager routes on 0.136. The helper now uses `effective_route_contexts()` and retains each API route's effective path, methods, endpoint and status code. The workspace assertion uses the existing Proffer URL and additionally checks both GET and POST. Authentication and in-process service assertions remain.

A regression mounts the same child under two distinct prefixes, confirms both effective paths, then mounts a real duplicate and confirms it is counted twice. Duplicate-route checks were not weakened. The initial server test environment also had an older SurrealDB SDK lacking `Null`; the isolated dependency directory was corrected to the declared beta.10 pin before the successful run.

## Reproducible server scope

- Existing host: ovh-files, `100.91.190.107`.
- Existing container: `devbox-pd3xc78ahqkfswq12bpfqgy1-20261104T061320`.
- Snapshot: `/home/kasm-user/workbench-audit/be2-boot-gate-6d3c258f`.
- Base source: `6d3c258f3500e274ae61ee1f3129ef594b6f5442`, plus the exact final test-file bytes below.
- Initial archive: `ea6428df179b8e1a948f699c35f9c746e8aced7e6d146fbe9bfbe482c575b325`. The initial archive contained the withdrawn direct-mount experiment; final test and assembly files were explicitly replaced and independently hash-checked before claiming the final receipt.
- Final output: `TEST-RECEIPT-03.txt` in the snapshot. Earlier collection/failure outputs remain separately retained.
- Python: existing `/home/kasm-user/venvs/lakehouse/bin/python`, 3.12.3. Test dependencies live only in snapshot `deps`; the shared interpreter environment was not modified.
- Verified runtime versions: FastAPI 0.141.1, Starlette 1.6.0, SurrealDB SDK 3.0.0-beta.10, Pydantic 2.13.4, AnyIO 4.14.2, pytest 9.2.0. Other inherited dependencies are not claimed to be a full production-image lock match.

Run from the snapshot:

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
PROFFER_MATTER_ID=01a0f751-e07b-75cc-9ad5-63ad9449a8ba \
PYTHONPATH=deps:modules/Probata/probata:modules/Probata/probata/modules/workbench/api:modules/Consignatio/Intake/backend/src:modules/Consignatio/ContainerStudio/src \
/home/kasm-user/venvs/lakehouse/bin/python -m pytest -q -o addopts= \
  modules/Probata/probata/tests/test_intake_mount.py \
  modules/Probata/probata/tests/test_derived_publication_status.py
```

## Final byte identity

The server and desktop SHA-256 readbacks agreed for these paths beneath `modules/Probata/probata/`:

| File | SHA-256 |
|---|---|
| `tests/test_intake_mount.py` | `dcf6f9aea2c338287285dfde801174a607e02ff4cd4cb1cf18c3a11b0c38e100` |
| `server/api/main.py` | `fd5b648bbc613d1742e1bdc89d1e46909eb89f13c6eb44f02945fdfc52854da2` |
| `server/catalog/publication.py` | `bb3dac898c922ea81871e302cfb2ada26c7ca3938c9809a82dc4126f8ae5678c` |
| `modules/workbench/api/app/assembly.py` | `b9b305b93077ab8129ef84c2bc333fe7f8f1f75745377332ea9d48ac2bd3c288` |

These are raw file-byte hashes, including line endings, rather than Git blob hashes.

## Remaining release gate

The coordinator owns shared-main reconciliation and combined release. The new derived-publication HTTP route still requires authenticated post-deployment readback for the exact retained generation. Passing these tests does not certify source-catalog publication, content indexing, a pre-placement derived workspace, or an end-to-end user workflow.
