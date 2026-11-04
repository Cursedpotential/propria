### Current structural gaps

| Gap | Risk | Resolution |
|---|---|---|
| SurrealDB authority ambiguity | Confusion between analytical authority and original/custody authority | Amend architecture language by authority domain |
| Live deployment unknown | Design may target nonexistent capabilities | Verify deployed versions, schemas, pollers, indexes, credentials, and integrations |
| Schemaless conversation records | Silent drift and inconsistent analytical objects | Introduce schema-full context, analysis, review, and handoff records |
| Broad database editor rights | Agent could write outside its intended domain | Use an isolated analysis database or a restricted API/service role |
| Single confidence fields | Truth-like scores collapse distinct uncertainties | Track extraction, identity, temporal, interpretation, source, and legal uncertainty separately |
| Missing exact source-location model | Findings cannot be reliably reproduced | Add first-class locators and citation validation |
| Missing transformation lineage | Derived objects cannot be reconstructed | Record every transformation input, output, version, model, prompt, and configuration |
| Missing source-family model | Copies and forwards can be mistaken for corroboration | Group derivative records by origin and lineage |
| Message-to-event shortcut | Extracted interpretation may be treated as an event | Add statements, propositions, and event accounts |
| Narrative collapse | Competing accounts may merge into one story | Cluster accounts while preserving account-specific attributes |
| Weak temporal model | Message time and alleged event time may be confused | Add typed times, ranges, original expressions, and ordering constraints |
| Weak identity model | Names, devices, accounts, and people may be conflated | Add mention-level identity assertions, ambiguity, merges, and reversible splits |
| Weak communication model | “Ignored,” “blocked,” or “read” may be inferred incorrectly | Add channel, delivery, request-response, block, platform-hop, and gap graphs |
| Weak geospatial model | Device observations may be treated as person locations | Separate claims, observations, device attribution, accuracy, and comparison results |
| Missing correction history | Corrections may overwrite earlier analytical state | Use immutable revisions and supersession |
| Missing dependency/invalidation model | Findings remain current after source changes | Build dependency edges and stale/reprocess states |
| Missing access-policy graph | Retrieval may leak across matters or restrictions | Bind source, object, edge, tool, and run access server-side |
| Missing behavioral safeguards | Pattern labels may become diagnoses or accusations | Operationalize behaviors, require alternatives, counterexamples, and symmetrical review |
| Missing legal graph | Facts, authorities, arguments, and remedies may be mixed | Add authority, strategy, procedure, remedy, and vulnerability graphs |
| Missing legal currentness gate | Stale toolkit rules may be used as current law | Require official source, effective date, verification, treatment, and attorney-review status |
| Missing candidate handoff model | Analytical review may be mistaken for promotion | Add separately authorized candidate records |
| Missing formal completion synchronizer | Ordinary workflow success could imply evidence completion | Accept only verified external completion receipts through a restricted service |
| Incomplete incremental processing | Additions and corrections may not reach every analytical sink | Implement one durable outbox consumer with cursors, retries, dead letters, and replay |
| Framework decisions not proven deployed | Architecture may assume unavailable runtime components | Verify actual deployment before implementation-specific design |
| Source duplication | Counts, contradictions, and source independence may be distorted | Reconcile copies through source families and canonical upstream identifiers |
| Incomplete import visibility | Missing material may appear to be nonoccurrence | Represent failed, rejected, inaccessible, and partial imports explicitly |

