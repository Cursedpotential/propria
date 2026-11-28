# Matt's answers to the MVP open decisions, 2026-11-16 00:22 EST

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Matt pasted these from the review page (https://claude.ai/artifact/HktqYjFCYZKYhcSH1oAoKL). His text is kept word for word below; the question labels are the page's. What Claude does with each answer is in the "Action" lines, marked **[Claude]**.

## Verbatim

```
MVP open decisions, my answers:
C1 (One approval that creates the container and adopts its files): Build it straight into the Temporal version (S4) | Shouldn't be be hard. Just add more blocks to it. Do it block based. So if you need to request for a container. The containers on there. With the information, if you're adding a package, it has the package with the checkboxes in the selector. If it's not, you know if you got two packages, we'll show both packages. Just add another another block.
C2 (Container Studio has 1,282 uncommitted lines from another session): Review is running: good code gets committed, garbage goes to to_be_deleted (your call, 00:05)
C3 (SMS adoption: 300 thread packages or one package for the whole XML): One package, whole file | That behavior was supposed to be stopped. It does not break anything apart, it does not extract anything. It reads the file. It gets a fingerprinted, detects what it is. And it makes the recommendation, and that's fucking. It is fucking stops there. Nothing gets fucking stored as far as normalized messages. Nothing gets extracted. N. Nothing gets split. It gets fucking detected. That's what it does. The detector detects.   The whole fucking point of the fucking containers and the fucking packages is to keep the fucking files and the folders in the fucking zips and the fucking folder structures to fucking gather.  Make that real fucking big, because I'm tired of fucking saying it every goddamn fucking time. Put in every goddamn fucking piece of fucking anything. Every fucking note, every fucking agent file. Every fucking doc string.
C4 (Container name for the SMS backup): Type the template below | containter :  SMS-K_KINZEL
Package & package folder name: SMS-KK-8102689630-021825
C5 (Stale source paths on candidates): Rescan the candidates with the new root | And then make sure that we're not going to have the same stillness problem going forward.
C6 (Push notification when something waits on you): Later; send links for now
E1 (Sign off the E1 design): Sign off
E2 (MMS attachment folder name and link): Use that layout
E3 (Lockfile of record for Probata): — | ????????????????????????    Girl, I don't even know what the fuck it does. I don't even know what provided does any 4 key more. I have no fucking clue. No idea. I don't know what the lock file is for. I don't know any of it.
E4 (Brain: one sync ingest call writes to the graph with no review): Close it now (ingest off until B3)
E5 (Identity agents use for test decisions): A dedicated test client in Keycloak
E6 (The "Matt to place" list (removals, D10)): Decide later | WHAT THE FUCK ARE YOU ASKING ME   /HYPERFOCUS
A1 (Codex bridge model): Route it to NIM | Nim should be the default. We need to set up. Account and key rotation.  However. For the moment. We can actually use codecs through. LettA Not sure if we can actually add my. Mac subscription for. Chatgpt through Lite LLM yet?
But since it's actually Codex, we can sign into it and use that.
A2 (Keeping the devbox in sync): rclone | RCLONE WITH AN OVERLAY FS SHARE  WIT A MERGE FLOW
A3 (ovh-files swap is full): Look into it now
F1 (SBV for the 2025 Facebook HTML layout): Only feed DuckDB rows to the viewer | I MEAN  y While it's being previewed, has. Restored somewhere? Where is it being stored? It's going to be cashed someplace. Is there a state database? Are we using Tanstack? Are we using? Dragonfly are we using? In memory, embedded fucking surreal or using S Lite? What are we using? Just have it pull from there. I was sitting in the same fucking place, waiting for approval and shit.
F2 (Generated-file drift): Fix in one cleanup task
F3 (Engram blanked three strings in tonight's update): Fine as is | Remember, everything has to align. Every motherfucking thing has to align.

There's some kind of schema tool to ensure? That we stayed. Consistent.
```

## Action per answer [Claude]

| # | Matt's answer | Action |
|---|---|---|
| C1 | Into the Temporal version (S4), block based | S4 builds the approval as blocks: a container block (name and details) and one package block per package (file preview, checkboxes, selector). Two packages means two blocks. One approval covers all of it. |
| C2 | Review decides | Opus review running. Good code gets committed; garbage goes to `modules/Consignatio/to_be_deleted/` with the diff saved. |
| C3 | One package, whole file; detectors only detect | HARD RULE written into root `AGENTS.md`, `docs/OWNER-RULES.md`, the global `~/.claude/AGENTS.md`, auto-memory, and every Container Studio and detector doc and docstring (sweep task). The SMS detector's per-thread split gets removed. |
| C4 | Container `SMS-K_KINZEL`; package and folder `SMS-KK-8102689630-021825` | Template **[Claude, read from the example]**: container `SMS-<first initial>_<LAST NAME>`; package and folder `SMS-<initials>-<device number>-<backup date MMDDYY>`. |
| C5 | Rescan with the new root; stop it recurring | Rescan the candidates under `salem-data/archive/vault/v1/`. Candidates take their path from the catalog's current location, not a stored prefix. |
| C6 | Later; links for now | Links in every reply that needs Matt. |
| E1 | Signed off | S1, S2 and S3 start now; S4 after the C2 review. |
| E2 | Use that layout | E1 §2i layout is final. |
| E3 | Doesn't know | Claude decides (see the reply): one lockfile, the one the image already builds from. |
| E4 | Close ingest now | `DOCUMENT_INGEST_ENABLED=0` on the Brain until B3 is live, then redeploy. |
| E5 | Dedicated Keycloak test client | Create one for agent test decisions only; it is never an owner subject. |
| E6 | Don't ask | Claude places the list itself under the §5d rules and reports it; no question back. |
| A1 | NIM default; key rotation later; Codex via Letta or ChatGPT sign-in for now | NIM default on the bridge; account and key rotation as a task; Codex signed in with Matt's ChatGPT account for now (sign-in is his step). |
| A2 | rclone with an overlay FS share and a merge flow | Design task: a read-only rclone lower layer of main, an overlay upper layer per task, and a merge flow back to Git. Design first. |
| A3 | Look now | Swap check on ovh-files. |
| F1 | Feed DuckDB rows to the viewer; preview reads from where the rows wait | Answer where pending rows sit; the viewer reads from that same store. |
| F2 | One cleanup task | One task: `templates.json` drift, Brain generated files, `brain-hook.sh` mode. |
| F3 | Everything aligns; a schema tool? | Proposal in the reply: one schema registry, checked in CI. |
