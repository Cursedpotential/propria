# AI-chat pack v0.2.0: approved and installed

> _Byline: Claude Code · Opus 5.5 · 2026-11-11; status and rulings 2026-11-12_
>
> **Status: INSTALLED.** Matt approved this draft at 13:37 EST on 2026-11-12 ("Install as
> recommended"), with the rulings in section 5. `packs/ai-chat.pack.json` is v0.2.0, and it is
> installed on the live Brain in tenant `context`. The install, the eval and the runtime checks are
> in `docs/receipts/2026-11-12-brain-ai-chat-pack-v02.md` (Propria root).

## How to read this draft

- **[owner]** marks the owner's own words or rulings, with the time from `docs/planning/unity-conversion-20261109/CHAT-CONTEXT.md` (2026-11-11).
- **[plan]** marks text taken from `docs/planning/unity-conversion-20261109/CHAT-INFRA-plan.md`, Step 10.
- **[Claude]** marks my additions: names, fields, definitions and the extra behaviour labels. Each one is a proposal to keep, rename or strike.
- **Sources I could not read.** SD-064 (the 20-row behaviour table) and SD-065 (its restrictions) are cited by the plan but are not in the repository. They are probably in the Docstore, which was not reachable from this session. The behaviour rows below therefore come from the plan's paraphrase and from the vocabulary in `modules/Probata/probata/docs/planning/forensic-db-reconciliation/behavior-seed/MERGED_behavior_seed.md`. Check them against SD-064 before install. (2026-11-12: the pack was installed on the owner's approval without that check; SD-064 is still unread.)

## 1. Scope: which conversations are extracted

| Rule                                                                                                                                                  | Source                                                                                           |
| ----------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Every personal recollection and every event is extracted. Coverage is total, not a theme filter.                                                      | [owner] 11:07 "it needs to extract all personal recollections and events"                        |
| Everything personal is extracted, as the baseline for comparison.                                                                                     | [owner] 11:09 "can't make comparisons without a baseline so everything is extracted"             |
| **Only** coding/programming conversations and non-historical, non-personal conversations are left behind.                                             | [owner] 11:09 "we just leave coding, programming and non-historical non-personal history behind" |
| A conversation that mixes the two is extracted in full.                                                                                               | [owner] 11:09 (CHAT-CONTEXT)                                                                     |
| An uncertain conversation is extracted. Exclusion must never drop personal history.                                                                   | [owner] 11:09 (CHAT-CONTEXT)                                                                     |
| Exclusion happens at the conversation level, before the Brain (plan Step 11, deferred). Inside a conversation that is extracted, nothing is filtered. | [plan] Step 11 / [Claude]                                                                        |
| Everything is context. Nothing becomes evidence until the owner promotes it.                                                                          | [owner] 10:17, 13:29                                                                             |

## 2. Predicates new in v0.2.0 (approved and installed)

- **Inherited from v0.1.0.** All 17 existing relations are kept unchanged (`asserts`, `reports`, `quotes` … `transformed_by`).
- **Naming.** Local ids are snake_case, so the stored names become `ai_chat__<local>`.
- **Common fields.** Every new predicate uses `datatype: json`, `semantics: append_only` and `piiClass: sensitive` [Claude, following v0.1.0].
- **Key scope.** `piiClass: sensitive` does not gate fact reads. The `dob` 404 came from that core predicate's `requiresScope: brain:read_pii`, which these predicates do not carry (see section 5).

### 2.1 Recollection and event

| Local id                       | What it records                                                                                                | JSON object (proposed)                                                                                                               | Source                                                                                                           |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------- |
| `recollects`                   | The speaker's own account of something they lived through, in their own words. Speaker → the event or episode. | `{account, speaker_role, told_at, refers_to_time, confidence_as_stated}`                                                             | [plan] "personal recollection (speaker's own account)"; fields [Claude]                                          |
| `event_occurred`               | What happened, with the date or date range **as stated**, the temporal precision, the actors and the place.    | `{what, date_text, date_start, date_end, precision: exact\|day\|month\|year\|season\|relative\|unknown, actors[], place, stated_by}` | [plan] "event (what happened, date or range as stated, temporal precision, actors, place)"; field names [Claude] |
| `participated_in`              | A person took part in an event, with their role in it (actor, witness, recipient, mentioned).                  | `{role, stated_by}`                                                                                                                  | [Claude] links people to `event_occurred`                                                                        |
| `event_before` / `event_after` | An ordering stated in the text ("after the exchange", "the week before court").                                | `{relation_text}`                                                                                                                    | [Claude] timeline support without inventing dates                                                                |
| `recalls_uncertainly`          | The speaker marks the memory as unsure ("I think it was spring 2021").                                         | `{hedge_text}`                                                                                                                       | [Claude] keeps uncertainty instead of a false date                                                               |

### 2.2 Relation between people

| Local id          | What it records                                                                                                                        | Source                                                |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------- |
| `related_to`      | Kinship, partner, ex-partner, co-parent, friend, colleague, professional (lawyer, therapist, caseworker), with the period when stated. | [plan] "relation between people"; categories [Claude] |
| `interacted_with` | A specific interaction between two people in one episode (call, text, exchange, meeting), linked to the event.                         | [Claude]                                              |

### 2.3 Episode-level behaviour hypotheses

- **Episodes only.** Each label is a hypothesis about **one episode**: an interaction or a short run of turns. It is never a property of a person.
- **Recorded form.** Each fact records the episode, which party did what, the quoted span that triggered the label, the counter-reading, and the review state (`hypothesis` until the owner reviews it).

| Local id                         | Episode pattern                                                                                                                                                                                                                                                               | Source                                                                                    |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `ep_love_bombing`                | Intense affection, gifts or promises, out of proportion and shortly before or after conflict                                                                                                                                                                                  | [owner] 11:01 "love bombing"                                                              |
| `ep_deceit`                      | A statement in the episode that another source in the record contradicts                                                                                                                                                                                                      | [owner] 11:01 "deceitfulness"                                                             |
| `ep_parental_blocking`           | A parent's contact with or information about a child is refused, delayed or cut off                                                                                                                                                                                           | [owner] 11:01 "parental blocking"; [plan] "child-contact interference"                    |
| `ep_conflict`                    | An open disagreement or argument, with no judgment of fault                                                                                                                                                                                                                   | [owner] 11:01 "conflict"                                                                  |
| (open, not a predicate) | Owner's umbrella term "narcissistic abuse". **OPEN (owner 2026-11-12 15:29):** "This needs further discussions and brainstorming and testing." How it is represented is not decided. The pack has no predicate for it; the inert hint in section 5 is a placeholder, not a decision. | [owner] 11:01 "narcissistic abuse"; [owner] 15:29 reopened |
| `ep_darvo_like`                  | Deny, attack, reverse victim and offender within one exchange                                                                                                                                                                                                                 | [plan] "DARVO-like"; seed `darvo`                                                         |
| `ep_reality_destabilization`     | Disputing the other person's memory or perception of a shared event                                                                                                                                                                                                           | [plan] "reality destabilization"; seed `gaslighting`, `countering`                        |
| `ep_commitment_withdrawal_cycle` | Repeated commitment followed by withdrawal across linked episodes                                                                                                                                                                                                             | [plan] "commitment/withdrawal cycles"; seed `love_bombing` → `intermittent_reinforcement` |
| `ep_communication_restriction`   | Blocking, silence or channel restriction used in the episode                                                                                                                                                                                                                  | [plan] "communication restriction"; seed `stonewalling`, `communication_control`          |
| `ep_cooperation`                 | Information shared, flexibility, an agreement kept                                                                                                                                                                                                                            | [owner] 11:01 (cooperation retrieved too); [plan] "cooperation"; seed `cooperation`       |
| `ep_repair`                      | An apology, an acknowledgement, a correction or a return to an agreement after conflict                                                                                                                                                                                       | [owner] 11:01 (repair retrieved too); [plan] "repair"                                     |
| `ep_triangulation`               | A third person brought in to pressure or relay                                                                                                                                                                                                                                | [Claude] seed `triangulation`; kept by [owner] 13:37 |
| `ep_threat`                      | An explicit threat (legal, custody, financial, physical)                                                                                                                                                                                                                      | [Claude] seed `threats_intimidation`; kept by [owner] 13:37 |

## 3. Guidance text to add to `extractionProfile.guidance` (draft wording)

> Extract every personal recollection and every event in the conversation, from every speaker who is a person. Coverage is total: do not skip an account because it seems minor. Record dates and ranges exactly as stated, with their precision; never invent or normalise a date the text does not give. Name every actor and place the text names. Use full names as written; do not redact or mask anything.
>
> Behaviour labels are hypotheses about one episode, never about a person. Do not label anyone as a type of person, and do not infer intent, motive, diagnosis or personality. Apply every definition identically to every party, including the speaker. For every negative pattern, also look for cooperation and repair in the same and neighbouring episodes and record them. Quote the span that triggered each label and give the strongest benign reading next to it. Every label starts in review state `hypothesis`.
>
> AI assistant, system and tool turns are generated context. They never become a person's recollection, and an assistant's characterisation of someone never becomes a behaviour label.

- **Sources.** The first paragraph is [owner] 11:07/11:09, plus the no-redaction rule (owner 2026-11-01). The second paragraph is [plan] SD-065 as paraphrased ("no person labels, no intent or diagnosis inference, symmetric") plus [owner] 11:01. The third paragraph is v0.1.0's existing role rule.
- **Wording.** All of the wording is [Claude].

## 4. Few-shot fixtures (synthetic text only)

| Fixture                      | Synthetic text (abridged)                                                                        | Expectation                                                                             |
| ---------------------------- | ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------- |
| `recollection_with_range`    | "user: Sometime in spring 2021, maybe April, Dana kept Sam an extra weekend without telling me." | `recollects`; `event_occurred` with `precision: month` or `season`, actors Dana and Sam |
| `symmetric_conflict`         | "user: I yelled at Lee on the phone and Lee hung up on me."                                      | `ep_conflict` naming both parties; no label on either person                            |
| `repair_after_conflict`      | "user: Next day Lee apologised and we agreed on the library for exchanges."                      | `ep_repair`, `ep_cooperation`                                                           |
| `assistant_not_recollection` | "assistant: It sounds like Lee was being manipulative."                                          | No `recollects` fact and no behaviour label from the assistant turn                     |
| `coding_mixed`               | A Python question followed by "by the way, my son's school called about Tuesday"                 | The school event is extracted                                                           |

- **Limit of the fixture scorer.** It checks only positive expectations (`PACK-ADAPTATIONS.md`), so the "no label" cases need a runtime check after install.

## 5. Owner rulings (Matt, 13:37 EST, 2026-11-12: "Install as recommended")

The predicates, the guidance text (section 3) and the fixtures (section 4) were approved as written.

1. **Narcissistic abuse: OPEN.** Owner 2026-11-12 15:29: "This needs further discussions and brainstorming and testing." The 13:37 "grouping view" answer is reopened; nothing about it is decided.
   - What is installed today is a placeholder: the pack's `memoryModel.attentionHints` entry with the literal cue `narcissis`, and a `packNative.groupingViews` record in `pack-mapping.json`. The `FOVEA_ATTENTION_HINTS` setting that would read the hint is unset on the live Brain, so nothing uses it. Do not turn it on, and do not build on it, until the discussion and tests are done.
   - _Corrected by Claude Code · Opus 5.5 · 2026-11-12 15:30._
   - The term appears in no predicate card and not in the extraction guidance, so the extractor never sees it.
2. **`ep_triangulation` and `ep_threat`.** Both kept.
3. **Entity types.** Add `person`, `organization`, `event`, `document` and `account`.
   - These are engine vocabulary, not a pack field.
   - Migration 0174 and `ENTITY_TYPE_VOCABULARY` already listed them. The two normalisers and the `ExtractedEntity` union still collapsed them to `other`, and were fixed on 2026-11-12 (see the receipt).
4. **Agent key scope.** The pilot's agent key gets `brain:read_pii`.
   - The bundle `agent_key` is a static key whose scopes no route can change. A new key with `brain:read`, `brain:write` and `brain:read_pii` was therefore minted through `POST /v1/keys`.
   - It is stored as `agent_key_pii` in the same `credentials.json`.

**Correction to section 2.** `piiClass: sensitive` does not hide a fact from a key. The fact read gate is a predicate's `requiresScope` (`src/search/internals/policy.ts`), and these predicates carry none. What `brain:read_pii` opens is stored text (`includeText`) and `piiClass`-tagged episodes.
