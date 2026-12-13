# Free multipass AI-chat extraction — December 13, 2026

[TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22) · [TASK-314](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-314)

- **DEAD** — Skip paid fallback and model comparisons across the entire corpus.
- **PIVOTED** — Use the existing exact source pins and manual examples. Run local deterministic detection before separate semantic extraction and omission checks.
- **RULINGS** — Extraction must run at zero per-call cost and retain exact words, attribution, qualifiers, and case detail. Reuse the prior manual examples. Multiple passes should have distinct purposes. Evaluate Microsoft's NER separately from event and claim extraction.
- **UNCOMMITTED** — Only private task scripts and outputs under `/home/kasm-user/work/task22-free-extraction-20261213` on the existing Linode devbox. No application, data, external API, routing, deployment or production workflow writes. Local model children closed after each run.
- **BLOCKED** — The two tested local generative models failed detail recovery on the held-out case source even though they could return exact quotes. Typed AI-chat candidate publication from TASK-314 is still pending.

## Live source and results

The input came from the normal Workbench retained Context publications. The historical [manual example collection](https://github.com/Cursedpotential/propria/tree/f5ded3b57/docs/planning/intermediate-intelligence-20261113/manual-example-20261124) supplied real prompt examples and held-out annotations. Case source text and derived candidate payloads remain in the private devbox task directory.

| Operation | Observed result |
| --- | --- |
| spaCy 3.8.14 with `en_core_web_sm` 3.8.0, eight user turns, 1,729 characters | Five place/organization mention candidates with five exact offset readbacks. Four distinct casefolded text/label keys. This is span integrity, not tested entity accuracy. |
| Microsoft-origin Presidio analyzer 2.2.366 | Zero phone, email, or date candidates at the selected threshold in those same eight turns. No anonymizer used. |
| LangExtract 1.7.0, local Qwen2.5 0.5B Q4_K_M | On an actual technical turn, both passes repeated the same full quote, including an incorrect event label. A held-out 588-character case window contained ten manual reference spans. The model copied the whole window as one claim, recovered zero reference spans as typed units, and three non-exact results were rejected. The second pass added zero accepted candidates. |
| LangExtract 1.7.0, local Qwen2.5 1.5B Q2_K | Early probe grammar let a generic attributes object reach LangExtract as text and was corrected. The corrected run on a narrower 380-character window containing seven manual reference spans copied the whole window once, recovered zero typed reference spans, and rejected one non-exact result. Window and prompt differ from the 0.5B run. |

## Resume within the existing extraction lane

Keep the deterministic pass as a candidate span finder with registry matching and no identity creation. NLTK is available as a sentence-boundary utility if needed. Microsoft Azure AI Language NER has a separate quota-limited free tier and its container is metered. Presidio runs locally for detection. No Azure request or provisioning took place.

Use the approved existing LangExtract recipe and model adapter. Choose the next verified zero-cost semantic route that fits available hardware and authorized data handling. Reuse the manual case excerpts to demonstrate distinct source-grounded claims or events. Run the second semantic pass only for omissions, attribution, and qualifiers with the surrounding turns available. Preserve conflicting roles/types for review; deduplicate the same candidate, not distinct readings that share a source span. A full-window exact quote does not count as recovering its individual annotated units.

Only after a candidate survives that check, connect the existing candidate, review, and typed publication flow. Verify one real claim, source attribution, exact quote, and review result opens again in Workbench before any corpus expansion.
