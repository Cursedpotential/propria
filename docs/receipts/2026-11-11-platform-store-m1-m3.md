# Platform store M1–M3: probe, apply, logins

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (finished 2026-11-12 05:40 UTC). surreal-implementer subagent, dispatched by the parent orchestrator. Steps M1–M3 of `docs/planning/unity-conversion-20261109/PLATFORM-STORE-SPEC.md` (approved by Matt 22:55 / 23:07). The proposal route was added mid-task on Matt's 23:31 instruction, relayed by the parent._

## Target

| | |
|---|---|
| Instance | surreal-case, `http://100.91.190.107:8473`; `/version` = `surrealdb-3.3.4` |
| Namespace / database | `propria` / `platform` |
| Before | 0 tables; one user, `analysis_projection` (EDITOR), which was left alone |
| Login used | root `propria_admin`; its password was read on ovh-files from `/root/.secrets/surreal-case-propria-admin.pass` and never printed |
| Not touched | `container_studio.workspace`, the `brain` namespace, Container Studio code, docker |
| Schema file | `modules/Consignatio/ContainerStudio/schema/platform_store.surql`, sha256 `36ae0b015e7b5aec54be259342aa836a47538cdbc93ca40fe72bc5780f54b39c`, commit `2de70177a`; these exact bytes were probed and then applied |

## M1: probes in rolled-back transactions

**Method.**

- Each probe was one `/sql` request with this shape:
  1. `BEGIN`;
  2. all of section 2 (logins with a throwaway literal password);
  3. section 3 (the candidate tables);
  4. a fixture;
  5. the test;
  6. a final `THROW`;
  7. `CANCEL`;
  8. `INFO FOR DB`.
- 3.3.4 reports every statement of a cancelled transaction as "not executed", so observations were carried out in the final `THROW`. A refusal shows as the first failing statement, and the transaction stops there.
- Every one of the 27 runs ended with `INFO FOR DB` = `tables: {}`, users = `analysis_projection` only. Nothing persisted.
- **Reported limitation:** section 3 and adopt steps 1 and 4 ran in `propria.platform` as a stand-in for `container_studio.workspace`, which this task does not touch. The two-database path has not been exercised.
- **Reported limitation:** adopt steps 2 and 3 are separate transactions in the spec. Nested `BEGIN` is impossible, so they ran in sequence inside one outer transaction.
- DEFINE statements inside a transaction **do** roll back on 3.3.4. A probe (`DEFINE TABLE m1_tx_probe` … `CANCEL`) left `tables: {}`, so no real-but-reversible alternative was needed.

**Fixture.** Built inside each probe:

- `container:ctr_m1a`, created through an agent proposal that Matt approved;
- `container:ctr_m1b`, proposed by Matt;
- revisions: `rev_a1` (committed), `rev_b1` (committed, other container) and `rev_a9` (preparing);
- `tag:provider_claude`.

### Required refusals (quoted 3.3.4 output)

| # | Case | Result |
|---|---|---|
| r01 | package without `owner` | `Couldn't coerce value for field `owner` of `package:pkg_r1`: Expected `record<container>` but found `NONE`` |
| r02 | `accepted_revision` from another container (committed) | `Found membership_revision:rev_b1 for field `accepted_revision`, with record `package:pkg_r2a`, but field must conform to: $value.exists() AND $value.state = 'committed' AND $value.container = $this.owner` |
| r03 | `accepted_revision` still `preparing` (same container) | `Found membership_revision:rev_a9 for field `accepted_revision` … must conform to: $value.exists() AND $value.state = 'committed' AND $value.container = $this.owner` |
| r04 | `approved_by ≠ 'matt'` (was `adopted_by`) | `Found 'container_studio' for field `approved_by`, with record `package:pkg_r3`, but field must conform to: $value = 'matt' AND $value = $this.proposal.decided_by` |
| r05 | delete a container that has a package; the revision's reference was relaxed in the same rolled-back transaction, so only the package rule applies | `Cannot delete `container:ctr_m1a` as it is referenced by `package:pkg_r4` with an ON DELETE REJECT clause` |
| r05b | delete a container that has only a revision | `Cannot delete `container:ctr_m1b` as it is referenced by `membership_revision:rev_b1` with an ON DELETE REJECT clause` |
| r06 | UPDATE a committed revision | `Error while processing event membership_revision_immutable: An error occurred: committed membership revisions are immutable` |
| r06b | DELETE a committed revision | same THROW as r06 |

### Extra refusals

| # | Case | Result |
|---|---|---|
| r07 | ENFORCED: tag doesn't exist | `The record 'tag:does_not_exist' does not exist` |
| r08 | `tagged` from a non-container/package | `Couldn't coerce value for field `in` … Expected `record<container|package>` but found `membership_revision:rev_a1`` |
| r09 | 1,001 embedded members | `… for field `members` … but field must conform to: array::len($value) <= 1000` |
| r10 | container prefix not its own id | `Found 'vault/propria-containers/ctr_other/' for field `where_it_is.prefix` … must conform to: $value = 'vault/propria-containers/' + record::id($this.id) + '/'` |

### Proposal route (Matt 23:31)

| # | Case | Result |
|---|---|---|
| p01 | container without a proposal | `Couldn't coerce value for field `proposal` of `container:ctr_p1`: Expected `record<proposal>` but found `NONE`` |
| p02 | container whose proposal is still `proposed` | `Found 'matt' for field `approved_by`, with record `container:ctr_p2`, but field must conform to: $value = 'matt' AND $value = $this.proposal.decided_by` (fields are checked in name order, so `approved_by` fails before `proposal`) |
| p03 | approve with a fingerprint other than the snapshot's | `Found 'not-what-was-proposed' for field `reviewed_fingerprint` … $this.state = 'approved' AND $value = $this.payload_fingerprint` |
| p04 | approval by an agent | `Found 'agent:x' for field `decided_by` … $this.state != 'proposed' AND $value = 'matt'` |
| p05 | re-approve a rejected proposal | `Error while processing event proposal_decided_final: An error occurred: a decided proposal is final` |
| p06 | change the snapshot after proposing | `Found changed value for field `payload`, with record `proposal:p_p6`, but field is readonly` |
| p07 | package under a proposal for another container | `Found proposal:p_adopt_pkg_p7 for field `proposal`, with record `package:pkg_p7`, but field must conform to: $value.kind = 'adopt' AND $value.state = 'approved' AND $value.target_container = $this.owner AND …` |
| p08 | package whose adopt proposal isn't approved | `Couldn't coerce value for field `approved_fingerprint` of `package:pkg_p8`: Expected `string` but found `NONE`` |
| p09 | package fingerprint differs from the reviewed one | `Found 'other' for field `approved_fingerprint` … must conform to: $value = $this.proposal.reviewed_fingerprint` |
| p10 | create proposal naming a candidate package | `Found 'candidate_package:pkg_x' for field `subject` … must conform to: …` |

### Required working checks (values from the final THROW)

**`<~(package FIELD owner)`**
- `container:ctr_m1a.packages` → `[package:pkg_w1]`
- `ctr_m1b` → `[]`

**ENFORCED `tagged`**
- `RELATE package:pkg_w1->tagged->tag:provider_claude` → `[package:pkg_w1, tag:provider_claude, 'owner']`
- container edge → `[container:ctr_m1a, tag:provider_claude]`
- `->tagged->tag.label` → `['claude']`

**`member:[package, ordinal]` range scan**
- `member:[package:pkg_w1, 0]..=[package:pkg_w1, 9223372036854775807]` → `[1000, 1001, 53546]`. A `pkg_w3` member was excluded.
- Sub-range `1001..60000` → `[1001, 53546]`.
- EXPLAIN: `operator: 'RecordIdScan'`.
- The parameterised forms work too: `member:[$pkg, 0]..=[$pkg, …]` and `membership_entry:[$rev, '']..[$rev, {}]`.

**COUNT WHERE**
- `SELECT count() FROM package WHERE brain_processed_at = NONE GROUP ALL` → `[{ count: 2 }]`, then `[{ count: 1 }]` after stamping one package.
- EXPLAIN: `operator: 'IndexCountScan'`, condition `brain_processed_at = NONE`.

**EXPLAIN on `members.*.uri`**
- `members.*.uri CONTAINS '<uri>'` and `'<uri>' IN members.*.uri` both plan `IndexScan` on `package_member_uri` (`access: = '<uri>'`), hit `[package:pkg_w1]`.
- `members.*.file.sha1 CONTAINS` uses `package_member_sha1`.

**Full propose → approve → adopt, replay and step-4 retry**

The agent proposed with a snapshot. Row counts after the proposal were unchanged: package 0, member 0, revisions 3, receipt 0. Matt rejected a second proposal: counts stayed the same and the row was kept as `state 'rejected', decided_by 'matt'`.

On approval of the first proposal:
- the step-2 digest read-back gave `digest_readback_ok: true`;
- step 3 returned `{replayed: false, package: package:pkg_w2}`;
- the package row: `owner: container:ctr_m1a`, `accepted_revision: membership_revision:rev_a2`, `proposal: proposal:p_adopt_pkg_w2`, `proposed_by: 'agent:container-studio'`, `approved_by: 'matt'`, `approved_fingerprint` equal to `payload_fingerprint`, 1 embedded member plus overflow members `[1, 2]`, tags `['claude']`;
- container head `rev_a2`, revision `committed`;
- candidate `adopted_into: 'container:ctr_m1a'`.

Replay with the same request key returned `{replayed: true, result: {…}}`. Counts before and after the replay and the step-4 retry were identical (`package 1, member 2, tagged 1, membership_revision 4, membership_entry 1, command_receipt 1`): `inserted_by_replay: 0`.

**Reassign** (added after review): a new approved adopt proposal into `ctr_m1b` moved `pkg_w1`. `ctr_m1a.packages` → `[]` and `ctr_m1b.packages` → `[package:pkg_w1]`.

## DDL changes from the 22:55 spec, and why

1. **Proposal route** (Matt 23:31, relayed by the parent):
   - new `proposal` table and `proposal_decided_final` event;
   - `container.created_by` replaced by `proposal`, `proposed_by`, `proposed_at`, `approved_by`, `approved_at` and `approved_fingerprint`;
   - `package.adopted_by` and `adopted_at` replaced by the same set;
   - `command_receipt.proposal` added.
2. **Logins:** `DEFINE USER … PASSWORD $cs_pw` is a parse error on 3.3.4 (`Unexpected token `a parameter`, expected a strand`), so the three lines are a commented template (`--@ …`) that the M3 runner fills in, in memory.
3. **`member`:** the "same fields as `members.*`" placeholder is written out.
4. **`package.proposed_by` / `proposed_at` are not READONLY.** That way a reassign can carry a new proposal. Found by review and probed.

Spec sections 2 and 4, D3 and the M1/M9 rows were updated in the same commit. Section 2 is a byte-identical copy of the file body.

## M2: applied

- The precheck read `tables: []`, `users: ['analysis_projection']`.
- The committed file was applied verbatim as `BEGIN` + the file + `COMMIT`: 202 results, 0 not OK.
- After: 15 tables (`brain_link, chunk, command_receipt, container, conversation, created_work, extraction, member, membership_entry, membership_revision, package, proposal, tag, tagged, turn`) and analyzer `platform_text`.

**`INFO FOR DB` match:**

- **Exact:** `<string>{db: INFO FOR DB, <15 tables>: INFO FOR TABLE …}` read live is byte-identical to the same expression thrown from the rolled-back probe of the same file (24,702 characters, `EXACT MATCH: True`).
- **Statement for statement:** all 200 DEFINE statements in the file map to INFO entries. That is 15 tables, 168 fields, 14 indexes, 2 events and 1 analyzer, with none missing. The only extras are 9 the server generates: the `.*` element fields of 7 array fields, plus `tagged.in` and `tagged.out`.

## M3: logins

| Login | Role (INFO FOR DB) | Password file (ovh-files) | Sign-in | Read | Write probe in a rolled-back transaction |
|---|---|---|---|---|---|
| `container_studio` | EDITOR | `/data/probata/secrets/platform/container_studio.pass`, 0600 root | 200, token | 200 | `CREATE returned [tag:m3_role_probe]` |
| `processing` | EDITOR | `…/processing.pass`, 0600 root | 200, token | 200 | `CREATE returned [tag:m3_role_probe]` |
| `platform_reader` | VIEWER | `…/platform_reader.pass`, 0600 root | 200, token | 200 | `CREATE returned [], rows visible in tx []` |

- Each file was created with O_EXCL, read back, and used both to define the user and to sign in. No password or `DEFINE USER` response text was printed.
- **A VIEWER record write is refused silently:** `CREATE` answers OK with `[]` and writes nothing. That held directly too, with a token and with Basic auth; an admin read afterwards found no `tag` rows. A VIEWER `DEFINE` is an error (`IAM error: Not enough permissions to perform this action`). Clients must not take an OK status as a successful write.
- After M3: `tag` has 0 rows and there are still 15 tables. `analysis_projection` is unchanged.

## Findings for the spec owner

- **`RETURN` inside a nested block stops the surrounding transaction** on 3.3.4. Every later statement came back "cancelled", without an error. Write the adopt step as `IF … ELSE` ending in a value.
- **A container can't be deleted once it has any revision** (r05b): the reference is REJECT and revisions are immutable.
- **The database checks the string `'matt'`, not who wrote it.** Any EDITOR can write `decided_by = 'matt'`, so the approval route must enforce that only Matt's own session approves.
- **The database doesn't tie the package content to the approved snapshot.** Step 1's fingerprint check does that.
- `CHAT-CONTEXT.md` still describes the pre-23:31 rule (only Matt creates and adopts, with no agent route). It was left for the parent to update.

## Cleanup

- `/tmp/m1m3` on ovh-files was removed and confirmed gone.
- The probe sources stay in the session scratchpad and were not committed.
- No test rows exist in `propria.platform`.
