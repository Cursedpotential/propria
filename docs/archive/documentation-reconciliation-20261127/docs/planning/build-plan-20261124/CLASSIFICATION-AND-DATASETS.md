# Classification, hindsight and reference datasets

> _Byline: Claude Code · Fable 5.2 · 2026-11-24. Addition to [PLAN.md](PLAN.md). Written from the discussion with Matt, 22:50–23:06 EST. Nothing here is built, applied or ordered. No builder acts on it until Matt signs off._

## 1. What this is

Matt stepped back from the build to discuss how messages and AI chats get classified, and shared a Google AI Mode conversation proposing a design and a list of public datasets ([saved transcript](../../transcripts/2026-11-24-google-ai-mode-ontology-datasets-dual-pipeline.md)).

This note reconciles that proposal with the governing specification: the original handoff ([Graph_Semantics.md](../intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/Graph_Semantics.md), [Behavior_Worked_Example.md](../intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/Behavior_Worked_Example.md)) and the SurrealQL graph plan.

**Result in one line:** the handoff already defines the structure. The Google proposal adds one missing piece (a cheap sorter with example sets) and a dataset list. It replaces nothing.

## 2. Matt's rulings from this discussion

| Time (EST) | What he said | What it means |
|---|---|---|
| 22:56 | "Manufactured conflict is either going to have to be after the fact, human classification or an analysis done once a lot more context is given. It is not something to be able to be seen in the first pass ... it is one of those hindsight analysis discoveries." | Conclusions about motive are never first-pass labels. |
| 22:57 | "It's only conflict in the beginning. First pass, it's conflict ... It's not until all of the additional context is fed into it that we can go back and classify things to be manufactured or a lie or deceitful or whatever." | The first pass does classify, with the plain word. The later pass adds the kind. |
| 23:02 | "We also need to identify not just the negatives, but the positives. Because then there's that love bombing cycle ... some of her most high moments were moments that she was being the most deceitful ... that has to fit into the graph." | Positive communication is classified in the first pass and linked later to what else was happening. |
| 23:05 | MentalManip and the gaslighting pair "should mostly cover the emotional abuse one ... I will try and see if I can get access to the gated mental health one. But we can start with this." | The starting dataset set in section 6. |
| 23:06 | The streaming approach in the Google script is wanted. | Datasets are streamed, not downloaded. |

| 23:38 | "If we tell it to judge the group rather than a single one, it should judge the group, but it's able to utilize those examples to pull from." | The reader judges the whole exchange. Dataset rows are examples it draws on, not a judge of single messages. |
| 23:48 | Sworn-statement field: "not needed right now". | Not built. |
| 23:48 | Love bombing, deceit and DARVO-like: "this is a post analysis pass". | They are later-pass definitions. The staged seed that lists them as first-pass is being corrected. |
| 23:48 | Hashing: "I was gonna wait on the hashing until we submitted it to the evidence side of the platform ... I just want to get the shit in the database." | No hashing, sealing or locking in working steps. It waits for the evidence side. |
| 23:48 | The undefined `call` table: "so define it. We have the schema." | Being defined in a schema file. Not applied. |
| 23:48 | Two messages in the same second colliding: "Pretty unlikely." | Ignored. |
| 23:48 | "The role should be included. That's going to come in handy for the triangulation and alienation ... but maybe not the same graph." | A person's role is recorded, not used as the key. Which graph holds it is open. |

| 23:52 | "I feel like we will have other graphs too." On a people graph separate from the message graph (who is who to whom, with dates, who passed what to whom; the handoff's information paths): "i like it". | A people graph is planned, separate from the message graph. More graphs are expected; none designed yet. |
| 23:57 | "yea add" to six missing first-pass definitions. | Added to the definition pack (`ai-chat.pack.json`, version 0.4.0) and to the staged seed file. Not applied. "A message passed through a third party" was not on his list and was not added. |

| 00:33 | "Device is optional, but it should be added. And it definitely [should] have a sha, maybe sha the file ... but not per record. When it goes to evidence, the entire file gets submitted ... we can check that sha, and as long as it's still good, it still hasn't been touched." | One hash per file (the catalog's initial hash). No per-record hash. A device row is added for each backup. |
| 00:30–00:31 | He did not say messages go through the Brain, nor that the messaging pack be dropped: "Leave the pack. I don't know what we're gonna do with it right now." | The messaging pack is kept as a file, not wired and not installed. The 11-22 rule (AI chats only to the Brain) stands. |

| 00:56 | On the tool-building examples: "If possible, this needs to inform the chunker." | After the neural chunker cuts, chunks matching tool-building examples are pre-marked irrelevant for him to confirm at the chunk check; irrelevant chunks are not sent to the Brain. |
| 00:57 | "Psychological is just in the personal history. The emotional stuff, CounselChat, the ESConv, all that is personal history." The messaging datasets should "still" be used "on the personal history"; the messaging pack is built but messages do not go through it. | AI-chat domains are legal strategy, personal history (including psychological and emotional) and tool-building (skipped). Personal history draws on go_emotions, CounselChat, ESConv, and MentalManip and the gaslighting set for later-pass words. |

His correction, 22:54: stitching a conversation across apps by time is not new. It is the merged time-ordered view he ruled at 13:24.

## 3. The two passes

**First pass: what it is.** Plain classes on a message or a window of messages. Conflict, affection, a refusal, a demand, a denial. No judgement about motive or truth. A window that stays plain "conflict" forever is still a true record.

**Later pass: what kind.** Once the wider context is in (other threads, other sources, what happened next, Matt's own knowledge), a second classification sits on top: manufactured or real, a lie or true, leverage or justified. The first label is never overwritten. The second carries its own date and what it rests on.

**Two dates on every later finding:** when it happened, and when it was recognised. Read as lived, the messages are what they were. Read with what is known now, the pattern shows. Both stay true.

## 4. How this maps to the handoff

The handoff defines five records, in order. The live tables for all of them exist in `analysis/main` and hold zero rows (read 2026-11-24 23:00).

| Handoff record | Table | Pass | Example |
|---|---|---|---|
| Behaviour definition, kind `descriptive_category` | `behavior_definition` | first | conflict; affection |
| Behaviour definition, kind `broader_hypothesis` | `behavior_definition` | later | manufactured conflict; love bombing |
| Observation | `behavior_observation` | first | what was said or done, described plainly |
| Annotation | `behavior_annotation` | first | a category applied to observations, with matched and unmet criteria and other readings |
| Association | `association_candidate` | later | this warm stretch overlapped with that concealed act |
| Pattern hypothesis | `pattern_hypothesis` | later | the overlap recurs, with exceptions and counter-examples |
| Evidence relation | `evidence_relation` | both | what a source does and does not support, for one exact question |

What the handoff already requires, which the Google proposal does not:

- No person-to-person link such as "manipulated" or "lied to" from an AI classification.
- A pattern needs its comparison set: the episodes that fit, the ones that do not, and the counter-examples.
- Similarity is never the authority.
- The annotation carries when it happened, when it was said, when it was discovered and what was known at the time.

## 5. Where the sorter fits

The sorter is the step in front of the first pass. It is cheap and runs over everything.

**For AI chats** it sorts each topic chunk (never a single turn), and the bucket picks the instructions the reader gets:

| Chunk sorted as | Reader produces |
|---|---|
| Tool-building | nothing; skipped |
| Personal history | events, recollections, assertions |
| Legal strategy | issues, questions, evidence leads |
| Psychological processing | recollections, observations, thoughts, marked as Matt's processing, not fact |

A chunk can land in more than one bucket. The annotation table's domain field already has Personal history, Legal and Development, and refuses Development.

**For messages** it proposes first-pass candidates on a window of messages. A reader then writes the observation and annotation. It never writes a later-pass conclusion.

**Examples, not averages.** Each category definition has an `examples` field. Labelled rows from the datasets go there. Chunks and windows Matt approves join them and, over time, replace the public ones.

## 6. Datasets: checked on Hugging Face, 2026-11-24

Listings and dataset cards were read. Data rows were opened only for MentalManip.

**Starting set**

| Use | Dataset | What its labels are |
|---|---|---|
| First-pass tone, both directions, **Matt's pick for person-to-person messages (23:36)** | `sebdg/go_emotions` | 27 emotions plus neutral, including love, caring, gratitude, admiration, remorse, anger, disapproval. 211,214 rows (168,971 train, 42,243 test), each with the label names spelled out and several labels allowed per text. Rows opened 2026-11-24. The Google original is `google-research-datasets/go_emotions` |
| First-pass, reassuring language | `thu-coai/esconv` | support strategies, including affirmation and reassurance |
| Mechanics | `li2017dailydialog/daily_dialog`, `cgpotts/swda` | what a turn does: question, answer, non-answer, promise, refusal, apology |
| Later-pass vocabulary | `audreyeleven/MentalManip` | manipulation present or not, technique, targeted vulnerability |
| Later-pass vocabulary | `Maxwe11y/gaslighting` | gaslighting against supportive, turn by turn; machine-written |
| AI-chat sorting: legal | `nguha/legalbench` | legal reasoning tasks |
| AI-chat sorting: psychological | `nbertagnolli/counsel-chat` | counselling questions by topic |
| AI-chat sorting: tool-building | `allenai/WildChat-1M` | real ChatGPT conversations |

**MentalManip, counted from its rows** (2,915 dialogues with full annotator agreement; 2,016 manipulative, 899 not): Persuasion or Seduction 607, Shaming or Belittlement 384, Accusation 361, Intimidation 321, Rationalization 213, Brandishing Anger 133, Denial 87, Evasion 83, Playing Victim Role 69, Feigning Innocence 58, Playing Servant Role 30. Vulnerabilities: Dependency 282, Low self-esteem 155, Naivete 94, Over-responsibility 93, Over-intellectualization 46. The dialogues come from film scripts.

**Problems found in the Google list**

- `allenai/social_chem_101`, `DenisPeskoff/2020_acl_diplomacy` and `WillHeld/diplomacy` do not exist under those IDs. Diplomacy is at `community-datasets/diplomacy_detection`.
- `Amod/mental_health_counseling_conversations` is gated. Matt will ask for access.
- The coercive-control and abuse corpora are named with no source. A search for "coercive control", "love bombing" and "emotional abuse" found nothing.
- Poor fit: Social Chemistry (judgements about situations, not messages), CodeSearchNet (code, not conversation), NarrativeQA and Persona-Chat (stories and small talk).

**Licences:** DailyDialog, ESConv, Switchboard, MentalManip and Pile of Law are non-commercial. This is one person's own case.

**The Google streaming script:** keep the streaming approach. Do not use the script as written: two wrong IDs and the gated set; it strips all non-ASCII text, which deletes emoji; it averages each category to one point; it writes to its own database with a default root login; it calls the embedding provider directly instead of the gateway; it repeats invented examples five to ten times.

**Where the script is and how streaming works:** the script is in the saved transcript, lines 1355 to 1731, under "Streaming Hugging Face Centroid Seeder Script". It has not been pulled out as a file; the export's formatting breaks halfway through it. Streaming reads rows over the network one at a time and keeps only the few hundred selected per category, so no dataset is downloaded. What gets stored is those selected rows as examples, with their embeddings.

**Formal vocabularies named in the transcript:** LKIF-Core and MFOEM. Nothing to load. LKIF's "actor asserts statement", "statement contradicts statement" and "claim supported by evidence" are the handoff's typed records under other names.

## 7. For Matt to settle first

1. **The plain first-pass classes for messages.** Draft, his to correct: conflict; affection or reassurance; attempt to reconcile; apology; a promise about the future; a demand or a condition on access; a refusal; a denial or changed account; logistics; a message passed through a third party.
2. **The later-pass kinds.** Draft: manufactured or real (for conflict); a lie, true, or changed (for a claim); leverage or justified (for a refusal); love bombing (for affection that overlaps concealed conduct).
3. **Whether the four AI-chat buckets are the right four.**

## 8. Not decided

- Who or what runs the later pass, and on what trigger.
- How large a window of messages is.
- Any score or cut-off. The transcript's 0.72 match score, 4-hour gap and 5-minute duplicate window are its inventions.
- Whether Diplomacy or PersuasionForGood are used at all.

## 9. What Claude added

Matt did not say these. Each is open to veto.

- The mapping of his words onto the handoff's records (section 4).
- The sorter-picks-the-instructions table (section 5) and "examples, not averages".
- Treating the recognition of a pattern as a dated event of its own.
- MentalManip and the gaslighting set, which were not in the transcript.
- Every fit judgement in section 6 and the grouping of the starting set.
- The draft class lists in section 7.
