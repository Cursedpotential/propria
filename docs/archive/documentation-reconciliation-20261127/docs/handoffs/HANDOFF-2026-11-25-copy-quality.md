# HANDOFF — Copy quality in the file catalog, internal access, approve fix (2026-11-25)

> _Byline: Claude Code · Opus 5.5 · 2026-11-25 (session started 2026-11-23 17:55 as a side session of "App planning handoff")_
STATUS: PARTIAL
BUILD_STATUS: PASS for what this session changed (the devbox suites for the changed modules passed). The Workbench API suite has 14 failures that also fail on unchanged main; the full suite is not green.

## DEAD

- **Superindex** (app and PostgreSQL `si` schema): retired. Read its archive only (`b2:salem-data/server-archives/casebible-pg-si/`, Parquet). Never redeploy it.
- **The `si_scrambled_objects_20261002` / `raw_duck.scrambled_objects_20261002` tables**: gone from PostgreSQL and absent from the si archive. The only surviving record is the CSV `b2:salem-data/propria/repo-archive/run-output-20261112/modules/Consignatio/docs/receipts/2026-10-02-scrambled-files-all.csv` (16,812 rows).
- **Keycloak**: dead since 2026-11-22 (Logto replaces it). The Keycloak machine-token path is still in `modules/Probata/probata/modules/workbench/api/app/runtime/auth.py`. Under "dead means removed" it must go; see UNRESOLVED.

## PIVOTED

- Copy quality is judged by **content** (sha1/md5 plus size), never by folder. The one exception is Matt's: the `archive/_quarantine/scrambled-*` folder is an accurate junk marker. Hidden B2 versions are not a quality signal.
- Tailnet callers reach the Platform API **without a login**. The old rule refused any caller that was not the Traefik or Tailscale Serve proxy.

## RULINGS (Matt, verbatim)

- 2026-11-23 17:53: "Not to mention, it's supposed to be in the index as a fucked up scrambled fucking copy. So when you pull all the things, you should be able to pull the good copies versus the shit copies, and you should get not the fucking scrambled fucking copies, right?"
- 2026-11-23 17:54: "A hidden copy is not a prefix. … And the junk copies, that's the one. Like the scrambled copy folder. That's like the one fucking actually accurate goddamn fucking folder in there."
- 2026-11-24 22:17: "Yes, as proposed", approving `docs/planning/copy-quality-20261123/PROPOSAL.md`.
- 2026-11-24 16:05: "I need. One good fucking copy. Isolate the fucking rest. And fucking keep it out of the fucking search. The main search. I would like to be able to quickly search for them, but when in fucking Container Studio it should not fucking pull those up. And why in the fuck would I want? A damaged file or a zero filled file or an empty file." Recorded in `docs/OWNER-RULES.md` (`e521a5c52`).
- 2026-11-24 16:41: "Deploy it".
- 2026-11-24 21:19: "Why is there this gate? Why fucking why give it a motherfucking? API key or something and fucking fix it. This should not be a fucking problem. Internal calls should not be fucking gated like this".
- 2026-11-25 ~02:00: "Redeploy now" (the worker).
- Relayed by the backend chat, 2026-11-25 00:18: "It's a good file, I could preview and read it. Corrupted is not zero filled, So what the fuck Corrupted is not zero filled".

## UNCOMMITTED

- None from this session. The untracked `docs/planning/intermediate-intelligence-20261113/manual-example-20261124/` in the main checkout belongs to another session.

## BLOCKED ON OWNER

1. **Does "isolate" also mean moving the bad copies on B2** (into one folder), or only hiding them in the catalog? Asked twice, not answered. Nothing has moved.
2. **Packages that mix bad and good files.** On B2, 5,161 folders hold both: 8,469 bad, 25,955 good. This includes 309 scrambled files in 147 Facebook threads and about 12,300 bad files in 187 Takeout folders. Leaving the bad ones out makes those packages incomplete, which conflicts with "packages stay whole". Decision needed.
3. **Where to rebuild the Workbench search cache.** It has been off since the 2026-11-13 out-of-memory, so the first open of a folder or package costs 3–4 s.

## Verified-live state (do not re-derive)

| Thing | State |
|---|---|
| `casevault.index.files` (Delta `s3://salem-data/propria/unity/files`) | **v7**, 3,204,376 rows. New columns: `copy_quality`, `quality_basis`, `good_copy_sha1`. Read back: unchecked 3,111,334 · empty 56,057 · zero_filled 18,791 · scrambled 17,428 · verified_good 686 · scrambled_suspect 80. 16,936 scrambled and 16,542 zero-filled rows carry a `good_copy_sha1`. |
| Writer | `modules/Consignatio/casebible/tools/unity_files_refresh_b2.py` with `copy_quality.py`; host copy in `~/unity-port` on ovh-files is current. A full refresh takes about 12 min (peak 3.1 GB); a prefix refresh (`--prefix vault/`) takes about 6 min. Both re-stamp quality on all rows. |
| Zero-hash reference | `b2:salem-data/propria/unity/ref/zero_hash.parquet`, 249,682 sizes |
| Policy | `modules/Probata/probata/registry/copy_quality.yaml`: excluded scrambled, zero_filled, empty; flagged scrambled_suspect. Read through `COPY_QUALITY_REGISTRY_FILE`. |
| Platform API (`rz41wqhpjfh1rj796ixvjhfs`) | Deployed by other sessions at `c668f6310` and later. Includes the tailnet auth fix `2c70e45df` and the in-process quality lookup. |
| proffer-worker (`d24bb9eoo47qtw9eq1xc6u64`) | Deployed `7533d5f78` at 07:00 UTC, healthy. `PLATFORM_API_URL=http://100.72.169.40:9071`; `COPY_QUALITY_REGISTRY_FILE=/app/registry/copy_quality.yaml`. The registry loads in a stripped child environment. |
| Live checks (from the desktop, no login) | Studio scan of the zero-filled gemini folder: checked 3, excluded 3, saved nothing. Tree of the same folder: 0 entries, 3 hidden. Tree of `vault-v1/Court & Legal Project/Communication Data`: 50 checked, 0 bad. Folder listing 3.8 s the first time, then 0.16–0.19 s. `/v1/search` (names) good 26 / bad 4 / all 30. Default search answers from both sides. |

## Findings / work done

- **Old-index sources.** Scrambled: the 2026-10-02 CSV (categories A/B/C). Zero-filled: `si.si_copy.exclude_reason` (live PostgreSQL) and the `si_zero_hash` archive. `junk_excluded` (56,839) is a path regex and was not brought over. `si_reconcile_occurrences.quality_flags` are metadata-review flags, not quality.
- **Catalog quality** (`856bd01e2`; good copy by name and size `83d34d9b5`, `b967974af`). Matched by content. Precedence: empty > scrambled > zero_filled (unless verified_good) > scrambled_suspect > verified_good. A good copy is linked by file name and size only when exactly one good content matches.
- **Selection sites** (copy-selection session `local_3024bd30-64b9-46ac-9fc5-aa322ab01a45`). Container Studio scan, tree, rescan and placement exclude bad copies; search has a `quality` setting good / bad / all; dedup is policy-driven (`218121f40`, `b4cebafc0`). Slow previews were fixed by an in-process lookup and one lookup per page (`e60167aea`, `3cd812752`): preview 3.7–8.0 s → 0.35–0.79 s. That deploy caused a Studio outage from 05:35 to 05:42 UTC, which its fix-up resolved.
- **Internal access** (`2c70e45df`). `auth.py` admits a socket peer inside TAILNET_AUTH_BYPASS_CIDRS (inside 100.64.0.0/10) as `tailnet:<ip>` and ignores identity headers from it. Public traffic still needs Traefik forward-auth. The auth suites passed (104).
- **Approve failure** (`c46d0cf1e`). The Go step runner's `baseEnv` (`modules/Probata/probata/modules/engine/steprunner/runner.go`) lacked `COPY_QUALITY_REGISTRY_FILE`, so placement's move step could not read the policy. `go test ./steprunner` passes. Matt's file was not marked bad, and no copy-quality label says "corrupted".
- **AI-chat duplicate list** (2026-11-23): 3 Gemini "FamilyLaw AI Firm Chat 1" sets are zero-filled on both sides. Their readable copies are under `archive/vault/v1/chats/gemini/` and are now linked through `good_copy_sha1`. The list itself is stale: only 249 of 456 kept keys and 148 of 2,058 duplicate keys are live.

## UNRESOLVED (mandatory)

- **Matt's `matt_sms_boost` approve after the fix**: not confirmed. The backend chat was told to have him retry.
- **Studio web screen** does not show the hidden-file count yet.
- **AI-chat duplicate list** must be rebuilt from v7 so each content keeps one good copy. Not done.
- **Keycloak machine-token path** in `auth.py`, plus `keycloak_jwt_*` settings and `test_keycloak_auth.py`: dead code to remove. Not done.
- **14 failing Workbench API tests on main** (analysis timeline, intake_containers ×6, intake_discovery, search_copy_quality ×4, structure size, unit_workspace): they fail with or without this work. Cause not investigated.
- **Other users of the retired embedding model**: the Docstore indexer (`flow_docs.py`) and `plugins/memory-mcp/server.py`, reported by the search session. Not checked here.
- **Leftover worktrees** (the rule now: none): `.claude/worktrees/angry-nightingale-818cf5` (detached, merged), `.claude/worktrees/serene-hamilton-c7c483` (branch `claude/serene-hamilton-c7c483`, at 77818d8b9, merged), and `_worktrees/codex-sbv-source-links-20261125` (another session's). Also an empty folder `_worktrees/step-env` that was held open by this shell, and the non-git leftover folder `.claude/worktrees/cranky-swanson-787821`.

## Next steps (work in order)

1. Get Matt's answers to the three BLOCKED ON OWNER items.
2. Confirm Matt's approve went through; if not, read the Temporal failure of the move.
3. Remove the Keycloak machine-token path (code, settings, tests) in one turn, and record it in `docs/DEAD-PIVOTED.md`.
4. Rebuild the AI-chat duplicate list from `casevault.index.files` v7: one good copy per content; bad contents point to `good_copy_sha1`.
5. Land or drop the leftover worktrees listed above, then remove `_worktrees/step-env` and `.claude/worktrees/cranky-swanson-787821`.

## Owner working-style contract

- Answer first, plain words, short. Confirm before design, architecture or destructive changes.
- Commit to main with explicit paths; no branches or worktrees.
- Verify live before claiming done. List anything you added that Matt didn't say.
