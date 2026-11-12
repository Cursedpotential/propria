# AI-chat pack v0.2.0: draft for owner review

> _Byline: Claude Code · Opus 5.5 · 2026-11-11_
>
> **Status: DRAFT, not installed.** `packs/ai-chat.pack.json` is still v0.1.0. The owner reviews this
> predicate list first (CHAT-INFRA plan, Step 10). After that, the JSON is written, installed with
> `POST /v1/admin/packs`, and evaluated with `POST /v1/admin/packs/ai_chat/eval`.

## How to read this draft

- **[owner]** marks the owner's own words or rulings, with the time from `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md` (2026-11-11).
- **[plan]** marks text taken from `docs/planning/unity-conversion-20261109/CHAT-INFRA-plan.md`, Step 10.
- **[Claude]** marks my additions: names, fields, definitions and the extra behaviour labels. Each one is a proposal to keep, rename or strike.
- **Sources I could not read.** SD-064 (the 20-row behaviour table) and SD-065 (its restrictions) are cited by the plan but are not in the repository. They are probably in the Docstore, which was not reachable from this session. The behaviour rows below therefore come from the plan's paraphrase and from the vocabulary in `modules/Probata/probata/docs/planning/forensic-db-reconciliation/behavior-seed/MERGED_behavior_seed.md`. Check them against SD-064 before install.

## 1. Scope: which conversations are extracted

| Rule | Source |
|---|---|
| Every personal recollection and every event is extracted. Coverage is total, not a theme filter. | [owner] 11:07 "it needs to extract all personal recollections and events" |
| Everything personal is extracted, as the baseline for comparison. | [owner] 11:09 "can't make comparisons without a baseline so everything is extracted" |
| **Only** coding/programming conversations and non-historical, non-personal conversations are left behind. | [owner] 11:09 "we just leave coding, programming and non-historical non-personal history behind" |
| A conversation that mixes the two is extracted in full. | [owner] 11:09 (CHAT-CONTEXT) |
| An uncertain conversation is extracted. Exclusion must never drop personal history. | [owner] 11:09 (CHAT-CONTEXT) |
| Exclusion happens at the conversation level, before the Brain (plan Step 11, deferred). Inside a conversation that is extracted, nothing is filtered. | [plan] Step 11 / [Claude] |
| Everything is context. Nothing becomes evidence until the owner promotes it. | [owner] 10:17, 13:29 |

## 2. Proposed predicates (new in v0.2.0)

- **Inherited from v0.1.0.** All 17 existing relations are kept unchanged (`asserts`, `reports`, `quotes` … `transformed_by`).
- **Naming.** Local ids are snake_case, so the stored names become `ai_chat__<local>`.
- **Common fields.** Every new predicate uses `datatype: json`, `semantics: append_only` and `piiClass: sensitive` [Claude, following v0.1.0].
- **Key scope.** `piiClass: sensitive` probably hides these facts from any key without `brain:read_pii`, including today's agent key. This is inferred from the observed 404 on `dob` facts and was not tested on `ai_chat` facts; see the deploy receipt.

### 2.1 Recollection and event

| Local id | What it records | JSON object (proposed) | Source |
|---|---|---|---|
| `recollects` | The speaker's own account of something they lived through, in their own words. Speaker → the event or episode. | `{account, speaker_role, told_at, refers_to_time, confidence_as_stated}` | [plan] "personal recollection (speaker's own account)"; fields [Claude] |
| `event_occurred` | What happened, with the date or date range **as stated**, the temporal precision, the actors and the place. | `{what, date_text, date_start, date_end, precision: exact\|day\|month\|year\|season\|relative\|unknown, actors[], place, stated_by}` | [plan] "event (what happened, date or range as stated, temporal precision, actors, place)"; field names [Claude] |
| `participated_in` | A person took part in an event, with their role in it (actor, witness, recipient, mentioned). | `{role, stated_by}` | [Claude] links people to `event_occurred` |
| `event_before` / `event_after` | An ordering stated in the text ("after the exchange", "the week before court"). | `{relation_text}` | [Claude] timeline support without inventing dates |
| `recalls_uncertainly` | The speaker marks the memory as unsure ("I think it was spring 2021"). | `{hedge_text}` | [Claude] keeps uncertainty instead of a false date |

### 2.2 Relation between people

| Local id | What it records | Source |
|---|---|---|
| `related_to` | Kinship, partner, ex-partner, co-parent, friend, colleague, professional (lawyer, therapist, caseworker), with the period when stated. | [plan] "relation between people"; categories [Claude] |
| `interacted_with` | A specific interaction between two people in one episode (call, text, exchange, meeting), linked to the event. | [Claude] |

### 2.3 Episode-level behaviour hypotheses

- **Episodes only.** Each label is a hypothesis about **one episode**: an interaction or a short run of turns. It is never a property of a person.
- **Recorded form.** Each fact records the episode, which party did what, the quoted span that triggered the label, the counter-reading, and the review state (`hypothesis` until the owner reviews it).

| Local id | Episode pattern | Source |
|---|---|---|
| `ep_love_bombing` | Intense affection, gifts or promises, out of proportion and shortly before or after conflict | [owner] 11:01 "love bombing" |
| `ep_deceit` | A statement in the episode that another source in the record contradicts | [owner] 11:01 "deceitfulness" |
| `ep_parental_blocking` | A parent's contact with or information about a child is refused, delayed or cut off | [owner] 11:01 "parental blocking"; [plan] "child-contact interference" |
| `ep_conflict` | An open disagreement or argument, with no judgment of fault | [owner] 11:01 "conflict" |
| `ep_narcissistic_abuse_pattern` | Owner's umbrella term. **Proposed handling:** never assigned directly. It is shown as a grouping view over the specific rows below (DARVO-like, reality destabilisation, commitment/withdrawal cycle, love bombing). That keeps it at the episode level and out of diagnosis. | [owner] 11:01 "narcissistic abuse"; handling [Claude], owner to rule |
| `ep_darvo_like` | Deny, attack, reverse victim and offender within one exchange | [plan] "DARVO-like"; seed `darvo` |
| `ep_reality_destabilization` | Disputing the other person's memory or perception of a shared event | [plan] "reality destabilization"; seed `gaslighting`, `countering` |
| `ep_commitment_withdrawal_cycle` | Repeated commitment followed by withdrawal across linked episodes | [plan] "commitment/withdrawal cycles"; seed `love_bombing` → `intermittent_reinforcement` |
| `ep_communication_restriction` | Blocking, silence or channel restriction used in the episode | [plan] "communication restriction"; seed `stonewalling`, `communication_control` |
| `ep_cooperation` | Information shared, flexibility, an agreement kept | [owner] 11:01 (cooperation retrieved too); [plan] "cooperation"; seed `cooperation` |
| `ep_repair` | An apology, an acknowledgement, a correction or a return to an agreement after conflict | [owner] 11:01 (repair retrieved too); [plan] "repair" |
| `ep_triangulation` | A third person brought in to pressure or relay | [Claude] seed `triangulation`; strike if unwanted |
| `ep_threat` | An explicit threat (legal, custody, financial, physical) | [Claude] seed `threats_intimidation`; strike if unwanted |

## 3. Guidance text to add to `extractionProfile.guidance` (draft wording)

> Extract every personal recollection and every event in the conversation, from every speaker who is a person. Coverage is total: do not skip an account because it seems minor. Record dates and ranges exactly as stated, with their precision; never invent or normalise a date the text does not give. Name every actor and place the text names. Use full names as written; do not redact or mask anything.
>
> Behaviour labels are hypotheses about one episode, never about a person. Do not label anyone as a type of person, and do not infer intent, motive, diagnosis or personality. Apply every definition identically to every party, including the speaker. For every negative pattern, also look for cooperation and repair in the same and neighbouring episodes and record them. Quote the span that triggered each label and give the strongest benign reading next to it. Every label starts in review state `hypothesis`.
>
> AI assistant, system and tool turns are generated context. They never become a person's recollection, and an assistant's characterisation of someone never becomes a behaviour label.

- **Sources.** The first paragraph is [owner] 11:07/11:09, plus the no-redaction rule (owner 2026-11-01). The second paragraph is [plan] SD-065 as paraphrased ("no person labels, no intent or diagnosis inference, symmetric") plus [owner] 11:01. The third paragraph is v0.1.0's existing role rule.
- **Wording.** All of the wording is [Claude].

## 4. Few-shot fixtures (synthetic text only)

| Fixture | Synthetic text (abridged) | Expectation |
|---|---|---|
| `recollection_with_range` | "user: Sometime in spring 2021, maybe April, Dana kept Sam an extra weekend without telling me." | `recollects`; `event_occurred` with `precision: month` or `season`, actors Dana and Sam |
| `symmetric_conflict` | "user: I yelled at Lee on the phone and Lee hung up on me." | `ep_conflict` naming both parties; no label on either person |
| `repair_after_conflict` | "user: Next day Lee apologised and we agreed on the library for exchanges." | `ep_repair`, `ep_cooperation` |
| `assistant_not_recollection` | "assistant: It sounds like Lee was being manipulative." | No `recollects` fact and no behaviour label from the assistant turn |
| `coding_mixed` | A Python question followed by "by the way, my son's school called about Tuesday" | The school event is extracted |

- **Limit of the fixture scorer.** It checks only positive expectations (`PACK-ADAPTATIONS.md`), so the "no label" cases need a runtime check after install.

## 5. Open points for the owner

1. **Narcissistic abuse.** Is it a grouping view only (proposed), or an assignable episode label?
2. **Extra labels.** Should `ep_triangulation` and `ep_threat` stay?
3. **Entity types.** Should the entity types gain `person`, `organization`, `event`, `document` and `account` (plan assumption 4)? The live test on 2026-11-11 typed people as `other`, and the core predicates stored an event date as `dob`. That is the quality gap v0.2 is meant to close.
4. **Agent key scope.** Should the pilot's agent key get `brain:read_pii`, so that `sensitive` facts are visible to it? No redaction is applied; the key scope gate is the only thing hiding them.
