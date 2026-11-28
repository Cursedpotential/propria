# Holdings Filestash access — 2026-11-28

## Owner correction and permanent replacement

The owner rejected OpenList-backed browsing and temporary arrangements as
completion. TASK-68 was reopened. The previous managed acceptance below
records the deployed OpenList-backed flow only. Completion requires the
actual Filestash hostname, one working user sign-in, and live direct B2
and Drive browse and exact search-to-open readback through the permanent
deployment.

The dedicated Google service account is a reader on the approved native
Drive package folder. An actual Google API call opened the expected
file ID and revision, and a lookup above the granted folder returned 404.
The direct provider broker then passed both live catalog search-hit opens,
the full README SHA-256 and byte range, nested listing, and stale-version
denial using the scoped native providers. Its rclone WebDAV adapter,
version 1.70.3, passed the same file and range for both provider roots
on the VPS. Wrong credentials and attempted writes were denied.

The replacement runs within the existing provider broker service, with
native API port 8314 and private WebDAV port 8315. Filestash receives
distinct transport credentials for its two root-scoped read-only
connections. The broker owns the Backblaze key and Google service
account. Lane D owns the coordinated Filestash sign-in and ingress
cutover. The earlier managed deployment remains the observed live
release until both provider and ingress changes are applied and verified.

- **DEAD** — SuperIndex is retired. Body search uses the shared Holdings backend.
- **PIVOTED** — Holdings uses Filestash for storage access, native provider reads for exact media and the existing shared search API/MCP for full-text. OpenList DAV supplies the Drive browse connection while Filestash native Drive OAuth remains outside the canary.
- **RULINGS** — Canonical plan at `ab0137ebd`. Lead allocated `deploy/filestash/` to TASK-68. TASK-69 owns managed deployment, route changes, ContextForge and integrated release. Provider checks used only the retained owner-approved public scratch.
- **UNCOMMITTED** — Lane commits use explicit paths. Use `git log -- modules/Probata/probata/deploy/filestash/` for the implementation revision.
- **BLOCKED ON OWNER** — No owner intervention for the retained canary. The Drive broker uses the scoped DAV account and the approved three-file revision attestation.

## Objective and verified state

Ship a digest-pinned free Filestash component and a narrowly scoped storage adapter. The package contains the image pin, example configuration and integration contract. The adapter obtains a gateway session rooted at a trusted provider path, checks principal and registered root before browsing and opens source media by a resolved provider-native identity. It returns the provider status, content range, content length and catalog observation with the stream.

The existing VPS devbox ran the retained Filestash binary from Linux amd64 image manifest `sha256:7399a133945f6f9bc3ff797d23ff81d0a4da96b66355dfbd67293e376ce9f8e9`. The live API reported upstream `f8b026614643161be867838fe4dee4e1a797c8e4` and AGPL. The fixture ID was `holdings-evaluation-task24-20261128-51cebd16bb`.

| Check | Observed in the VPS devbox |
| --- | --- |
| B2 Filestash REST | Authenticated package and nested README listing, exact 177-byte manifest and HTTP 206 with the expected 256 bytes at offsets 4096–4351. |
| Drive Filestash REST through OpenList DAV | Authenticated package and nested README listing, exact manifest and identical HTTP 206 range. |
| Exact native media | B2 file ID and expected object key returned the expected range. Drive file ID and head revision returned the same bytes. Adapter refused the B2 version mismatch and a mismatched object key. |
| Authenticated MCP | OAuth exchange and SSE initialization succeeded on both providers. Each session discovered nine tools. `ls` returned the public archive and `cat` returned the exact manifest. |
| Access denial | Unauthenticated REST and enabled MCP returned HTTP 401. Both browse scopes rejected mismatched principal, absent grant and parent traversal. |
| Shared body search | The read-only VPS catalog `holdings_task66_parquet_20261128` and its actual Tantivy index returned two README hits for the body term `indexing`. Each authorized root returned its own hit and no grants returned zero. The exact catalog observations led to HTTP 200 with all 14,854 expected bytes and HTTP 206 with the correct 256 bytes on both providers. Wrong-root and stale-version requests were denied. The catalog's Drive provider key is `gdrive` and the fixture's native version is its head revision. |
| Mount and limits | Keep native rclone FUSE for parser seek. Filestash's range handler can spool a full non-seekable object on cold cache, so Holdings resolves bounded reads via provider-native APIs. Free-stock kernel mounting and production entitlements still require proof. |

The initial VPS probe used existing server-side credentials in memory for
scoped fixture reads. The temporary process and cache were removed after the
probe.

## Scoped-access follow-up · 2026-11-28

The owner explicitly authorized provider grants, managed deployment with
Lane D, and live search-to-file readback before TASK-68 closure. Two OpenList
service users each received only DAV-read permission (bit 256), one package
root, and disabled LDAP. Both grants passed WebDAV PROPFIND 207, exact media
200, range 206, and write denial 403. The existing managed Filestash on
ovh-app, source revision `8a85e85b`, passed both authenticated root/nested
browses and exact body and range reads with these service users.

The native Backblaze key is restricted to `salem-data`, the retained package
prefix and `listFiles`/`readFiles`. Backblaze returned three package objects,
honored the immutable file ID on HTTP 206 and denied the outside prefix with
401. The broker source at `f8b166c40` consumed an exact B2 observation from the
actual live Holdings search. It returned the full 14,854-byte README and the
correct 256-byte slice. SHA-256 of the whole body matched
`9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79`.

The Drive DAV grant is limited to the retained package. OpenList omits
Google's native ID and revision. A one-time provider-native audit read the
exact Google revision of each of the three approved files, matched the live
Holdings catalog occurrence and verified the full SHA-256. The resulting
managed attestation pins the authorized root, locator, file ID, revision,
length and content digest. The broker has only the scoped DAV credentials
and the attestation. Each exact Drive read validates the complete DAV body
against the attested version before returning the requested slice. It keeps
only the requested slice in memory and rejects changed or unknown files.
Both provider browse paths use the existing Filestash runtime. Lane D owns
the private broker container in the existing ELT project and the
authenticated Holdings browse/read routes.

### Managed acceptance · 2026-11-28

Lane D deployed the existing ELT and private provider broker through Coolify
job `sfqminc6d1jvn6grnkldwyqv`. The running broker image directly reported
source `a5c381759e2f8fb40f6a575c17782bc3dce5a550`. Independent verification
from the existing VPS used the deployed Workbench tailnet API and actual
search term `indexing`. Both hits opened their scoped `docs` listings and
returned HTTP 206 for the complete 14,854-byte README and for bytes
512–767. Complete SHA-256 matched the independently observed provider
bytes, and each 256-byte slice matched its whole response. An unknown
observation returned 404 and an out-of-bounds range returned 416 for both
providers. A separate real test of the updated broker against the 19,439,662
byte Drive archive returned the requested 256-byte slice in 0.87 seconds
within the VPS. The Drive grant covers the three pinned canary revisions.
TASK-69 continues to own broader Holdings deployment and controls.

## Resume

When a Drive file or version is added to the retained canary, verify its
native revision, exact catalog observation, SHA-256 and scope before adding
it to the managed attestation. The current Drive path can only return
historical revision bytes while the scoped DAV response still matches the
attested digest. The broker refuses a mismatch.

[Lane C TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) · [Integration TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69) · [Implementation plan](../../../../../docs/handoffs/HANDOFF-2026-11-28-holdings-development-plan.md) · [Runtime and adapter](../../deploy/filestash/README.md)
