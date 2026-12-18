# Message flags, typed extraction, and sentiment

**December 18, 2026.** Implementation review and proposed acceptance for [Human Messaging](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-315), [Behavior and Patterns](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-317), and [Living Work Products](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-318). Use the existing [Analysis graph](../../modules/Probata/probata/docs/specifications/analysis-graph.md) and [work-product contract](../../modules/Probata/probata/docs/contracts/intermediate-work-products.md).

## What to surface

| Something worth flagging | What to retain | Downstream use |
| --- | --- | --- |
| A request, agreement, offer, refusal, condition, exception, cancellation, or follow-through | Exact terms, who said what to whom, relevant replies, proposed time versus what is observed, and any independently documented outcome | Event reconciliation and the parenting time ledger |
| An account of a date, place, action, or conversation | Statement with attribution and scope, tentative event identity, original time words, explicit uncertainty, and the source of knowledge | Chronology and witness/knowledge map |
| A changed account or apparent contradiction | Two exact attributed propositions and their distinct times, the disputed point, alternative readings, and support, challenge, qualification or dependence | Evidence Assessment Card and issue/proof view |
| A reported third-party statement, possible witness, or supporting file | Speaker, reported origin, each known link, native file/version or unresolved gap, and whose device supplied the record | Witness map and Investigation Gap Ticket |
| A threat, pressure, restriction, or denial alongside cooperation, repair, reassurance, or ordinary logistics | Observable words or conduct, actor and recipient, immediate context, versioned definition, matched and unmet criteria, alternative readings, and an observed outcome when available | Behavior annotation and later pattern evaluation |
| A tone shift or later information that changes the reading | Same exact passage, what each pass could see, source of the new information, and what changed | Conversation Analysis Packet and Change Impact Record |

Example for design testing only. “You can pick them up at six if the schedule changes” contains a conditional offer. A separate observation of the pickup may support an event. A later statement that “I never offered pickup” could raise a comparison. The review needs the condition and both full propositions before calling the accounts incompatible. Cooperative messages and ordinary exceptions belong in the same comparison.

A device backup supplies a copy and provenance. RAW and normalized records, two backups, or a quoted message can describe the same turn. Link the occurrences and check their independent origins before counting corroboration. A gap in an export or a delayed reply can establish limited coverage. Intent, deletion, concealment, and motive require their own basis. Record routine and favorable episodes alongside concern episodes, including counterexamples and the population and dates searched before inferring a pattern.

## Fields and review

Reuse existing source/evidence links and the typed records. Carry the source occurrence and version, native and normalized IDs, conversation and exact span, speaker and recipient, holder and acquisition basis, nearby turns and relevant attachments, proposition and qualifiers, original time wording, event range, statement time, person's discovery time, knowledge snapshot, recorded time, uncertainty, and the evaluator and review revisions. Receipt or known time must reflect the relevant person's access to the information. A later-acquired backup has a separate discovery basis from a message the owner received. A message timestamp or processing timestamp alone cannot establish anyone's discovery date.

In SBV keep a quick relevance flag and note. Offer range or thread scope with an exact anchor, then let the user choose the relevant issue/person/event when it affects the next action. The current normalized note stores `important`, `disputed`, a manual three-value `sentiment`, and notes. Its **Later contradicted** label currently overstates the saved Boolean. Proposed correction is **Disputed** for that mark. Show an actual contradiction through a reviewable paired-proposition record with both citations, applicable qualifiers and assessment. Keep owner notes separate from model output. Preserve review, adverse material and original wording throughout.

The existing six deliverables have distinct responsibilities. The Conversation Analysis Packet binds the selection, run, candidates and coverage. Event Reconciliation records same/new/related/split/defer and the exact basis. Evidence Assessment distinguishes evidence that words were said from evidence for their contents. Issue Analysis brings together material propositions, adverse material and potential implications. Investigation Gap names the information that would change the conclusion. Change Impact identifies which approved analyses or issued products need reconsideration when evidence, attribution or dates change. The eight living views consume those pinned records by reference.

## Initial, hindsight, and combined sentiment

| Pass | Inputs | Result |
| --- | --- | --- |
| Initial, per source | One exact ordered selection from one conversation, no supplied context after the selection cutoff, speaker distinctions where known | Written tone, score when interpretable, source pins, cutoff, model and recipe, and explicit unclear or missing-text outcomes |
| Hindsight, per source | Same target and an explicit later knowledge snapshot with cited additions | Separate assessment of how the later context changes interpretation, with the original initial result still available |
| Combined sources | Named source assessments for a stated person, interaction or topic and time window, with a specified knowledge horizon | Comparison showing agreement, divergence, copied messages, missing coverage and contributing revisions. Preserve separate source results. |

Do not average RAW and normalized copies, repeated backups, overheard retellings, or model paraphrases into a confidence score. Compare similar interactions and preserve contrary tone by speaker or episode. An apparent tone shift can come from different people, channel, selection, gaps, sarcasm, or quoted words. Attachment-only content is outside a text-only pass unless the separately approved transcription or attachment is included. Initial results must remain unchanged after later material arrives. Reuse Temporal for explicit starts, retries and receipts, and the configured Nemotron route for the first pass. Start with a bounded owner-selected range. Factual extraction and validity review can proceed independently of tone.

## Verified baseline and acceptance

Live read-only inspection showed a normalized annotation API and single/batch text sentiment utilities. The served extraction request is pinned to approved AI-chat passages. Live typed counts on this check were one claim, one candidate and one Evidence Assessment Card. The other five intermediate artifact tables and the behavior observation, behavior annotation, and pattern hypothesis tables sampled had zero records. Shapes and seeds are distinct from a working message-analysis pipeline.

First acceptance is one saved normalized SMS selection that reopens by exact ID, one actual initial model result with matching source pins and cutoff, successful readback after reload, repeat submission returning the original receipt, and a visible failure for missing source or unavailable provider. Then test one later source that changes interpretation without changing the initial receipt, and compare with a genuinely independent second source while retaining a copy in provenance only. Finally, run the existing Human Messaging tracer through reviewed publication, discrepancy assessment and a real cross-source Timeline/Graph link with exact original reopen. Preserve both devices' attribution, the graph's reviewed/unreviewed boundary, and the case's access restrictions.

## Live initial pass

Verified December 18, 2026 through the authenticated Platform API. The workflow scored one existing normalized SMS using the configured NVIDIA NIM Nemotron Lightning model. A new GET reopened the stored result with its exact normalized record, RAW source reference, source revision, and message cutoff. Submitting the same selection returned the identical completed receipt. A duplicate ID in a selection received HTTP 422 before scheduling. The first model reply failed result validation. The worker retry used NVIDIA's documented direct-output setting and completed. No corpus run was started.

`POST /v1/sms/sentiment/runs` accepts `message_ids`. `GET /v1/sms/sentiment/runs/{run_id}` returns status and the completed Temporal receipt. The restored source anchors and model result were verified through this API. Initial limits are 1-32 messages from one conversation and 12,000 characters. Results are retained in Temporal under its existing retention policy. Workbench controls, an Analysis-table projection, and hindsight and combined-source processing are separate follow-up slices.

Platform commit `29a8b3ac3fa6e2c63d3eae01f002818d2b31d157`, deployment `g8kzcievkyh548ouec05s4dx`. Worker commit `4730b6d856102dcb4c3aeef043f5cf7d8b44be9a`, deployment `iykaylvzgzdxsutadl5mfupj`. [NVIDIA direct-output setting](https://build.nvidia.com/playbooks/nim-llm/instructions).

## Live two-pass conversation analysis

New starts on the same owner-authenticated sentiment route use `initial-message-discourse/v3`. Temporal runs a reference-only window planner, then a segmentation activity and a classification activity for each window. Segmentation uses the configured Nemotron Lightning utility route. Classification sends fixed-choice questions about each stretch to the configured Nemotron Decision route through the shared LiteLLM System One endpoint. Its choices are polarity, expressed tone, conversation type, and decision outcome. The descriptive sentence comes from segmentation.

Windows balance turns across the selected range and include up to four preceding turns as overlap. A message belongs to one target window. Every classified stretch covers at least two messages and can reopen the original normalized and RAW references at their pinned versions. The two chosen model routes are part of the run identity. The workflow keeps derived descriptions and labels with the references. It does not copy the message bodies into Temporal history or infer a reviewed evidence finding.

Production acceptance used one existing normalized SMS selection of 26 messages. Both passes completed for 2 windows with 9 context-only overlap messages and 7 output stretches. All 26 source revisions reopened in the typed result. Another start with the same selection returned the identical completed receipt. A one-message request returned HTTP 422. Earlier v1 and v2 results still opened. The final run used the free decision alias, and no corpus batch was started.

Platform commit `4a46ea39352119f2be2a8e80258f8f0b346f77cc`, deployment `0a8pv3tqwlqttdu18w34g7sd`. Worker commit `c38a54d7a158d390cba56c69db2ca93c04e2edc1`, deployment `insrtwh8sdfswziyjedv7jwy`. [LiteLLM System One contract](https://docs.litellm.ai/docs/decisions#v1systemone).

## LangExtract comparison on the same SMS selection

One-off live experiment with LangExtract 1.7.0, the same 26 normalized messages and the same two target windows. The deployed Temporal workflow and model settings were unchanged. Tests used the existing free Nemotron 3.5 Super VL route and direct Gemini 3.8 Flash with an existing Google API key. No credential, message body, or private source locator is included in this note.

- **Super VL baseline** skipped the entire 14-message opening. The later 12 messages produced two stretches with exact source anchors. The revised instructions explicitly required complete coverage and separated ordinary replies from actual agreement. Super VL still returned an empty extraction array for the opening when checked at the provider response boundary. Its later stretch changed to arguing with no decision and retained an exact anchor.
- **Super VL with a neutral-exchange example** covered all 14 messages in one focused replay of the opening. Three of its four stretch anchors matched exactly. The final two-window repeat timed out in the opening and returned one exact-anchored arguing stretch for the remaining 12 messages. Full coverage was not reproducible in a single run.
- **Gemini 3.8 Flash** did not produce a verifiable stretch with either of the two keys that could read its model metadata. One key saw temporary service unavailability and successful responses without extracted spans. A separate key authenticated for the model but inference returned resource exhaustion on both windows. Other checked keys were rejected during model discovery.

Prompt changes tested: cover every target turn including routine acknowledgments and sign-offs; allow one stretch if the topic stays coherent; only label an agreement or accepted outcome for an explicit acceptance; use no decision for exchanges that settle nothing; copy exact anchor phrases and keep source validity separate from label plausibility.

The live two-pass receipt remains the coverage baseline for this sample. [LangExtract source grounding](https://github.com/google/langextract) · [Gemini direct API compatibility](https://aistudio.google.com/docs/openai).

### Follow-up on the supplied Gemini credentials

The first supplied credential authenticated for Gemini 3.8 Flash. The two benchmark windows returned service errors 503 and 504, with no extracted spans. With the same key, same real source windows, and same refined LangExtract prompt, Gemini 4 Hydrogen covered all 26 messages in three stretches, all with an exact text anchor inside the assigned range. It classified the exchange as happy sharing, hurt disagreement, and frustrated arguing. The run took 48.7 seconds.

The second supplied credential authenticated for Gemini 4 Hydrogen model discovery. Inference for the same two windows returned 503 and 504, with no extracted spans. These tests used Google directly. Credential values were excluded from the project record. The existing Temporal workflow and LiteLLM configuration were unchanged.

### Kimi K3.1 Pro via NVIDIA

Direct NVIDIA NIM trial of `moonshotai/kimi-k3.1-pro` on the same 26-message selection and refined LangExtract prompt. The first submission returned 503 for the opening window and produced one exact-anchored stretch for messages 15–26. A single opening-window retry returned two exact-anchored stretches for messages 1–6 and 7–14. The two successful window results together covered all 26 messages. This was not a single uninterrupted run.

Kimi labeled the opening positive, playful sharing. It labeled messages 7–14 negative, frustrated arguing and described the conciliatory sign-off. Frustration fits the words in that section, while classifying the entire stretch as arguing overstates the two-sided conflict. The final stretch was negative, frustrated arguing, with no decision. Its summary preserved the acceptance of blame, later accusation and denial, and lack of resolution. No default model or workflow settings changed. [NVIDIA API reference](https://build.nvidia.com/moonshotai/kimi-k3_1-pro/apireference).

### NVIDIA free-endpoint comparison

Used the same 26 normalized SMS messages and two target windows, with the preceding nine messages supplied as context to the second window. All text models used LangExtract 1.7.0 and the same refined prompt for the first attempt. A passing window covers its target once with contiguous, non-overlapping stretches of at least two messages, one verified verbatim anchor inside each stretch, and labels drawn from the requested choices. An exact anchor verifies the cited source text, not the interpretation. The direct NVIDIA trial endpoint was used for every model in this batch. There were no paid fallbacks or workflow changes.

| Model | Verified result |
| --- | --- |
| MiniMax M3.1 Flash | Both windows passed. Six exact-anchored stretches covered 26/26 messages in 19.9 seconds. It separated the sign-off and attempted repair from the later argument, with only the final exchange marked still open. Its playful label underplayed the opening frustration. |
| Nemotron 3 Ultra | Both windows passed. Eight exact-anchored stretches covered 26/26 messages in 13.6 seconds. It flagged frustration and repair, but called one strained exchange expressing affection. |
| NVIDIA GLM 5.3 Flash | Three exact-anchored stretches covered messages 1–14. Messages 15–26 timed out twice. Distinct from the OpenRouter GLM 5.3 free route, which returned 429. |
| Inkling 2 Mini | Passed messages 1–14. The later window reproduced a prompt-example range and supplied an out-of-window span. |
| Nemotron 3.5 Super VL | Finished both requests and produced exact phrases. The first window used overlapping and out-of-target stretches. The second window passed. |
| Nemotron 3.5 Lightning | Produced single-message outputs, out-of-window spans, and choices outside the requested labels. Neither window passed. This measures the one-call LangExtract route, not Lightning's role as the deployed segmenter. |
| Laguna XS 2.1 | Labeled both windows without a verified exact anchor. One summary reversed who made an accusation. |
| Nemotron 3 Nano Omni | Produced no qualifying multi-message stretch. |
| Nemotron 3.5 Bolt E4B | Zero qualifying spans. A schema-constrained recheck returned 17 provider objects and zero extracted spans through LangExtract. |
| Step 5 Preview | Zero qualifying spans. One response failed to supply an extraction array; the explicit-envelope recheck timed out. |
| Inkling 2 Small | Timed out in both windows, including a recheck with minimal reasoning effort. |

- **Nemotron 3.5 Decision 8B** answered all 28 fixed-choice questions over the seven existing stretches via NVIDIA System One. It reproduced the deployed model's labels, including the questionable accepted outcome for the sign-off. The direct calls took approximately 0.17 and 0.22 seconds. These measurements are one sample.
- **Perplexity Decider v1.3** answered all 16 questions for messages 15–26 via NVIDIA Decisions. The opening window timed out twice. It treated all four late stretches as arguing, including the one where a speaker asks for an explanation.
- **Fastino GLiNER2 PII** found both exact public contact spans from the Library of Michigan. At threshold 0.3 it flagged six person spans in the conversation body, which contains no named person. Two false positives scored above 0.95. This is a small detection check, not a measurement of PII recall. [Library of Michigan public contact](https://www.michigan.gov/libraryofmichigan/about/contact-and-visit-us) · [GLiNER2 endpoint contract](https://build.nvidia.com/fastino/gliner2-pii/apireference).

The useful follow-up is to compare the complete MiniMax and Ultra results with Hydrogen and Kimi on additional labeled conversations. The direct Nemotron Decision output is a viable endpoint comparison for the existing fixed-choice step; outcome wording still needs calibration on sign-offs and acknowledgments.
