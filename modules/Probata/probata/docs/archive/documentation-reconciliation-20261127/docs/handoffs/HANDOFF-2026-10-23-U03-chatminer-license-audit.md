# U03 ChatMiner provenance and license audit — 2026-10-23

Byline: Codex · GPT-6 · U03.
Chat: 01a157d3-1775-7821-bfdd-ccfd7f0001bd.
Coordinator: 01a13a49-2627-7e40-809e-7d71d43177b6.
Worktree: E:/AI_Workspace/Projects/Propria/_worktrees/wb-ai-master-20261020.
Examined implementation: cf3c5c8fd79a3a45fec0404ce44232e16fabdd37, including b3e29996d961b8f4939d1fd3e0e4f8b200afd56b.

## Result

Provenance is narrowed, but the complete retained ChatMiner package is **not license-cleared**. This audit does not label it adopted, replace its license, remove any code, or authorize distribution. The prior conclusion that no attributable source was found is too broad: several parser headers identify specific upstream projects. Those declarations provide investigation leads, not exact imported revisions or proof of the extent of copied expression.

The immediate retained source remains `chatminer/` in commit `ebcdc62cd59e14d2f5dc255f0b471262f19c75be`, tree `d7715837bd6f9874fdd80fa1269036a9a5762595`. The commit describes vendoring. Its `docs/EVIDENCE_MERGE_MAP.md:53`, `docs/CONVENTIONS.md:53` and `docs/REPO_STRUCTURE.md:65` identify the former Agno platform as the immediate donor; `docs/glossary.md:46` describes ChatMiner as custom. These historical statements do not establish ownership of all inherited code. No whole-package license/notice, upstream revision receipt or original authorship grant was found in that retained subtree or the current vendored subtree. The Probata module's Apache-2.0 license alone does not establish grants for each attributed donor.

## Primary upstream evidence

The GitHub revisions below were selected as the last reachable default-branch commit at or before the initial retained import time, 2026-06-13T09:53:17Z. They are reproducible **examined candidates**, not asserted imported revisions. Primary GitHub API tree and content reads were used; hashes and notice paths are in the accompanying JSON audit. No upstream code was executed.

| Local attribution | Examined primary source | Observed license evidence | Still unresolved |
|---|---|---|---|
| `parsers/chatgpt_official.py:25` names gavi/chatgpt-markdown | [README at b844df972f86df42a3dedfd15aadd77581f3240c](https://github.com/gavi/chatgpt-markdown/blob/b844df972f86df42a3dedfd15aadd77581f3240c/README.md) | README declares MIT; no separate license/notice file in the examined tree. GitHub license detection is null, which must not be misreported as no license declaration. | Imported revision, exact reused portions and applicable copyright/permission notice. |
| `parsers/chatgpt_official.py:26` and `parsers/chatgpt_share.py:23` name pionxzh/chatgpt-exporter | [LICENSE at e579f4f6766f5eb6bad4bad858ffc13e1c683fff](https://github.com/pionxzh/chatgpt-exporter/blob/e579f4f6766f5eb6bad4bad858ffc13e1c683fff/LICENSE) | MIT; Pionxzh copyright notice. | Imported revision and exact reused portions; retain the applicable notice if incorporated. |
| `parsers/chatgpt_share.py:22` names rashidazarang/chatgpt-chat-exporter | [LICENSE at c0639244f8dd53c2ee300ff2b3905cf5b0a06d5d](https://github.com/rashidazarang/chatgpt-chat-exporter/blob/c0639244f8dd53c2ee300ff2b3905cf5b0a06d5d/LICENSE) | MIT; Rashid Azarang copyright notice. | Imported revision and exact reused portions; retain the applicable notice if incorporated. |
| `parsers/perplexity_gdpr.py:9,32` names FraYoshi/perplexity-export-convert | [LICENSE.md at 40e588e6c48e9695ff5b4598fe3176cd66fe64d7](https://github.com/FraYoshi/perplexity-export-convert/blob/40e588e6c48e9695ff5b4598fe3176cd66fe64d7/LICENSE.md) | GNU GPL version 2 text; GitHub reports GPL-2.0. | Actual derivation, imported revision, precise version grant and distribution obligations. The stock license appendix does not independently establish an author-selected “or later” grant. |
| `parsers/perplexity_plugin.py:23` names greasyfork/Perplexity-AI-Chat-Exporter without a script ID | [Greasy Fork script 518844 code](https://greasyfork.org/en/scripts/518844-perplexity-ai-chat-exporter/code) | Candidate version 2.7.3 declares MIT, Chris Kephart, namespace ckep1/pplxport; description matches configurable citations/Deep Research. | Candidate identification remains an inference; exact script ID/version association with the local attribution is not proven. |

The similarly named [joweich/chat-miner](https://github.com/joweich/chat-miner/tree/main/chatminer) uses a different file/API layout (`chatparsers.py`, CLI and visualizations for human-message platforms). Its [MIT license](https://github.com/joweich/chat-miner/blob/8270643201c841a5cce3ed71ff63aae72a74885a/LICENSE) is not evidence of a grant for this custom package. No retained attribution to that repository was found.

MIT evidence is compatible in principle with retaining permissive donor notices, but it cannot clear unattributed core/Claude/Gemini code or establish the provenance of the whole package. The GPL-attributed Perplexity component prevents declaring blanket Apache-only compatibility. The [Apache Software Foundation's compatibility explanation](https://www.apache.org/licenses/GPL-compatibility.html) identifies the Apache-2.0/GPLv2 incompatibility; applying it here requires establishing actual derivation and the exact grant first. This is an unresolved release requirement, not a finding that a particular deployment violates a license.

No license text was inserted into ChatMiner: doing so without binding the actual grant to the retained code would suggest a closure that has not been established. Existing source attributions remain preserved. Required notices must ultimately be tied to the actual imported revisions, including copyright/permission notices for MIT portions and the applicable license/change/source obligations for any GPL-derived portion.

## Modified-file accounting

`U03-CHATMINER-LICENSE-AUDIT-2026-10-23.json` records all 32 current files, current/initial SHA-256 values, line-add/remove counts after namespace/line-ending normalization, attribution line locators and Python imports.

- 11 files are byte-identical to the initial retained snapshot.
- 1 differs only by the checked namespace/line-ending normalization.
- 18 contain other content changes. This category includes code, documentation or formatting changes; it is not a legal originality judgment.
- 2 were added after that snapshot: `core/pipeline.py` and `parsers/discovery.py`.

The historical initial import has no earlier donor revision binding. In particular, commit authorship and the generic package author string do not establish ownership of every attributed component. The former documented archive location was unavailable in the checked layout, and a filename search under the present Projects/dev-resources did not find `chatgpt_official.py`. No reference-tree content or private corpus was copied into this audit.

## Independent runtime verification

A new read-only import probe ran in the existing isolated OVH container directory `/home/kasm-user/wb-u03-recompose-20261023-v5`. It imported `server.analysis.portable_master.native`, enumerated loaded ChatMiner modules and hashed their source files. It invoked no parser, model, ingestion workflow or production service.

Observed: 17 ChatMiner modules loaded, including `server.vendored.chatminer.parsers.perplexity_gdpr`. All 17 loaded file hashes match the local worktree. The import path is `chatminer/__init__.py:42` → `core/pipeline.py:21` → `parsers/__init__.py:27`. U03's five direct parser bindings remain ChatGPT official/share, Claude Code/Markdown and Gemini JSON; that direct list does **not** establish exclusion of the GPL-attributed module from the loaded package. Loading is demonstrated; Perplexity parsing was not invoked.

No application source changed in this audit. The prior 102-test/Ruff verification remains the functional receipt for the unchanged implementation, not new license proof. The new probe and complete source inventory provide independent verification while provenance is unresolved. No heavy local tests, desktop browser, paid processing, source removal, merge, push or deployment occurred.

## Exact remaining requirements

1. Recover the original package/source receipt or author-controlled history for the former Agno ChatMiner tree, including the core and Claude/Gemini modules without upstream attribution.
2. Bind each attributed parser to the actual upstream revision and reused portions. The researched candidate commits must not be relabeled as imported commits.
3. Resolve FraYoshi-derived scope and its exact grant before claiming compatibility. Any replacement, separation or distribution choice belongs to the coordinator/owner; this audit made none.
4. Retain the correct notices and modification record after that binding is established; independently verify the resulting release package.

The existing split/undo preparation increment remains parent-reviewed readiness. Full U03 integration, deployment and acceptance remain open separately.

## Docstore status

The required related-update preflight for `ChatMiner` failed with 502 Bad Gateway from the hosted MCP endpoint. Earlier split/undo handoff write/readback succeeded, followed by recorded HTTP 500 failures. This audit was saved locally; no Docstore write or indexing was attempted after the failed preflight. The coordinator can mirror this exact committed handoff after service recovery. Shared dispatch and peer-owned files were not edited.
