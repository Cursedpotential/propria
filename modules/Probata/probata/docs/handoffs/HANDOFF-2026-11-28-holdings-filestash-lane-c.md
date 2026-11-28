# Holdings Filestash access — 2026-11-28

## Owner-approved production scope

The owner requested actual holdings and selected both cataloged Google Drive
accounts, `salemnet` and `salemnma`. TASK-68 was reopened. The production scope
uses the existing B2 `salem-data` source and the two selected Drives. Keep
production grants on the owner's existing Filestash and Holdings MCP identity.
The previous managed release below applies to the two retained test packages.

Live read-only DuckLake inventory returned one historical B2 observation whose
copy quality is `scrambled`, 101 historical `salemnet` rows, six historical
`salemnma` rows, and six test observations. All 107 historical Drive rows lack
a native file ID. Lane A confirmed that the existing importer and index can
register new exact production observations without changing historical rows.
Lane D verified native Filestash MCP with the existing test presets at
`680e870ab` and owns its managed ingress and production preset changes.

The stored Backblaze master authorized creation of the production key. The
new key is restricted at Backblaze to private bucket `salem-data` and the
capabilities `listFiles` and `readFiles`. The managed broker received only that
scoped key. Native upload authorization returned 401. The previous Drive
OAuth grants are writable. The `salemnet` grant expired, and the active
`salemnma` grant was independently confirmed to request writable Drive scope.
Both accounts need dedicated Google OAuth grants with `drive.readonly`.

Broker source `fb04a8ba3` supports separate credentials and DAV identities for
each registered root, physical B2 bucket mapping, bucket-wide read-only
credentials, and read-only Drive OAuth with exact version checks. The source
passed existing live fixture listings, exact ranges, and DAV identities.
Managed revision `6de40f963`, Coolify deployment
`ue20e1djcxmhqpcuqdnwshbj`, activated the B2 production root. A real owner
search hit opened the native 2,823-byte version through the exact catalog
and broker path. Whole and range SHA-256 matched the provider. Fixture
metadata lookup returned 404, anonymous DAV returned 401, and DAV writes
returned 405. Managed Filestash and its native MCP independently returned
the same full bytes for the production search-hit file. Filestash listed
14 root entries. The native Backblaze cold root enumeration took 16.9 seconds,
and the managed Filestash root listing took 0.01 seconds after the authenticated
session warmed the directory. Actual production Drive browsing and search-hit
opens remain pending owner consent and native registration for the two accounts.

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
cutover.

Coolify job `la3u4q64heh2k6w8cpjwmh3f` finished with direct broker source
`946dfe680`. The live Workbench search `indexing` returned one B2 hit and
one Drive hit. Each opened its scoped `docs` directory, the exact 14,854-byte
README and bytes 512–767 with HTTP 206. Whole-file SHA-256 was
`9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79`.
An unknown observation returned 404 and an invalid range returned 416 on
both paths. Each managed DAV identity returned 207 for listing, 200 for the
same README, and 206 for the same range. Anonymous and incorrect Basic
authentication returned 401 and the read-only operation check returned 405.
The Filestash VPS reached the private DAV listener. The running source and
provider registry contain no OpenList dependency.

Follow-up release `217312188`, Coolify job `isx3xppndhm6scjhs8h8wfzg`,
restricted the live broker to three individual read-only credential file
mounts. Container readback confirmed the exact mount names and every live
B2 and Drive DAV and Workbench check above passed again on that revision.

The existing managed Filestash service `rde5k1xdda3q5fb73o8r9if5` runs the
owner-only Logto ingress from `19c063dca`. The Filestash origin has no
host-published port. Only oauth2-proxy publishes the existing Tailnet port.
The Tailscale service hostname redirects to the canonical
[Filestash HTTPS entry](https://filestash.int.mitechconsult.com/), which
redirects unauthenticated users to Logto. The user's browser reused its
existing Logto session, connected each named preset without storage
credentials, listed `docs`, and rendered `README.md` through both Backblaze
B2 and Google Drive. Filestash displays upload and create controls; the
read-only provider transport rejects writes.

Lane D independently exercised the existing private ContextForge Holdings
server against broker `217312188`. The authenticated client discovered all
nine tools, used `holdings-search` and `holdings-browse` for the two roots,
then passed each returned observation to `holdings-read`. Both exact opens
returned bytes 64–319 of 14,854, with SHA-256
`46ca6dc488560a533868f00a4da363d1bd10950f521e3a6832b5fe21c4260f55`.
Anonymous MCP initialization returned 401. Filestash’s authenticated REST
session, listing, and full reads also passed for both providers. Anonymous
requests to the canonical UI and REST session, browse, and read endpoints
redirected to Logto. [Private Holdings MCP](https://mcp.mitechconsult.com/servers/fe850a62acf4458eb6d6b966ae888bbf/mcp)

- **DEAD** — SuperIndex is retired. Body search uses the shared Holdings backend.
- **PIVOTED** — Holdings uses Filestash for storage access, native provider reads for exact media and the existing shared search API/MCP for full-text. The private broker owns the scoped B2 and Drive credentials and supplies root-specific read-only WebDAV to Filestash.
- **RULINGS** — Canonical plan at `ab0137ebd`. Lead allocated `deploy/filestash/` to TASK-68. TASK-69 owns managed deployment, route changes, ContextForge and integrated release. Provider checks used only the retained owner-approved public scratch.
- **UNCOMMITTED** — Lane commits use explicit paths. Use `git log -- modules/Probata/probata/deploy/filestash/` for the implementation revision.
- **BLOCKED ON OWNER** — The owner approved the Filestash-only Logto cutover, and their existing browser session passed both Filestash previews.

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

## Native access and release scope

When a Drive file or version is added to the authorized scope, verify the
catalog observation, provider file ID and revision, expected content digest
and reader grant. Exact opens use the Google Drive revisions API. The verified
release covers the two owner-approved retained roots. Authorization of further
roots uses the existing Holdings grant and provider registry.

[Lane C TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) · [Integration TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69) · [Implementation plan](../../../../../docs/handoffs/HANDOFF-2026-11-28-holdings-development-plan.md) · [Runtime and adapter](../../deploy/filestash/README.md)
