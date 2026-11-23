# Claims frontend research and independent reviews

Research `/root/claims_frontend_audit`, explicit model `gpt-6.2-sol`; preserved and reconciled by Codex on 2026-11-22. Source-only: the agent made no edits, ran no project commands, and claimed no deployment or live acceptance. Initial snapshot `09c2c563c`, integrated baseline `a675f306d`. The shared checkout advanced while the audit ran. Runtime evidence belongs to the dated receipt.

## What Claude added

| Increment | Existing source and actual capability |
|---|---|
| `f5523625a` | Workspace mounts Analysis-backed Claims/Timeline through bounded `GET /api/timeline`; distinct claim, event, undated and place reads; response anchors carry exact reader pins |
| `8c4713975`, `ebe287bdc` | S3c/S4 retain exact Brain run/documents and source mapping; waiting strip and Activity open the held batch in Processing; P3 lists actual quotes/source turns and sends explicit keep/reject decisions |
| `ca91619ec`, `16e2679c3` | S5 maps kept claims/events, verifies source hashes, protects review revisions and writes one partial Conversation Analysis Packet per selected conversation/run |
| `09c2c563c` | P3 polls publication status, invalidates result queries after completion and links receipt counts to package Claims/Timeline |
| `a675f306d` | Integrates the previously dirty Go/Python/journal/route registrations and selected-SBV sibling; this supersedes the initial incomplete-registration observation |

Relevant source under `modules/Probata/probata/`: `modules/workbench/web/src/components/review/candidate-decision.tsx`, `src/app/processing/page.tsx`, `src/app/unit-workspace/analysis-timeline.tsx`, `src/lib/analysis-timeline.ts`, `modules/workbench/api/app/runtime/analysis_timeline.py`, `app/service/analysis_timeline.py`, `app/service/analysis_timeline_query.py`, `server/review/held_batch.py`, `server/temporal/package_analysis_projection.py`.

## Eligible increment and source findings

The closest reusable sibling is P1/P2's `use-package-review-drafts.ts`, paired with `metadata-decision.tsx` delivery/retry handling and `review-relevance.tsx`. The initial P3 implementation used one storage key per package/workflow/file/batch, silently replaced unreadable storage with an empty draft, and sent even after a storage-write failure. A 409 carrying a competing decision could be accepted if workflow/target/revision happened to match.

P3's backend already accepts candidate-keyed relevance (`server/review/models.py` CandidateDecision). The publisher validates target membership and projects relevance for explicitly ticked candidates. Claims/Events already return it in `ItemReview`. The initial client omitted that request field and the published rows hid it. Reuse the existing three-state control and retain explicit keep; a relevance edit must not silently select another candidate. Applied values must come from the actual stored decision, not the current browser draft. Legacy applied decisions with no relevance map make no explicit new relevance choice.

Claims already receive quote, proposition, `knowledge_basis`, stage, relevance, attribution and speaker edges. The old row wrapped a proposition/ID fallback in quotation marks. Reserve quotes for recorded words; label the derived proposition separately, show knowledge basis/stage/relevance and preserve the stored span beside its exact-turn link. The current source link opens the pinned turn; it does not highlight a span. No generated identity, missing factual status, event date or evidence promotion may be inferred.

The publication links originally defaulted to dated occurrence reads. Undated claims/events could therefore publish successfully and be absent on the first destination. Explicit dated and undated package links reuse `timelineStateHref` and the existing query grammar. Receipt totals describe the decision, while package pages can contain earlier publications. The labels must not imply an exact current-run filter. `known_original`/`evidence_candidate` controls were not proposed for this zero-evidence slice.

## Root implementation reviews and dispositions

| Independent finding | Disposition in final four-file increment |
|---|---|
| Editing one choice restamped all previous selections to a new revision | Nested drafts keyed by exact workflow/batch/revision within package/file; new revision starts empty; unknown-revision legacy draft remains readable |
| Frozen request could disagree with stored draft revision | Validator requires equality and preserves malformed records as errors |
| Choices remained editable while preflight fetched current state | Reactive preparation state plus synchronous handler locks; exact nested pending workflow/package/file/batch/revision and candidate membership rechecked |
| Component key omitted package/workflow | Inner controller keyed by package/workflow/file/batch, resetting local legacy/mutation state on rebinding |
| Navigation during preflight could send a stale view | Active-instance check before dispatch and state updates |
| Refusing then revising erased the frozen request/conflict | Prior attempts remain stored under that revision, including request key, receipt ID and conflict details |
| Applied badges/counts could use local choices before readback | Matching held decision or validated applied payload only; otherwise explicit readback pending |
| Interactive prior-draft inspection mixed current publication controls with historical storage | Removed interactive rebinding; history is read-only; active view remains live revision or frozen recovery when live revision is unavailable |
| Mutable current draft could be used by a delayed mutation/success | Mutation variables carry immutable draft snapshot; persistence and success use that snapshot |
| Same-revision local response could differ from newly known canonical decision ID | Rendered responses match workflow, batch, revision and known decision ID; fallback publication error uses the same filtered response |
| A stored-ID retry could be treated as a never-sent first attempt | ID-only retries count as earlier attempts, preserving ambiguity after authorization refusal |

Final source-only review closed the prior/current revision blocker. All reported hardening above was implemented before the final exact-source VPS build. A failed persistence write blocks POST; old `probata:p3` keys remain untouched; ambiguous requests retain frozen bytes/key; competing decisions remain separate. The original applied relevance, source pins and explicit publication links passed independent inspection.

## Remaining scope and acceptance limits

The first implemented artifact is a partial packet. There is no packet reader or established view contract for the remaining five artifacts in this path; the discovery-horizon filter required by the original F4 handoff is absent. Earlier missing-route claims are historical for P3 and Claims/Timeline, while the field/acceptance requirements still apply.

Live acceptance requires the actual adopted AI execution, Matt's P3 decision, S5 and the configured Analysis reader. Reopen the stored decision, compare selected Claim/Event relevance and exact source, confirm an unselected candidate remains held, and compare packet revision pins. This agent did none of those runtime operations. The final receipt records the actual configuration/P1 blockers and browser limits instead of claiming acceptance from source review.

Agent judgment: package-owned relevance/recovery and source/meaning readback were the smallest reusable frontend increment. Explicit dated/undated links repair the latest publication destinations. These are implementation judgments under the approved contracts, not new owner rulings.
