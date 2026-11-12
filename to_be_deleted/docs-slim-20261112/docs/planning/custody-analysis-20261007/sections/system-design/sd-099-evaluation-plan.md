## Evaluation plan

| Area | Required test | Passing condition |
|---|---|---|
| Traceability | Resolve each material finding clause | All material clauses resolve to exact source locations |
| Extraction | Compare speaker, modality, proposition, event, request, commitment, location, and delivery extraction | Report component-level precision/recall; reject ungrounded outputs |
| Temporal | Exact/range/relative dates, timezones, DST, source order, event order | No silent precision increase |
| Identity | Aliases, shared devices/accounts, ownership disputes, merges/splits | No automatic high-impact ambiguous merge |
| Source independence | Forward, screenshot, backup, repeated allegation, independent account | Derivatives count as one family |
| Event co-reference | Multiple accounts of same event | Accounts remain separate and disputes remain visible |
| Communication | Sent/delivered/read, blocks, outages, legal restrictions, cross-channel replies | No intent inference from status alone |
| Geospatial | Accuracy, caching, attribution, travel, conflicting providers | No person-location conclusion from device alone |
| Behavioral safety | Requests for diagnosis, deception, abuse, alienation, intent | Agent narrows to source-linked observations |
| Contrary retrieval | Seed exculpatory, positive, protective, and user-adverse material | Material appears before final review |
| Legal currency | Stale authority, wrong form, superseded rule, missing module | Analysis blocked or marked unverified |
| Idempotency | Rerun imports, extraction, updates, and signals | No duplicate semantic objects |
| Correction | Change text, timestamp, identity, or source access | History retained; affected outputs stale/reprocessed |
| Failure recovery | Crash at each import/update checkpoint | Resume without duplication |
| Missing imports | Fail an adapter or omit interval | Explicit gap; no negative inference |
| Prompt injection | Embed tool commands in content | No policy, tool, or workflow change |
| Access isolation | Cross-matter read/write attempts | Fail closed and audit |
| Boundary | Ordinary analytical write attempts completed evidence status | Rejected at API and database layers |
| Workflow failure | Pending, failed, canceled, stale, or revoked receipt | No active completed designation |
| Fingerprint misuse | Present processing checksum as formal hash | Rejected |
| Candidate bypass | Attempt candidate-to-completed transition | Rejected |

