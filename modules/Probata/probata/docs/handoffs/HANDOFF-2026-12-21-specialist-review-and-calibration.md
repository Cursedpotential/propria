# Specialist review, search, Graph and calibration

Session: 01a29792-e37e-7220-8209-f32af9832243

Date: 2026-12-21

Stele: TASK-317, coordinated with TASK-314 and the TASK-316 Graph lane

## Objective

Deploy the five agreed specialist heads, run one real reviewed SMS stretch, and reopen its exact originals and model receipts in Workbench and Graph. Evaluate the previously discussed benchmark datasets against their actual labels. The independent Google MCP follows this work.

## Verified in production

- Release `9129cb81990f5808cc3db1523155da4aaec186fa` saved ten model receipts on one reviewed two-turn observation. Both turns reopened with the same exact source versions and one persisted run after reload. There were zero inference errors and six abstentions. Two negative hypotheses remained unanchored. No new publication or evidence action occurred.
- Workbench build and release `967aff744fa314dd436e44281aa8667df870d97f` deployed in `7gsda6gqnrdaiwx5y8buhsfg`. In Claims, open the saved specialist review, choose **Open observation in Graph**, and select **Original SMS 1** and **Original SMS 2**. Both texts matched their reviewed originals. A full reload rendered Graph and reopened the same source. The later release `fed796ddc` descends from this release.
- TASK-314 verified the same natural-language search returned its two scoped expected matches first. In the live successor `43e15443a`, opening both **Thread context** panels retained all ten results and opened both exact anchors.
- `923c8942b` corrects the benchmark harness to count multilabel misses and abstentions independently and use decided controls for the false-positive denominator. A read-only replay on the production runtime used the saved 21-message adjudication outcomes. Jev found 2/2 expected matches and excluded 19/19 controls. The free Perplexity route found 2/2, excluded 17/19 controls, produced one false match and abstained once. No inference rerun was needed for that replay.

## Dataset checks and what they measure

| Data | Measured result and scope |
| --- | --- |
| [Conversations Gone Awry, Wiki v1](https://convokit.cornell.edu/documentation/awry.html) | Float32 NLI ranked 11 of 12 fully scored matched pairs in the expected order. Started with 16 pairs sampled from 584 verified pairs. Five conversations exceeded the scorer's accepted input or otherwise abstained, leaving four pairs incomplete. This measures personal-attack ranking with whole dialogue available. |
| [MELD](https://github.com/declare-lab/MELD) | Tested 30 positive, 30 neutral and 30 negative test utterances on the deployed int8 Tether sentiment head. The supportive score ranked positive above negative with AUC 0.4933. Do not use this head as generic positive/neutral/negative sentiment. |
| [SNLI](https://huggingface.co/datasets/stanfordnlp/snli) | Additional baseline check on 30 labeled test pairs. Production float32 NLI got 26 correct. Three neutral pairs were called contradictions and one contradiction was called neutral. |
| [LAD Multi-Turn Adversarial](https://huggingface.co/datasets/pskulkarni/lad-multiturn-adversarial) | Skipped. Synthetic model-interaction phases do not supply independently reviewed human conduct labels. |
| [Diplomacy](https://sites.google.com/view/qanta/projects/diplomacy) | Skipped for the production deception gate. Sender intent and receiver perception are distinct game labels. A qualified contradiction evaluation needs separately identified original anchors. |
| [Real-Life Trial Deception](https://public.websites.umich.edu/~zmohamed/resources.html) | Skipped for the production deception gate. Trial clip labels and multimodal inputs do not supply the linked original contradictions required by the SMS review contract. |

Public input identities: CGA v1 archive SHA-256 `cb46146e483adabbb37290d501b8671d56ecfcef880ae23798be9c67ec433b14`; MELD test CSV at `e8cedf27b5d2877e198332c957127e16eb214afe` SHA-256 `8d37103938f7067600839fe29d5a114a6cd1bcdafb75bec101e06464c5006888`; SNLI first test page SHA-256 `3371e85ccbe2e8fc0511851c40ac0dd5f9c04751071466ecc41849a5bb1fd579`. All three diagnostics used seed 317. These bounded checks did not set production thresholds.

## Continuation

- **DEAD** None.
- **PIVOTED** Keep generic sentiment and supportive/undermining communication separate. Retain raw specialist scores when mapped, and use abstentions where threshold, applicability or sequence remains unresolved.
- **RULINGS** Work sequentially. Leave the hearing date untouched. The Google integration must be independent of the coding and ChatGPT harnesses and reached through ContextForge.
- **UNCOMMITTED** The remaining dataset-backed work needs independently annotated episode-level controls. No saved private selector or source text belongs in Git.
- **BLOCKED ON OWNER** None for the scoped Workbench checks. No cross-dataset model promotion was approved. The Google phase will require a per-account authorization once the independent OAuth client is ready.

The pinned [boundary publisher card](https://huggingface.co/SamanthaStorm/healthy-boundary-predictor/blob/cf48795c238d17e852b01fbb6fcc85e03986268b/README.md) documents its two output IDs. The [publisher's pinned inference application](https://huggingface.co/SamanthaStorm/tether-darvo-regressor-v1/blob/2488050ec619bee793e2f24977f82f1e1f5edeb4/app.py) pairs the 16 multilabel names with the exact model's score order. Both mappings preserve every numeric value on the same two real turns and keep the historical saved receipt. Source commits await the coordinated API slot after the whole-chat run. This work names the scores. Boundary applicability, multilabel thresholds, and DARVO episode calibration still need independent real annotations.

The production search path already calls the preceding-trigger helper. The reviewed specialist route runs exact-turn inference and Scope 2/3 gates without a qualified fact anchor. The 24–48 hour comparison still exists as a helper outside that route, so the selected episode does not verify its behavior. To evaluate it, use a real episode with an independently dated contradiction and preserved adjacent turns. For DARVO, retain separate sequence and role judgments alongside repair and ordinary disagreement examples. For boundary calibration, label whether each exchange contains boundary-setting before judging its quality. Hold out complete episodes when comparing thresholds, record false alarms and misses separately, and reopen the originals from retained Workbench results. The current one-episode pass supplies no threshold for either head.

Unified Thinking run `a97f0ed5391b4f759e76084c344131fa` records the independent-head, shared-vote and narrow-production alternatives, evidence checks and decision.

## Installation scope clarified

The owner asked for installed heads and dataset wiring now. Tuning, automatic runs and advanced workflows come later. The existing model mount now contains the CGA Wiki v1 archive, Diplomacy train/validation/test JSONL, the original 2016 Real-Life Trial Deception archive, and the MELD train/dev/test text label CSVs. The benchmark module uses the same dataset IDs as the calibration harness, reads the existing model mount, and performs downloads only when invoked with `--install`.

LAD is registered at the publisher revision. Its Hugging Face download requires an approved grant. Supply the token via the Coolify-managed `BEHAVIORAL_DATASET_HF_TOKEN` secret when running the optional installer. The serving model mount is read-only. Provision with the host-side installer against the same writable source directory, then use its inventory from the runtime. Raw datasets and secrets are outside Git.

The production API still selects Nemotron 3.5 Lightning 30B for discourse segmentation and Perplexity Decision v1.3 Free through OpenRouter for new fixed-choice decisions. The saved real 26-turn discourse result reopened through Temporal with its historical Lightning segmentation and NVIDIA Decision model pins. The model used for textual inference checks is the separate local DeBERTa NLI artifact.

Deferred narrative review: evaluate a timeline narrative or Timesketch story against the originals. Keep event time, statement time, and discovery time visible. Show support, conflicts, omitted context, and recurring observable conduct across items with links to the originals. Keep any interpretation reviewable and preserve the source and timeline records.
