# Native human package inspection release

Prepared by Codex, GPT-6, 2026-10-24. This isolated release is based on live commit
`7eb2981bfb72b2f1341c56aad14a4d6052878769`; it does not roll out main wholesale.

The existing native human preview now links to `/read?package=human-<version>&mode=LIVE`.
Package inspection preserves original-viewer access, exact section/item URLs,
metadata, retained-member metadata, candidates, recorded edges, and RAGFlow Results.
The default imported Read workspace, raw/decoded source readers, AI candidate route,
and legacy previews retain their baseline branches.

Only GET `/api/context/packages/{handle}` is added. AI whole-package handles fail
explicitly as unsupported in this release. No package review/retry/commit mutation
routes or executable write capabilities are exposed. Existing evidence code stays
separate. All package reads resolve the configured approved Live matter and exact
registered source version first. Native preview source/version must match.
Retained objects expose only ID, storage class, URI, content hash, length and times;
`inline_bytes` is neither selected nor granted.

Source pins: U04 reader/result donor `758b19e53` (routing correction reviewed at
`49fbc1c07`), API composition `57965da2bd6da460b42f011add7a1bd315f9e530`.
Only dependencies needed by this route were adapted. Package/lock/API client,
authentication and operating defaults have no changes. RAGFlow's Apache-2.0 license,
upstream commit and exact retained-source hashes accompany its result component.

Six focused synthetic API tests pass; TypeScript/Vite build passes; application lint
has zero errors and 24 existing warnings. The actual production components with
synthetic HTTP passed at 390 and 1440 pixels: native preview, full package, section,
RAGFlow Results, keyboard item selection, exact item reopen, original conversation,
and decoded page replacement. Browser requests were GET only and embedded script
text stayed literal. These are isolated VPS checks, not production acceptance.

Verification root: ovh-files `100.91.190.107`, existing devbox, unique directory
`/home/kasm-user/wb-reader-release-20261024`. Initial logs/profiles remain there.
Final Git-archive validation is recorded separately under the release owner's
exact commit snapshot directory; raw desktop transfer hashes alone are not
Git-archive byte proof. No browser or build was launched on Windows.

Regression source: `api/tests/package_inspection/test_readonly.py`; run with
`--confcutdir=tests/package_inspection` to avoid unrelated global app fixtures.
Browser source: `web/smoke/package-inspection.browser.mjs`; run after production
build with the explicit VPS `SMOKE_BROWSER`, as the non-root devbox user.

Before release the parent must apply the separately reviewed additive SQL
`sql/bootstrap/workbench_reader_package_inspection_20261024.sql` (relative to
Probata root); SHA256 `82a041214fcf8bc170db685263c0710849859db68b72a22f4a908baad85dfa55`.
It grants four required reader tables and seven retained-object columns, with
no password, role, default or schema change. The existing reader connection,
approved Live case configuration and native preview engine must remain bound.
The standard Workbench image builds both web and API; its API entrypoint registers
the new reader router. No provider/model or package dependency is added.

Parent-owned gates remain: review exact source commit, validate its Git archive,
apply minimum grants and read back them, publish/repoint only the intended release,
and observe an existing processed human package on the live product. No push,
deployment, application repoint, database grant application, real-case mutation,
processing, paid inference or owner acceptance was performed by this assembly.

Governance related-update preflight was attempted: capability discovery succeeded,
but the supported Docstore invocation returned downstream HTTP 403. This receipt
records implementation/verification only and creates no new product decision.
