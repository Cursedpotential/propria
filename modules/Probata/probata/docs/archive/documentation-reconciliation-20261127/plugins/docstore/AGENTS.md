**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Docstore plugin scope

<!-- Updated by: Codex | Date: 2026-09-12 | Rev: 3 | Platform: Codex / win32 | Changes: establish canonical plugin package and federation gate | Context: universal Docstore cutover implementation -->

Inherit repository instructions. **Docstore = CocoIndex + SurrealDB for documentation**, with tools/resources/skills and Surrealist/Studio graph access. It is distinct from **CCC = project-local CocoIndex Code**, and **Intake = multifaceted CocoIndex + SurrealDB filesystem organization with multimodal libraries and processing**.

Probata hosts Docstore, but the service and governed corpus are Propria-wide. All
Propria project documentation is progressively registered through the root
`docs/docstore-source-registry.json`. Search, bounded recall, resources, notes,
decisions, revisions, flags, graph inspection and CDC/freshness verification are
universal agent capabilities. Preserve each source file's owning project, path,
provenance and authority. Query related Docstore records before documentation
writes, persist notes through governed tools, and read writes back.

Plugin packaging does not merge runtimes, credentials, locks or target ownership. The documentation helper's current Markdown limits are not Intake eligibility rules. Historical memory bundling is an integration, not ownership of the independent memory service.

Apply this scope to control/ here and to the client plugin at `E:/AI_Workspace/plugins/plugins/propria-docstore` (its only source). Do not modify installed host caches as an incidental source documentation update.

The client plugin identity is `propria-docstore@propria-plugins` in both Claude Code and
Codex (2026-09-28); Codex reaches the hosted server through its `propria-docs` connector.
ContextForge uses the control server's explicit stateless Streamable HTTP mode and must set
transport `STREAMABLEHTTP`.

See [shared boundaries](../../../../SYSTEM-BOUNDARIES.md). Runtime availability is reported separately in verification receipts.
