# Holdings shared production body pilot

- **DEAD** — SuperIndex remains retired.
- **PIVOTED** — Shared Holdings search uses the existing DuckLake catalog and active Tantivy generation. Filestash also has its own bounded native SQLite coverage.
- **RULINGS** — Lane A owns shared production extraction and projection under reopened TASK-66. The TASK-69 coordinator controls the existing shared writer slot and runtime release. The first run uses only the three already registered owner-scoped current provider observations.
- **UNCOMMITTED** — The run used the existing deployed binaries and current catalog. The exact-version reader byte hash matched canonical `ca97a507f5b3273cb2d2cac5e5a91cb1c6b9c7cd`. This handoff is the only file added for the run.
- **BLOCKED ON OWNER** — No owner input remains for the completed bounded batches. Provider-wide inventory and extraction are still open.

## Live VPS receipt

The read-only extraction run `task66-shared-extract-20261129T063507454460Z-2059` opened exactly one verified production version per root on `ovh-files`. A second read confirmed all three provider versions were current. Every full byte count and SHA-256 matched the catalog's independent provider receipt. Production text was decoded strictly as UTF-8 and projected with whole-file byte coordinates.

In the coordinator-confirmed exclusive writer slot, `task66-shared-extract-20261129T063857475121Z-2458` invoked the existing `HoldingsCatalog.project_batch` once as the managed ELT user. It wrote three body projections. Replaying the exact batch wrote zero. The existing DuckLake reader remained read-only, and snapshot 5 stayed unchanged. The writer slot was released.

| Root | Discovered | Selected | Eligible | Extracted | Projected | Replayed provider bytes | Failures, stale, or unsupported |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `salem-data` | 1 | 1 | 1 | 1 | 1 | 2,823 | 0 |
| `salemnet` | 1 | 1 | 1 | 1 | 1 | 293 | 0 |
| `salemnma` | 1 | 1 | 1 | 1 | 1 | 19,335 | 0 |

The named Workbench backend and owner gateway each returned one exact body-only hit per tested root. Each hit resolved to its pinned provider-native ID and version. The fixture search omitted the record and its exact metadata lookup returned HTTP 404. An ungranted Workbench caller returned 403 and anonymous owner-gateway search returned 401.

An independent census retained all 1,009 catalog and index identities with zero stale joins. Body documents increased from two to five. The two fixture bodies were retained. A fresh process reopened the persisted index and repeated all three current-source, body-only, identity and denial checks in run `task66-shared-extract-20261129T063935589711Z-2682`. Both runs observed generation `39f79196d9a59ff0a54f30b5a58e12af71917aef6aad12fe1d134bece0543bb0`.

## Managed restart and next batch

The managed ELT restarted at `2026-11-29T06:54:41.533013231Z`. In VPS run `task66-restart-exact-20261129T065636835874Z-396`, all three original files reappeared in body-only searches on the same generation. Workbench opened each exact version from the hit and matched its full provider SHA-256. Each fixture read returned 404, each ungranted search and read returned 403, and each anonymous search and read returned 401. This verification used the running HTTP catalog and provider broker.

The next three measured candidates revalidated after the first restart in run `task66-batch2-sealed-20261129T065456401407Z-206`. The 312-byte `salem-data`, 3,790-byte `salemnet`, and 3,048-byte `salemnma` files were current, matched their full provider SHA-256, and were absent from the live catalog. Root-only normalized writer evidence is retained as run `task66-batch2-sealed-20261129T065729467637Z-465`.

TASK-69 ran the existing dedicated devbox writer in `task69-batch2-register-20261129T070958843794Z`. One transaction appended precisely three observations. Snapshot advanced from 5 to 6, all 1,009 prior rows matched at decoded field level, and exact replay matched three and inserted zero. The final catalog has 1,012 observations.

Lane A used current owner-scoped metadata from the running HTTP handler, re-read the exact provider versions, and invoked the existing shared Tantivy `project_batch` under the exclusive writer slot. Run `task66-next-body-publish-20261129T071031523093Z-775` wrote three bodies. Replay wrote zero. The prior index identities and body hashes were unchanged, with total index documents increasing from 1,009 to 1,012 and body documents from five to eight. Pre-restart body-only search, exact byte reads, and denial checks passed for each root. Lane A released the writer slot.

TASK-69 restarted the managed ELT once through Coolify job `gl5tt8pxke4qcko70w8o5sze`. The serving container started at `2026-11-29T07:13:39.788000673Z` and returned HTTP 200 health. Run `task66-restart-exact-20261129T071437166511Z-425` verified each new body-only owner search hit through the running gateway and Workbench backend, then used the Workbench hit's exact reference to open the full pinned version.

| Root | New body-only hit | Full bytes and SHA-256 | Fixture exact read | Ungranted search and read | Anonymous search and read |
| --- | ---: | --- | ---: | ---: | ---: |
| `salem-data` | 1 | 312 bytes, matched | 404 | 403 | 401 |
| `salemnet` | 1 | 3,790 bytes, matched | 404 | 403 | 401 |
| `salemnma` | 1 | 3,048 bytes, matched | 404 | 403 | 401 |

Independent post-restart Tantivy inspection found 1,012 documents, 1,012 distinct exact identities, and eight stored bodies. Search and direct index readback observed the same persisted generation `61dcb32b700590fc9318e3bc5ad97934026b6e9b6624685fff84f70187811d97`. The next-file-per-root acceptance passed. Full recursive provider coverage and provider-wide body extraction remain open. [TASK-66](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-66) · [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69)

## Expanded measured production batch

Read-only run `task66-measured-next-20261129T075850379048Z-1406` reused one previously measured direct folder per approved root. It classified live direct entries and examined four previously scheduled candidates per root. One candidate per root was already registered. One `salemnma` candidate was stale. Eight current versions passed exact native lookup, whole-byte SHA-256 and strict UTF-8 extraction. No eligible extraction failed.

| Root | Live direct files | Text files within the single-read limit | Added and verified | Shared production bodies now |
| --- | ---: | ---: | ---: | ---: |
| `salem-data` | 19 | 14 | 3 | 5 |
| `salemnet` | 63 | 8 | 3 | 5 |
| `salemnma` | 498 | 5 | 2 | 4 |

Text eligibility for this batch used the existing complete exact-read path for nonempty `txt`, `md`, `org`, `json` and `csv` files up to 64 KiB. B2 had five other text files outside that check. `salemnet` had two text files outside the check, three Office files, 12 PDFs, two media files, 21 archives and 15 other files. `salemnma` had 476 media files, one archive and 16 other files. Those categories were counted from metadata. Their bodies were outside the extraction scope. The selected folders' child trees remain outside the measured denominator.

Registration `task69-measured3-register-20261129T080233520438Z` committed the eight observations through the existing writer. DuckLake advanced from snapshot 6 to 7, all 1,012 prior rows matched, and replay matched eight and inserted zero. Projection `task66-next-body-publish-20261129T080306546014Z-1525` wrote eight bodies, replay wrote zero, and all prior index identities and body hashes were preserved. The existing ELT remained in service and Lane A released the exclusive index slot after the readback.

All eight owner body-only hits opened their exact Workbench provider version and matched complete SHA-256 across 50,285 source bytes. Each returned 404 for the fixture exact read, 403 for authenticated ungranted search and read, and 401 for anonymous search and read. A fresh process reopened generation `ebe1d386a0f6b155fea54bf198ac0d0ceaaa4152c256bfc1aeab18ab3d23fbdf` with 1,020 distinct index documents and 16 bodies, including 14 production bodies and two retained fixtures. This measurement covers three direct folders. Full-provider inventory and body coverage remain open.

## Remaining exact text in the three measured folders

Read-only run `task66-live-smalltext-20261129T080817239569Z-1881` examined the 27 current, nonempty text listings within the single exact-read limit. Four `salem-data`, four `salemnet`, and three `salemnma` versions were already registered and current. Ten B2 and four `salemnet` versions passed new current-version and full-byte checks, totaling 173,360 bytes. No previously registered versions had changed and no decoder or provider errors were recorded. TASK-69 dispatched the existing exclusive writer for exactly those fourteen versions. Read-only run `task66-next-current-20261129T082028373892Z` rechecked all fourteen current provider pins immediately before import.

Registration `task66-batch4-register-20261129T082044919679Z-144504` inserted fourteen through the existing devbox writer and advanced DuckLake from snapshot 7 to 8. Exact replay matched fourteen and inserted zero. All 1,020 prior rows matched at decoded field level. Projection and readback run `task66-next-body-publish-20261129T082102156687Z-2191` added fourteen bodies with zero replay changes. The prior index identities and body hashes matched.

All fourteen owner-scoped body-only Workbench and gateway hits resolved to their exact provider versions. Opening from each Workbench hit matched full length and SHA-256. Fixture exact reads returned 404. Authenticated ungranted search and read returned 403. Anonymous search and read returned 401. Independent live Tantivy readback reopened generation `36875d93b88ccbb5305a9e5f8c7af0eb0fb1bd2d90e6c4994080537772fdca74` with 1,034 distinct index documents and 30 bodies. Production body totals are 15 `salem-data`, nine `salemnet`, and four `salemnma`, with two retained fixture bodies. The ELT stayed online and the exclusive writer window was released.

The remaining two eligible `salemnma` listings shared a filename. Redacted diagnostic run `task66-live-smalltext-20261129T081143404349Z-1987` confirmed the duplicate-name exclusion. In protected run `task66-native-drive-duplicates-20261129T081553181596Z-254`, both items had distinct native IDs, independently verified parent/root membership and current head revisions, and complete native revision SHA-256 receipts. The original broker required leaf-name uniqueness even for an exact read. Lane C published the explicit-ID duplicate-leaf fix in `f194a9057`. The three directly measured folders have 25 searchable current versions among 27 bounded text listings. Provider-wide coverage and other formats remain open.

## Duplicate-name broker acceptance

The first Coolify deployment, `ya2ad3au4nfcdsven0zmwuts`, used the previous pin. TASK-69 corrected the pin to canonical `877d7476c`, which includes `f194a9057`. Coolify job `jd9qnux3ce6hph99fp8xqkem` restarted the existing healthy ELT at `2026-11-29T09:13:46.207554582Z` and the provider broker at `2026-11-29T09:13:46.53480716Z`. The installed Drive provider bytes matched the canonical file hash.

Independent VPS run `task66-managed-dupe-preflight-20261129T091513569992Z` verified both distinct native file IDs, current head revisions, and complete byte lengths and SHA-256 against the protected receipt through the deployed broker's exact read. An authenticated path-only lookup returned HTTP 409 `ambiguous_identity`. Anonymous broker exact read returned 401 for each. For both exact source candidates, ungranted Workbench search returned 403, anonymous Workbench search returned 401, and fixture metadata returned 404. Owner-scoped catalog metadata also returned 404 because both versions remained unregistered at this checkpoint.

TASK-69 then assigned the exclusive existing writer slot for the two verified observations. Protected preparation run `task66-dupe-prepare-20261129T091731534901Z` repeated both provider opens and confirmed searchable UTF-8. Registration run `task66-salemnma-dupe-register-20261129T091809582725Z-154404` inserted exactly two distinct native occurrences at DuckLake snapshot 9, up from snapshot 8. All 1,034 prior rows matched at decoded field level. Replay matched both and inserted zero.

Projection run `task66-salemnma-dupe-publish-20261129T091842250131Z-483` wrote two bodies with zero exact-replay changes. The prior index identities and body hashes matched. A local path-only test helper needed correction after the projection committed. The full rerun `task66-salemnma-dupe-publish-20261129T091932108528Z-572` wrote zero changes and passed both owner-scoped Workbench body-hit opens. Each hit resolved to its own native ID and immutable revision and matched its complete provider hash. For each file, fixture exact read returned 404, authenticated ungranted search and read returned 403, and anonymous search and read returned 401. Path-only lookup continued to return 409. Lane A released the writer slot.

A fresh reader on the same serving ELT reopened generation `21cefc4690a48387d63a3fa18524dbf04825ad11d311a8d0788d9a6a350df7b9`, with 1,036 distinct documents and 32 bodies, including two fixtures. Shared production totals are 15 `salem-data`, nine `salemnet`, and six `salemnma`. All 27 bounded text listings in the three measured direct folders have verified current shared bodies. Provider-wide inventory and other-format extraction remain open.

## Larger text, native PDF, DOCX and additional folders

Live inventory run `task66-format-folder-census-20261129T092414784782Z` measured six known direct folders on the VPS. The three additional folders contained one `salem-data` file, six `salemnet` files and eight `salemnma` files. All six direct scopes contained 595 current file listings. Their child trees remain outside that denominator.

Read-only preflight `task66-native-formats-20261129T092534597914Z` verified seven unregistered, current provider revisions and their complete source SHA-256. It also recorded a separate hash and source coordinates for each extracted body. The larger plain-text files used the existing 64 KiB exact read repeatedly. The PDF used the installed native Poppler `pdftotext` 24.02.0 converter. The DOCX used the installed Pandoc 3.13 converter. One already registered `salemnma` candidate was skipped. All seven admitted extracts passed.

| Root | New verified bodies | Complete original bytes read back from Workbench | Extraction |
| --- | ---: | ---: | --- |
| `salem-data` | 2 | 133,225 | Larger UTF-8 and additional-folder UTF-8 |
| `salemnet` | 4 | 325,741 | Native PDF, DOCX, larger UTF-8 and additional-folder UTF-8 |
| `salemnma` | 1 | 33,328 | Additional-folder UTF-8 |

Registration `task66-native-format-register-20261129T092952575164Z-154949` added exactly seven observations through the existing writer. DuckLake advanced from snapshot 9 to 10, preserved the prior 1,036 observations, and matched all seven on replay with zero inserts. Projection `task66-native-format-project-20261129T093142535149Z` reused the exact readers and converters, verified the prepared body hashes, and added seven bodies with zero replay changes. It preserved all prior index identities and body hashes.

All seven owner-scoped body-only hits opened the complete pinned original through Workbench. Each range matched the provider identity and length, and the full SHA-256 matched across 492,294 bytes. For every file, fixture exact reads returned HTTP 404, authenticated ungranted search and read returned 403, and anonymous search and read returned 401. Lane A released the writer without a restart or provider mutation. Independent readback reopened generation `b2d0a28ce4982a88589727e1366725377134901f508ef2a4fb414960813f136a`, with 1,043 distinct exact documents and 39 bodies, including 37 production and two fixtures. Shared production totals are 17 `salem-data`, 13 `salemnet`, and seven `salemnma`. Full provider inventory, remaining folders, media, archives and untested document formats remain open.

## Further folders and image OCR

Live census `task66-next-folder-census-20261129T102059022529Z` measured one additional direct folder per root, yielding five `salem-data` files, one `salemnet` file, and one `salemnma` file in the added scopes. Three of those listings yielded new eligible text. In earlier measured folders the same run found candidates for larger UTF-8, native PDF, DOCX, HTML, and image OCR. Archive contents and additional child folders remained outside the pass.

Protected preparation `task66-next-mixed-formats-20261129T102136194658Z` verified nine current unregistered versions. The original SHA-256 and byte length and the separately extracted body hash were recorded for each. The image OCR samples used Tesseract 5.3.4 with the installed English data. The batch reused Poppler for the PDF, Pandoc for DOCX, and strict UTF-8 for plain text. Three candidates were already registered. Five HTML candidates failed preflight and were excluded. A bounded prefix read confirmed UTF-8 in the tested prefix of each HTML file. The full extraction failure remains to be diagnosed.

TASK-69 ran the existing dedicated catalog writer. The decoded readback and exact replay receipt `task69-remaining-folders-register-20261129T102851260764Z` confirmed nine new observations, preserved the prior 1,043 rows, and matched all nine on replay with zero additional inserts. DuckLake advanced from snapshot 10 to 11.

| Root | New body hits and exact opens | Original bytes read back | Formats |
| --- | ---: | ---: | --- |
| `salem-data` | 2 | 355,051 | Larger UTF-8 and additional-folder text |
| `salemnet` | 5 | 812,731 | DOCX, image OCR, larger UTF-8, PDF and additional-folder text |
| `salemnma` | 2 | 80,281 | Image OCR and additional-folder text |

Projection and live acceptance `task66-mixed-format-project-20261129T103230905615Z` added nine bodies and verified zero projection changes on exact replay. The prior index identities and body hashes matched. Every owner Workbench body-only hit opened the complete original from its pinned provider ID and revision. Each range and the reassembled source SHA-256 matched across 1,248,063 original bytes. Authenticated ungranted search and read returned 403, anonymous search and read returned 401, and fixture exact reads returned 404 for all nine. An independent fresh index reader matched generation `ed7188bc356afc0d1124618580b060bc24bdaa7940607800b9145eed8652a798`, with 1,052 distinct documents and 48 bodies, including 46 production and two fixtures. Production body totals are 19 `salem-data`, 18 `salemnet`, and nine `salemnma`. The ELT remained in service and the writer slot was released.

## Recovered HTML and the next cross-root batch

The initial full-file check `task66-exact-html-diagnosis-20261129T104612712981Z` verified the pinned originals for all five Salemnet HTML files. All five failed strict UTF-8 beyond the previously checked prefix. The repair run `task66-exact-html-repair-20261129T104856310419Z` reused the UTF-8 replacement behavior in `server/tools/extractors/html_text/_common.py` and lxml visible-text parsing from the existing devbox. Across 113,884 original bytes, the decoder found ten invalid bytes. The five visible bodies contained zero replacement characters. The protected receipt recorded each immutable source version, full original SHA-256 and size, decoder, separate extracted body SHA-256 and source coordinates.

Protected packet `task66-census-mixed-preflight-20261129T105102278753Z` sealed the five HTML and seven further production versions discovered by the native census. All twelve were current and unregistered at preflight. Five additional B2 PDF-named entries failed the PDF signature check, five image candidates failed the supported dimensions or encoding check, and three B2 versions no longer matched provider current metadata. Three Salemnma text candidates were already registered. The writer received only the twelve accepted versions.

| Root | Body-only hits and exact opens | Full source bytes | Extracted formats |
| --- | ---: | ---: | --- |
| `salem-data` | 1 | 46 | Plain text |
| `salemnet` | 9 | 309,814 | Five HTML, DOCX, image OCR, PDF and plain text |
| `salemnma` | 2 | 17,750 | Image OCR and plain text |
| **Total** | **12** | **327,610** | |

TASK-69 ran the existing catalog writer in `task69-html-census-register-20261129T105340552917Z`. DuckLake advanced from snapshot 11 to 12. It inserted twelve observations, preserved all 1,052 prior rows, and matched all twelve on replay with zero inserts. Lane A added twelve bodies using the existing exclusive Tantivy projection in `task66-census-html-project-20261129T105607885710Z`. The replay wrote zero and all prior indexed identities and body hashes matched.

The first acceptance invocation used a search page size of 200, above the deployed HTTP maximum of 100. Read-only rerun `task66-census-html-live-verify-20261129T105746176170Z` used 100 and rehashed every stored body against its protected receipt. The owner gateway and the named Workbench backend found all twelve using body-only search. All twelve Workbench hit references returned their exact original ranges and matched the complete sealed SHA-256. Fixture search omitted every result and fixture exact reads returned 404. Authenticated ungranted search and read returned 403, and anonymous search and read returned 401. The fresh index check matched generation `fc3ac951f586e077b79def75a2025f3aced7dfdf4bf4bb0ebac2f065cccb4331` with 1,064 distinct documents and 60 bodies, including two fixture bodies. The 58 production bodies are 20 on Salem-data, 27 on Salemnet, and 11 on Salemnma. The ELT stayed online and the exclusive slot was released.

TASK-69 independently replayed one repaired HTML hit through the named owner backend and matched its SHA-256 across 20,633 exact original bytes. The live Workbench tailnet HTTPS caller with no Holdings grant received 403 for both search and exact read. Canonical HTTPS redirected the unsigned caller to sign-in for both requests. TASK-69 separately matched 1,052 prior index fingerprints and twelve new documents.

## Terminal native provider census

Protected run `task66-provider-census-20261129T105922020722Z` reaches the terminal cursor for all three approved read-only roots. The census resumed four checkpoints in order, starting at `task66-provider-census-20261129T104510157361Z`. It follows live provider listings during that window. An independent VPS receipt reopened all four checkpoints, matched their root-scope fingerprints and monotonic counts, reconciled format totals, checked both Drive native ID sets and verified the B2 null cursor and both empty Drive queues. The final checkpoint was written at 11:09:18 UTC. It reported 4,902,528,085,591 bytes in listing metadata.

| Root | Current files listed | Downloadable native version in listing | Traversal complete | Production bodies in shared Tantivy |
| --- | ---: | ---: | --- | ---: |
| `salem-data` | 1,070,870 | 1,070,870 | 690 B2 pages, null next cursor | 20 |
| `salemnet` | 138,381 | 136,835 | 10,546 Drive folders, empty queue | 27 |
| `salemnma` | 1,579 | 1,573 | 8 Drive folders, empty queue | 11 |
| **Total** | **1,210,830** | **1,209,278** | **All three roots terminal** | **58** |

The B2 listing includes fourteen objects under operational or fixture prefixes. The body batch excluded them. The Drive listings include 1,546 Salemnet and six Salemnma Google-native items without a downloadable binary revision. The Drive traversal counted 1,604 Salemnet and 70 Salemnma items with same-name siblings by native identity. The source-version figures above come from listing metadata. Exact byte opens and extraction were tested separately on the admitted batch.

| Metadata format class | Salem-data | Salemnet | Salemnma |
| --- | ---: | ---: | ---: |
| UTF-8 candidate | 251,536 | 36,300 | 9 |
| HTML | 9,621 | 5,734 | 0 |
| PDF | 2,591 | 1,206 | 0 |
| Office | 2,681 | 570 | 0 |
| Image | 318,217 | 38,320 | 1,530 |
| Audio or video | 18,565 | 6,550 | 4 |
| Archive | 6,479 | 1,386 | 3 |
| Other | 461,180 | 48,315 | 33 |

The final pass kept the same B2 continuation and requested up to 10,000 results per page. Three retryable page attempts recovered. Salemnet batched up to twelve already-discovered parent IDs per request and validated each returned child's parent before admitting it. That pass completed 9,914 folders in 971 API pages, rejected incomplete responses, and kept the separate Salemnma root binding. [Backblaze list file names](https://www.backblaze.com/apidocs/b2-list-file-names) · [Google Drive files.list](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/list)

The census and twelve-file acceptance are complete. TASK-66 remains open for production body indexing. The counts establish the scale of the remaining work. Filename suffixes are format candidates and native version presence is metadata. Eligibility for the remaining files still needs format validation, extraction and a current exact-version read. The existing coordinator-owned catalog and Tantivy writer sequence remains the publication path. [TASK-66](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-66) · [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69) · [Engram handoff](https://mcp.getengram.app/api/v1/conversations/conv_BmpZz3CGClaY3MkCLKuJW)

## Sustained extraction readiness and VPS timings

TASK-66 timed the same 21 previously verified production versions from the nine-file and twelve-file batches. The sample held 1,575,673 exact original bytes across Salem-data (three), Salemnet (fourteen) and Salemnma (four). Each read was matched to the pinned source and full SHA-256. The extraction replay also matched every prior body SHA-256 and its source coordinates. The timings cover this selected small-file mix.

| Run | Verified files | Read and SHA seconds | Extraction seconds | Verified files per minute for measured scope |
| --- | ---: | ---: | ---: | ---: |
| `task66-production-extraction-timing-20261129T111708754451Z`, existing ranged reader and converters, serial | 21 | 267.407 | 10.656 | 4.53 including extraction |
| `task66-production-whole-read-timing-20261129T112319994421Z`, native whole reads, serial | 21 | 153.383 | — | 8.21 read only |
| `task66-production-two-read-timing-20261129T112530941526Z`, native whole reads, two concurrent requests | 21 | 82.527 | — | 15.27 read only |

The existing ranged run completed in 278.064 seconds. Exact retrieval and hash validation consumed 96.2 percent of that time. The median extraction time was 0.155 seconds for the two native-text PDFs and 2.401 seconds for the four standalone OCR images. The two whole-read runs used the deployed `verify_exact_media` primitive and reconciled the current provider pin and root before admitting any result. Both passed all 21 source hashes. The serial whole-read median was 1.299 seconds on Salem-data, 8.821 on Salemnet and 7.556 on Salemnma. The comparison establishes a faster exact-read primitive and a tested two-read limit for this sample. It leaves the sustained publication rate, provider quota effects and corpus completion date unmeasured.

The existing VPS devbox had an effective CPU quota of four cores and an 8 GiB memory limit. Poppler, Pandoc, Tesseract, Pillow, lxml and pypdf were present. The Python PDF fallback in `server/tools/extractors/extract_text.py` requires `pdf2image` and `pytesseract`, both absent from this devbox environment. The deployed exact-read helper and the live ELT were present and healthy. The first PDF-OCR probe `task66-real-pdf-ocr-20261129-112444004533Z` skipped six Salemnet files above its whole-document limit of six pages and six stale Salem-data pins. Earlier extraction preflight also recorded five invalid PDF signatures and five image size or encoding refusals. Such dispositions remain part of coverage.

The page-level follow-up `task66-real-pdf-page-ocr-20261129-112643180989Z` read five pinned Salemnet PDFs and checked thirteen selected pages. Twelve pages already had native text. One sparse-text page in a twelve-page PDF yielded 1,365 OCR characters. The complete 249,672-byte source was read and SHA-256 verified in 18.514 seconds. Poppler rasterized the selected page in 0.603 seconds and Tesseract processed it in 3.220 seconds. This validates the installed CLI fallback on one real sparse-text page. The remaining pages of that PDF were outside this measurement.

### Resumable dispatch boundary

The existing provider enumerators, exact whole-stream verifier, converters, catalog importer and persistent Tantivy projection are reusable. TASK-69 independently checked the VPS Temporal visibility and configuration. The older inventory schedule is paused. The source workflow `native_extraction_workflow_v1` admits native AI collection members for Semantica. The Holdings Temporal publication workflow owns provider-mutation receipts. A durable provider-to-Tantivy file sweep still needs its own dispatch wiring within the approved existing Holdings and Temporal architecture. The live ELT attaches read-only and serves queries while the dedicated TASK-69 catalog writer and exclusive Tantivy writer handle sealed publication batches.

The completed census protects its root cursors, counts and bounded samples. Its Drive checkpoint records visited native IDs. Sustained processing needs fresh enumeration into bounded private work manifests that carry each candidate's current immutable version. Put opaque work references, retry and recovery history in the existing Temporal runtime, and use the approved existing PostgreSQL boundary for durable Holdings checkpoints. Preserve exact source and body digests, report stale, retryable and unsupported outcomes, and advance publication state after catalog and index readback through the existing sole writer. A pilot should interrupt and resume between catalog commit and index commit, prove zero duplicate and replay effects, verify complete pinned owner reads and ungranted denials on the deployed path, and record sustained provider, converter and writer throughput. TASK-69 retained release and writer control while the readiness checks were read-only.

| Stage | Reused implementation and durable recovery |
| --- | --- |
| Enumerate | Reuse checked provider-native B2 continuation and the verified Drive parent queue. Commit a private bounded manifest and its next cursor or queue state together. Each row pins the provider/account/root, native ID/version, locator and size. A restarted listing reopens the same queued page before advancing the cursor. Distinct same-name siblings retain their IDs. |
| Read and extract | Reuse `ProviderBroker`, exact `open_occurrence` and `verify_exact_media`. The verifier closes its stream, so the production composition needs a reviewed bounded way to capture verified bytes for converters during that same read. Recheck the current pin and ancestry, use the existing format converters, and retain the format, extraction method/version, source/body digest and typed outcome. A stale version is refreshed through enumeration. Retryable I/O retains the pinned job. Unsupported or damaged inputs retain a terminal disposition. |
| Publish | Reuse the dedicated `HoldingsCatalog.import_observations` session and existing Tantivy `project_batch`. Persist the prepared immutable observation so replay compares identical records. If registration committed before interruption, verify the exact catalog observation, reopen or re-extract the same version, and reconcile the current index before attempting projection. Advance the published checkpoint only after scoped readback. |
| Accept | On actual VPS records, interrupt one bounded run between registration and projection, then reopen its checkpoint. Confirm exact replay and preservation of previous entries. Verify body-only owner search to complete pinned source bytes, authenticated ungranted and anonymous denial, and resource and timing measurements across readers, converters and the serialized writer. |

The two-read measurement defines a VPS-tested starting concurrency for a future approved trial. Source bytes and raw file names stay in the authorized processing boundary. Archive expansion, Google-native export policy and provider-wide publication remain separately measured coverage.

### Live checkpoint authority probe

The approved architecture names existing PostgreSQL for scan checkpoints and Temporal for workflow history. A read-only VPS inspection of the deployed Holdings PostgreSQL connection found 29 relations in the active catalog schema, all DuckLake metadata. The serving principal could read all 29 and insert into zero. The connected database exposed zero non-DuckLake checkpoint, manifest, inventory, operation, workflow, sweep or job candidates in the probe. This establishes the catalog connection's actual scope. TASK-69 independently inspected the deployed Proffer worker's platform database in a read-only transaction through its existing platform runtime identity. The live intake schema holds transfer and package/purge receipts. Context manifests require their own raw and normalized generations, and extraction run records have a processing telemetry contract. The coordinator found zero compatible provider page and cursor checkpoint tables or routines under that runtime identity.

The source contract in `sql/0101_holdings_operations.sql` ties `intake.holdings_operation` and `intake.holdings_operation_event` to admitted provider mutations and immutable present or removed events. Read-only sweep pages need durable manifest admission, cursor/queue state, retry dispositions and exact publication recovery. TASK-69 is taking the decision on dedicated checkpoint records in the existing operational PostgreSQL database to the owner. The checkpoint must commit a protected provider page and cursor together, retain typed per-file outcomes and reconcile the exact catalog and index receipts after interruption. The coordinator holds dependent source implementation and the shared writer at this boundary.
