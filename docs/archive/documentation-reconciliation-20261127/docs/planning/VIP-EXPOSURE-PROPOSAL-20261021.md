# VIP tool exposure proposal — discussion draft

Status: proposal only. The owner requested discussion and a plan on 21 October.
No tool exposure, backend capability, write access or database installation changes
are authorized by this document. The separate already-authorized Memsearch repair
continues independently.

## Verified baseline

Live `tools/list` on 21 October returned:

| Endpoint | Native operations | Current upfront tools | Proposed upfront tools |
| --- | ---: | ---: | ---: |
| Docstore | 59 (including generic query and one search alias) | 64 | 22 |
| Search | 19 (including four Memsearch tools) | 24 | 15 |

Both current lists include five compatibility/discovery helpers. Search includes
third-party documentation providers, three Superindex search lanes, Docstore search/get
and Context7; Memsearch itself contributes search, expand, recall and status.

Serialized current tool definitions contain 54,421 characters for Docstore and 27,455
for Search. These are character measurements, not billed-token measurements. A smaller
tool count alone does not prove a smaller prompt or better tool selection.

## Proposed Docstore surface: 22 upfront entries

Keep 13 frequent native tools directly callable, with their existing names and schemas:

- `docstore-search`, `docstore-get`, `docstore-compact`
- `docstore-memory-recall`, `docstore-memory-remember`, `docstore-handoff-write`
- `docstore-related-updates`, `docstore-flags`, `docstore-set-flags`, `docstore-adr`
- `docstore-graph`, `docstore-reconcile-query`, `docstore-source-read`

Expose six focused operation dispatchers, backed by the existing native implementations:

| Proposed dispatcher | Existing operations grouped behind it |
| --- | --- |
| Sources and revisions | Project sources, source plan/apply, revision capture/state/approval, selected-update planning and attribution verification |
| Indexing | Index plan/execute/full/selected, verification and retraction planning |
| Runs | Current/get/list/status, cancellation, CDC receipts and pipeline identity |
| Advanced graph | Entity upsert, relationships, path/query/preview/schema and knowledge graph |
| Reconciliation | Context packing, conflict packet, repair packet and validation |
| Administration | Health, diagnostics, stats, Surrealist links, native query and upgrade plan/apply/status/verify |

Retain three entry/support tools: `docstore-capabilities`, `docstore-query` and
`resource`. Capabilities provides group and exact operation schemas; the existing
generic query route remains a compatibility path. The search alias
`coco-docstore-search` remains supported but needs no second upfront entry.

This accounts for every one of the current 59 native names. Similar run/cancellation
names are grouped, not assumed interchangeable or removed. Reads and writes stay in
their relevant workflow groups. Routine memory writes remain direct.

## Proposed Search surface: 15 upfront entries

Keep eleven native tools direct:

- All four Memsearch tools: search, expand, recall and status.
- All three Superindex search lanes: chunks, filesystem and images.
- Docstore search and get.
- Context7 library resolution and documentation query.

Add one documentation-provider dispatcher for the eight Cloudflare, Glide and n8n
documentation operations, including their page, guide and feedback operations.
Retain `discover`, `inspect` and `resource` for discovery, exact schemas and long results.
All 19 current native tools remain callable through the appropriate route.

If Docstore and Search are both installed, shared Docstore search/get entries should
advertise the same canonical identity. Avoid concealing access based on unreliable
assumptions about which other plugins a client has installed.

## Discovery and skills

Every focused dispatcher has a concise description naming the operations and actual
applications it covers. Its compact schema advertises action names and common inputs;
the exact native schema is retrieved when needed. Do not place every hidden schema
inside one giant union and claim a prompt-size reduction.

Skills should document multi-step workflows such as saving a handoff and verifying
delivery, resolving conflicting notes, or checking indexing completion. Their
frontmatter should identify apps, domain, canonical tool names, operation groups and
keywords. A skill assists selection; the actual callable tool still performs the work.
No capability depends on a client supporting skills.

Dynamic addition of selected native tools is optional for clients that correctly
support list-change notifications and refresh. The default must work with a static
initial tool list through the focused dispatchers. Do not assume a returned schema
automatically becomes a client-callable tool. Version catalog metadata so cached
schemas can be refreshed without repeating discovery before every call.

MCP references: https://modelcontextprotocol.io/specification/2025-06-18/server/tools
and https://github.com/modelcontextprotocol/typescript-sdk/blob/main/docs/servers/notifications.md.

## Delivery order and acceptance

1. Confirm this proposed grouping and adjust the direct list using real usage evidence.
   The grouping above is a starting design, not a claim that frequency has been measured.
2. Generate a complete native-name-to-direct/dispatcher mapping and assert there are
   no missing operations. The companion JSON already accounts for all 59 Docstore
   and 19 Search native names.
3. Implement an alternate balanced exposure view on the existing backend. Keep the
   current full view during evaluation. Do not duplicate the underlying services.
4. Test common journeys in ChatGPT, Claude and Codex: search/get; memory remember/recall;
   handoff write/readback; source delivery/index/verify; run status; graph reads/writes;
   and selecting third-party documentation. Include normal mutation behavior and
   native error propagation. No new gateway confirmations or blanket read-only rules.
5. Compare actual schema bytes/tokens, correct tool selection, extra discovery calls,
   latency and successful completion against the full view. Frequent actions should
   require no extra discovery round trip. Occasional actions may retrieve one schema,
   then call their dispatcher with the original native arguments.
6. Make the balanced view the default only after those journeys pass. Retain full
   selection as a troubleshooting option and keep the human runner showing every tool.

No Family Court exposure change is proposed here. Its existing separately selectable
domain, mobile app, skills, resources and tool access are preserved.

## Concurrency and cache discussion

The Memsearch health-file crash was repaired with atomic state replacement. Atomic
replacement prevents partial reads; it does not by itself merge concurrent read/modify/write
updates. Exact shared counters or mutually exclusive jobs need ownership/serialization
appropriate to that workload. Rebuildable diagnostic counts can be recalculated from journals.

Dragonfly is already running and healthy on ovh-files, image
`docker.dragonflydb.io/dragonflydb/dragonfly:v1.30.0`. Infisical was verified using
`dragonfly:6379`. No container memory limit was set; the internal limit is 512 MiB.
The delegated assessment is complete: keep that Infisical instance dedicated and
add a separately bounded platform instance only for an identified shared-state need.
See `DRAGONFLY-CONCURRENCY-ASSESSMENT-20261021.md` for live consumers, policies,
recovery limits and the proposed two-worker acceptance tests.

Provisional allocation: local file writes use local atomic writes/serialization;
durable workflow ownership uses the existing Temporal/database contracts; a shared
cache may serve short-lived caches, rate limits or leases where failure semantics
are acceptable. Keep authoritative documentation, memory and job outcomes in their
durable stores. The exposure layout itself does not require a new database.

Dragonfly supports Redis-compatible clients, but exact clients and commands still need
verification. BullMQ's own documentation describes Dragonfly-specific setup and queue
semantics: https://docs.bullmq.io/guide/redis-tm-compatibility/dragonfly.
