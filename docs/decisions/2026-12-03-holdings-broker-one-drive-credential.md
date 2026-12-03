# ADR: Holdings provider broker uses one credential per Drive root; salem85 registered

Date: 2026-12-03. Status: accepted (Matt, 2026-12-03 EST). Built and verified in commit 29bbbe229 on main. Refines [2026-11-27-holdings-storage-boundaries.md](2026-11-27-holdings-storage-boundaries.md) (the broker's per-account read-only and write credential split). Stele: TASK-24.

## Decision
- Situation: the Holdings provider broker registers a Google Drive root for one account. Decision: the root uses the one credential of that account's single sign-in, with whatever scopes that credential carries. The broker no longer requires a Drive credential to be exactly `drive.readonly`, and no longer refuses other granted scopes.
- Reason (Matt): it is his personal one-person app on a tailnet, and the read-only versus write split per account was an agent design he did not ask for ("half the overkill it was before").
- Not changed: `salemnet` and `salemnma` keep their separate read-only and `-write` credential files. The B2 root check in `direct_providers.py` (`B2Root`) still requires a read-only B2 key. Matt has not ruled on either.

## Matt's words (EST, verbatim)
- 2026-12-02 23:39 "matt.salem85" (the Google Drive destination account); 23:41 "they all have same limit its shared".
- 2026-12-03 11:36 "You actually wanted. Like fucking. Storage surface level fucking atomic separation between. Write and fucking read. Fucking God damn fucking retarded."
- 12:40 "OH NO WHAT WE HAVE IS A FUCKING COMPRIMISE FROM YOUR ORIGINAL FUCKING DOD BASED FUCKING STORAGE ADAPTER DESIGN!~!!! FOR MY PERSONAL 1 PEWRSON APP ON A TAILNET"
- 12:41 "YEA BUT ALSO ONLY HALF THE OVERKILL IT WAS BEFORE I STOP YOUR DUMB ASS" (his yes to: remove the read-only check and re-register salem85).

## What was built (facts, about 12:45 EST)
- `modules/Probata/probata/deploy/filestash/provider_credentials.py`: no longer rejects a Drive OAuth credential whose scope is not exactly `drive.readonly`. `direct_providers.py` `DriveRoot`: uses the scopes the credential carries.
- Cause fixed: registering salem85 at about 01:40 EST with its one full-access credential crashed the broker on start ("Drive OAuth credential is not read-only"). A rollback then left `holdings.json` and `root-grants.json` owned by group root instead of gid 10001, so the broker restart-looped until about 01:49 EST when the group was restored.
- salem85 registered: root `gdrive / internal-replay / salem85`, folder id 0AIo7sH_1WKoOUk9PVA, credential file `gdrive-salem85.json`, mount label "Google Drive salem85", in `/data/probata/config/holdings-provider-broker/holdings.json` on ovh-files; added to the three lists in `/data/probata/secrets/holdings/catalog/root-grants.json` that already held internal-replay salemnet. Backups: the `.before-salem85-20261203T063903Z` files beside each.
- Coolify app `duckdb-elt` (6xjiaoeqy5czdag6dkltdixr) pinned from e1de6dbf to 29bbbe2295b4a0d57b49f6b2db08be42621c0957; deployment zlkbhgcul6asky0jer2n5lkn finished; broker up with 0 restarts.
- Live check: WebDAV tree on 100.91.190.107:8316 lists "Google Drive salem85" (61 root entries) and salemnet (709).
- Not checked: Filestash UI; Workbench search with the new grants.

## Open
- salem85's file list in the Holdings catalog; the staged 3,191,407-document Tantivy index going live (TASK-24).
