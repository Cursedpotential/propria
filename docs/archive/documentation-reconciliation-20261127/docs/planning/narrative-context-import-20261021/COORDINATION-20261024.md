# Narrative import, research and Workbench release coordination — 24 October 2026

Byline: Codex. Owner instruction at 11:56 EDT: coordinate with Legal Research Reports and Workbench Rebuild Plan, resolve the narrative/context gaps and make deployed code testable today. This checkpoint records verified source/runtime facts and coordination requests. It does not certify that release has occurred.

## Coordination and ownership

Messages were accepted by Legal Research Reports (6ad4e378-0408-83ea-93bb-af0d001b1d0b), Workbench Rebuild Plan (6ad1c16a-d48c-83e9-907a-9e5158744da1), and the existing Workbench implementation parent Audit Probata Workbench UX (01a13a49-2627-7e40-809e-7d71d43177b6). The first Workbench Rebuild Plan send returned Internal Server Error; bounded readback found no message, and the subsequent retry succeeded. Legal Research Reports message persistence was independently read back.

Audit Probata Workbench UX is requested to own the single integrated release and its shared dispatch ledger. Its existing five slots are U01/U04/U09/U10/U12. No new builder chat, competing dispatch writer or production deployment was started from this coordination chat. Requested assignments below require the parent to accept/reconcile against its current ownership; message acceptance alone is not an acknowledgement of an assignment.

Legal Research Reports supplies legal-workdesk/family-law/report integration requirements; it explicitly requested enhancement of the existing SBV-derived Workbench reader and the full Timesketch module. Its latest additional request concerns the existing inline document-editing/redlining donor. Keep that donor investigation within its owner; do not block basic context import on an editor replacement.

## Verified source state

Current local main and origin/main are 57965da2b. The narrative implementation commit 7f12d8a33 and receipt commit 2665dd96f are ancestors of both. The earlier narrative-context-20261021 worktree is absent, but its code is retained in current main. No cherry-pick of those commits is needed.

Retained prior proof: 44 Python tests, 29 Workbench API tests, focused Go packages, installed Chonkie/NVIDIA smoke and Go SDK-to-real-Python integration with isolated publication. This is historical test proof, not a current production workflow or live corpus publication.

Reconcile the earlier document NeuralChunker default with the newer owner requirement scan/tag -> split -> Chonkie. Do not accidentally replace current U01/U09 contracts with the older branch.

## Verified production deployment gap

Observed live around 12:03 EDT, 24 October:

| Component | Current verified state | Release consequence |
|---|---|---|
| Workbench xjbuo6drbwjfby75lalk8bk7 | Healthy; latest Coolify deployment 2689 / adkvpsbipmmxddmo2r8q9zcc, finished 20 October 09:37 UTC, commit 7eb2981bfb72b2f1341c56aad14a4d6052878769; branch codex/operator-repair-integration-20261015 | Deployed revision predates narrative backend/API changes. Pin and deploy integrated reviewed revision. |
| Go starter r1084s1lsm80fsv4ol9ocij0 | Healthy; latest deployment 2663 / 4mdpo7yjh9vbntodjigd5bbw, finished 16 October 13:05 UTC, commit a3b5453f39bcef6a0485378ccbbf9ed64343cc8b | Deployed revision predates narrative reader and starter changes. |
| Active Go/Python workers | Consolidated Coolify service temporal-workers-consolidated f6kiic6d1upammgioqqz2q3h, container proffer-evidence-f6kiic6d1upammgioqqz2q3h, image sha256:20077ac3206190b3c6c271b8d5936bb4359c62641aceb1d9140db82ba4d660c9 | Release the consolidated runtime; legacy proffer-worker application is intentionally stopped. |
| Python document code | /app/server/analysis/document_context.py and /app/server/temporal/document_context_activities.py are absent in active worker | Must ship/register these Activities in the active image. A healthy process does not prove the new route exists. |
| Per-process settings | Python evidence-pipeline child lacks CONTEXT_SEARCH_DOCUMENT_COLLECTION; Go proffer-v1 child has DocEvents20261001. Both have AI_CONTEXT_ROOT=/data/proffer/derive-scratch/ai-content/context. | Put the document collection setting on the Python child manifest; container Env inspection alone is insufficient because supervisor injects child environments. |
| Retained text reader mount | Consolidated worker has the ai-content bind; live starter has source-objects and human-context only, no ai-content bind | Starter release needs the corresponding read-only bind and matching reader root. Source compose alone did not prove live topology. |

The worker source/managed-service recipe is modules/Probata/probata/deploy/worker-consolidation/. Its preservation image copied old deployed runtimes; it is not a current-source release. Preserve independent per-process environments, original task queues/history and read-only credential mounts. Use Coolify lifecycle, not direct Docker lifecycle commands or reactivation of superseded apps.

Private sanitized read-only evidence: custody-project reports/narrative-coordination-20261024/live-bindings.json and inspect-binding.py. Only allowlisted /proc environment keys and mount coordinates were emitted; credential files were not read and no provider/database calls were made.

## Gap closure assignments requested from the existing parent

| Work | Proposed existing owner | Required completion evidence |
|---|---|---|
| Terminal-partial resume retaining stable generation/publication IDs; new chunk pipeline compatibility | U01 shared contracts, with U09 stage owner | Real Temporal failure/resume, same retained body and publication identities, no duplicate embedding/publication. A new idempotency key is not the recovery solution. |
| Paste/upload and full narrative reopen | U04 reader plus existing Sources owner assigned by parent | Actual browser paste/upload, workflow receipt, exact cold-reopened text, attribution and unknown dates preserved. |
| Intake selected object/version dispatch | Parent coordinates existing Intake owner | Typed exact B2 version to same Go workflow; no fake filesystem path, no broad filtered-corpus replacement. |
| Search and source-return navigation | U09 with U04 | Beginning/end passages retrieved, exact source/version/offset open, unrelated sentinel unchanged. |
| Managed image/config release | One parent-selected deployment writer | Exact commit/image and deployment IDs, Python/Go Activity registration, shared roots and child settings, served endpoint response. |
| Seven failed private document attempts | This casework lane after repaired route/recovery verification | Reconcile prior seven artifact registrations and failed receipts; selected-set 7/7 body reopen and search readback, linked successor attempts. |
| Research reports/legal workdesk/plugin consumers | Legal Research Reports and its existing implementation owner | Exact input/output/source-link contracts and existing surface integration. Full Timesketch/graph work retains its own wider acceptance scope. |

No originals/checksums/evidence admission gate is added. User accounts, AI derivatives, allegations and research questions remain distinguishable context. Custody-casework records remain in their existing Case Vault/memory homes; this engineering handoff does not replace them. Broad extracted graph goes to Neo4j; selected focused transfer goes to Surreal under the existing owner contract.

## Today's testable release gate

Release the smallest integrated narrative slice as soon as its required checks pass; keep remaining features visible as open. A testable increment needs a URL, exact deployed build/image identity, one successful retained source read and one verified search/source-return result. SDK tests, accepted messages, a catalog listing and healthy containers do not satisfy that gate.

Completion report must list deployed URL/build, Temporal workflow/run, stage and reader receipts, vector/search readback, source-return browser evidence, retry/interruption outcome and remaining failed items. Do not label every research/Timesketch/graph requirement complete from this bounded narrative slice.

## Connected Docstore outcome

Both the direct Propria Docstore related-updates tool and Propria's Docstore wrapper returned HTTP 403 at https://ovh-files.tilapia-skilift.ts.net:8444/mcp in this chat. Capabilities discovery succeeded and exposed the governed handoff schema. This is a per-connection failure; another chat's reported Docstore indexing success does not prove this connection works. A governed write/readback is attempted separately; local handoff persists even if that fails. No raw database fallback.

## Parent acknowledgement and verified release details — 12:05 EDT

Audit Probata Workbench UX acknowledged sole integration/release ownership and retained the existing five writer slots. Its first release candidate is validated reader/result-inspector plus metadata/search increments assembled against exact current worker/starter contracts. Narrative paste/upload is explicitly not yet claimed testable. This chat remains read-only for application code and production, supplies verified release evidence and preserves the private seven-document retry until the repaired route is accepted.

Parent-reported increments (not independently reproduced by this coordination chat): U04 49fbc1c07 with 6/6 Read-route browser checks and parent 479-source hash match; U09 a7fa427ea with 26-source parent match, source-return host still unconnected; U10 f5536d3 scalar/note editor with a native package hydration gap under repair; U12 afaf1f64 partial statements/relationships work; U01 c1d778a35 + 1e3b13132 awaiting assembly and production root/derivative/G12 bindings.

Subsequent bounded wait observed the parent actively assigning narrative workflow, intake UI and source-return work within the same five-chat limit; U10 and U12 were actively working on their next fixes. This confirms active follow-through, not completion or deployment.

Coolify application details independently confirm Workbench and starter pins/branches in the table above; both use base /modules/Probata/probata and their existing /deploy/workbench.yaml and /deploy/proffer-starter.yaml. https://workbench.tilapia-skilift.ts.net returned HTTP 403 from ovh-app at this checkpoint. That confirms a protected response, not an authenticated usable application journey.

Exact existing Temporal start/status adapter is modules/Probata/probata/modules/engine/temporal/context_starter.go (not proffer/client.go, which does not exist). It uses REJECT_DUPLICATE. Existing runtimeapi/context_extraction_retry.go and proffer/context_extraction_retry.go are candidate-extraction retries with prepared/work-product prerequisites; they do not resolve generic document retain/embed/publish recovery. New document terminal-partial return is proffer/context_document.go:152. Reuse compatible recovery seams without falsely treating this separate retry route as finished narrative recovery.

Docstore write was actually attempted through Propria's governed docstore_handoff_write with supersedes=[], after capability discovery. Result: Native Docstore unavailable: HTTPStatusError; no record ID or readback was returned. This local checkpoint is saved; hosted save/indexing is unconfirmed. The parent reports successful separate Docstore delivery/indexing for its supervision reports, so the connector/query failure is scoped to this observed path.

## Continuation after the owner's 12:16 EDT instruction

The current parent register confirms U01 active on terminal-partial narrative resume, U04 active on Sources paste/upload and document reading, and U09 active on exact source-return and search. The parent subsequently assigned U09 sole ownership of Python document upload resolution, scan/tag -> split -> Chonkie and publication checkpoints, with U04 owning typed BFF/reader consumers. Parent retains sole integration/release ownership. U10/U12 continue their existing native-edit and extraction work.

The private seven-document acceptance manifest is prepared and read back: seven files, 101,020 bytes, seven distinct failed receipts/artifact identities, all local bytes matching retained exact B2/catalog version receipts. No new import was started. Seven legacy knowledge-item GETs returned HTTP 404 under their original matter alias; this does not establish absence of raw artifact registrations, and source-version reconciliation remains open.

Current worker B2 S3 exact-version HEAD independently returned HTTP 200 with matching length/version for one selected object, using the existing mounted credentials. No body was read. The earlier S3 HTTP 403 is not reproduced by that current worker/object/version and must not be retained as a blanket current blocker. Receipt is private under reports/narrative-coordination-20261024/b2-version-head-readback.json. Full deployed route/body/search verification remains open.

Current main's DocumentContextSource BFF model can silently drop supplied optional checksum and historical-lineage fields supported by Go. The release parent was notified for typed-contract reconciliation; no code change or additional writer was introduced here. The named research chat accepted the latest cadence update; the plan chat was already responding, so that subsequent update was not delivered and no duplicate retry was sent.

Subsequent current-worker B2 HEAD checks passed for all seven selected exact object versions: HTTP 200, expected length and version, no body reads. The private acceptance manifest is now ready for deployed-route testing once lineage/recovery is settled. The parent is assembling a processed-human-source reader/result increment as the first release; this does not certify completed narrative import. Intake exact-object/version dispatch was explicitly raised as an ownership gap rather than silently omitted while Sources paste/upload proceeds.


