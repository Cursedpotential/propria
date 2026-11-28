# Behavioral analysis worked example

All example people, statements and events are fictional. The fixture demonstrates record structure, not a finding about a real person.

An available message says: “I love you. I want us to work things out.” Another source says: “I remember B telling me that A never asks about visits. I do not remember the exact day.”

## Records created

| Record | Result |
|---|---|
| OBS-1 | The message contains affectionate and reconciliation wording. It does not establish sincerity or intent. |
| OBS-2 | A third party reports remembering an adverse statement. The report's date and accuracy remain uncertain. |
| ANN-1 | A versioned descriptive category tentatively matches the affectionate wording. |
| ASSOC-1 | The events might overlap; temporal evaluation and date resolution are still needed. |
| ER-1 | The uncertain recollection is insufficient to support the proposition that the two events overlapped. |
| PATTERN-1 | A possible recurring connection is retained as insufficient-data, with alternatives and disconfirmation tests. |
| RECON-1 | Event identity is deferred; recurring topics do not establish the same occurrence. |
| ASSESS-1 | The proposition remains unresolved. |
| GAP-1 | Identify the date and original communication or independent date anchors. |
| ISSUECARD-1 | Summarize the narrow issue without claiming a proven pattern. |
| IMPACT-1 | Show which association and pattern assessment would require review when source information changes. |
| PACKET-1 | Freeze the extraction attempt and reference all independently persisted outputs. |

The existing timeline engine supplies any temporal-overlap result. This layer stores what that result means for the hypothesis, which assumptions remain unresolved, and which evidence would change the assessment.

If later evidence establishes timing, create new assessments and revisions. If it shows different periods, retain the initial candidate and its rejection history. If a broad corpus establishes repeated overlap, still evaluate comparison periods, source independence, alternate explanations and what was known at the time before making stronger claims.

The same forms can express a reported demand tied to child contact, a changed account, a third-party allegation chain, a restriction or dependency, or an attempted reconciliation. Define each category with explicit inclusion and exclusion criteria. The schemas do not implement a validated psychological detector or infer diagnosis from language.

## What this adds to the eight outputs

These are intermediary objects and assessments. They populate the existing Evidence, Chronology, People, Parenting/Orders, Issues, Investigation, Strategy and Litigation views by reference. No new primary report is required for each observation, hypothesis or review.
