# Family Court source preservation

`generate_family_library.py` copies approved source units from the read-only
canonical plugin, preserving original bytes, paths, source version, SHA-256 and
sizes in `family-library/manifest.json`. Its module and function docstrings define
the input/output, exclusion and overwrite rules. Run it from this directory with:

```powershell
python generate_family_library.py --source E:/AI_Workspace/plugins/plugins/family-court-toolkit
```

The generated `.gitattributes` disables text/line-ending normalization within the
bundle so a Git checkout on Linux preserves the hashes of Windows source bytes.

The additive bundle includes all 36 original skills and their support files, seven
commands, nine agents, reusable toolkit references/checklists/templates, hosted
tool instruction resources, and the source guardrails. It excludes private case
data, credentials, connection configuration, runtime/hook code, examples, tests,
logs, unpublished treatise drafts, council deliberations, and the archived source
corpus. This is preservation of existing instructions, not verification of legal
currency or clearance of the original attorney-review publication gate. Source
descriptions of 27/28 tools or local-only operation are historical; current schemas
come from the existing hosted Family Court server.

The authenticated package export adds the originals at their original root paths,
plus byte-identical member aliases under the legacy nested references paths used
by original commands/agents. `family-compatibility-aliases.json` records each alias
and hash separately. Originals are never rewritten. Private draft references stay
in the canonical plugin or existing hosted console and are not falsely represented
as bundled. The export configures `/court/mcp`; it starts no replacement server,
creates no store and writes no case records.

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

Container integration must copy `family-library/` and override the existing
Docker `*.md` exclusion for `family-library/**/*.md`. Parent integration owns
container configuration and OAuth. The caller-token integration seam is directly
before `value={'access_token': ...}` in `progressive()`; native authorization must
remain bound to the signed-in caller. Local tests do not establish deployment or
mobile acceptance.
