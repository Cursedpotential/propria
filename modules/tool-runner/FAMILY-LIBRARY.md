# Family Court source preservation

`generate_family_library.py` preserves source units from the read-only canonical
plugin with original bytes, paths, source version, SHA-256 and sizes. The manifest
labels each unit with `storage: public` or `storage: private`; runtime readers must
resolve those storage roots explicitly and retain the hash checks. Module and
function docstrings define the input/output, exclusion and overwrite rules.

The canonical marketplace's `.gitignore` lines 34–38 and README plugin table state
that Family `content/` and working `docs/` stay local only. This applies to reusable
toolkit resources as well as personalized drafts. Source Git's PII filter is not
inherited by a copied directory. The 73 public units were independently compared
with committed canonical source after line-ending normalization; all matched.
The 157 copied `content/` units were moved intact to the owning repository's
`to_be_deleted/20261018-family-library-publication-copies/content/` quarantine.
Canonical plugin originals remain untouched; only the owner deletes quarantine.

Generation now requires an explicitly supplied private asset root outside every
Git checkout. It refuses missing private output, overlapping trees, any existing
public `content/` copy, and any changed destination. For a reviewable regeneration
without overwriting the existing manifest, run from this directory:

```powershell
python generate_family_library.py `
  --source E:/AI_Workspace/plugins/plugins/family-court-toolkit `
  --private-output E:/AI_Workspace/private-assets/family-library `
  --manifest-output E:/AI_Workspace/Projects/Propria/.runtime/mcp-corrections-20261018/family-library-manifest-reviewed.json
```

The generated `.gitattributes` disables text/line-ending normalization within the
bundle so a Git checkout on Linux preserves the hashes of Windows source bytes.

The generated manifest records 230 original units: 73 public and 157 private.
Public units include all 36 original skills and their support files, seven
commands, nine agents, and the license. The reviewed private asset tree preserves
toolkit references/checklists/templates, hosted tool instruction resources and
source guardrails. Those bytes are not written into the Git source or public
bundle. Private case data, credentials, connection configuration, runtime/hook
code, examples, tests, logs, unpublished treatise drafts, council deliberations
and the archived source corpus remain outside the allowlist. This is preservation
of existing instructions, not verification of legal
currency or clearance of the original attorney-review publication gate. Source
descriptions of 27/28 tools or local-only operation are historical; current schemas
come from the existing hosted Family Court server.

The authenticated package exporter must observe each manifest entry's storage
designation. Private content requires a separately configured protected runtime
root and authorized delivery; it must not enter the Git image or public package
through a recursive directory copy. Public originals retain their original root
paths and byte-identical compatibility aliases where needed. Originals are never
rewritten. Private draft references stay in the canonical plugin or existing
hosted console. The export configures `/court/mcp`; it starts no replacement
server, creates no store and writes no case records.

The Family Court endpoint forwards native resource pages, reads, templates and
prompts to registered server `0b85f64905be468ba477d75cb2a80323` with the authorized
caller. Native result metadata, cursors, prompt messages, resource annotations and
embedded content remain intact. Packaged resources use `family://<source-path>`;
`family://manifest.json` records preservation scope. Source hashes are verified
again on retrieval and export. Generic skills, Think resources and authorized
result expansion continue through their existing URI schemes.

The mobile and public case links are the existing application:

- <https://family-court.tilapia-skilift.ts.net/>
- <https://family-court.int.mitechconsult.com/>

The registry enables a presentation-only Family prefix filter for the platform
domain after authenticated deployed Family route, native resource/prompt and
tool readback on 2026-10-18. Family tools belong to the separate Court domain;
the full human catalog retains them there. This changes presentation only and
does not mutate ContextForge registration or its compatibility endpoints.

Container integration copies the public `family-library/` only and overrides the
Docker `*.md` exclusion for its Markdown descendants. Private assets require a
separate protected runtime provision/mount and must remain outside image/source
publication. Parent integration owns private asset delivery, manifest replacement,
container configuration and OAuth. The caller-token integration seam is directly
before `value={'access_token': ...}` in `progressive()`; native authorization must
remain bound to the signed-in caller. Local tests do not establish deployment or
mobile acceptance.
