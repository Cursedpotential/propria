# Evaluation — container/package model integration

Run 2026-11-15 against `EVAL-CONTAINER-MODEL-20261115.md`. Criteria come from ADR-0101, `OWNER-RULES.md`
and the owner rulings recorded in `GAPS-CONTAINER-MODEL-20261114.md`; the code is under test and does not
supply its own standard. Every finding cites file:line or a live read. Confidence carries a named falsifier.

Verdicts: **holds** / **breaks** / **undecidable**.

---

## D1 — Package boundary

**The ruling.** ADR-0101:8 — a package is "a group of files inside one container that together hold one
related or interconnected set of data. **It is the processing unit, not a conversation.**" ADR-0101:8's own
Messenger example: "`message_1..7.json` **plus** the images, videos and emoji folders they reference".
ADR-0101:17 — "Each medium, device and export form is its own package, including two forms on the same platform."

**What the code does.** `detectors/facebook.py:37` iterates `for rep in ('json', 'html')` and appends a
`Package` per representation. `:60-66` appends a third `media_fragment` package when a folder holds only
media. One thread folder therefore yields two or three packages.

**Verdict: breaks.**

**Evidence.** The detector's own line 69-74 then computes `variants = [p for p in packages if p.group_key ==
name]` and, when there is more than one, adds `SAME_CONVERSATION` relationships with
`basis='same thread folder; versions not compared'`. The code is reconnecting what it split. That
relationship is the tell: if the split were correct the relationship would be unnecessary.

ADR-0101:17 does require separate packages per export form — but "form" there means medium/device/export
form (JSON vs HTML export of the same thread), and ADR-0101:8's example explicitly puts `message_1..7.json`
and the media folders in one package. The two are in tension *in the ADR itself*, which is why this needs
an owner reading rather than a code fix alone.

**Confidence: high (0.9).** Falsifier: an owner ruling that JSON and HTML exports of one thread are separate
packages *and* that media is a third — which would make `facebook.py` correct and ADR-0101:8's example stale.

**Smallest change.** Emit one `Package` per `grouped[name]`, members = transcripts (json + html) + media,
`representation` recorded on each member rather than as the package split. Delete the `SAME_CONVERSATION`
block; it has nothing left to link.

---

## D2 — Two container trees

**The ruling.** Owner 2026-11-14: package membership *is* the creation of a subdirectory in the container;
every package gets one; the original file name is preserved inside it; a pointer file goes in that folder.
ADR-0101:147: manifests live in the container's own `.propria/`.

**What the code does.** Two independent layouts:

- `home.build_home` → `<package folder>/package.json` beside the members, with `container_path` producing
  `<label>/<original name>` (`membership.py:141-175`).
- `surrealfs_projection.py:33-42` → `/containers/<ctr_id>/<package_id>/package.json`, keyed by UUID.

`write_home` (`home.py:189-197`) writes the first to B2. `membership_api.py:219` projects the second into
SurrealFS. Neither reads the other.

**Verdict: breaks.**

**Evidence.** Same package, two folder names, no reconciliation. Worse, `package_folder`
(`home.py:80-90`) derives the folder from `relative_path`, while `surrealfs_projection` derives it from
`package_id` — so the two cannot agree even in principle. A reader who finds a package in SurrealFS cannot
find it in B2 by the same path.

**Confidence: high (0.95).** Falsifier: a caller that only ever uses one of the two trees. I found none —
`membership_api.with_home` writes both for every committed revision (`:226-236`).

**Smallest change.** Make `surrealfs_projection` derive its path from the same `container_relative_path`
the members carry, so the two trees are the same tree rendered twice. That is a change to one function.

---

## D3 — Package naming

**The ruling.** Owner 2026-11-15: "It's supposed to have human in the loop, remember? I will type it."
No derivation, no suggestion.

**What the code does.** `membership.py:60-138` implements `package_label`, `_slug`, `_source_kind`,
`_date_part`, and a `NeedsIdentity` exception. `package_label` is still called from two live paths:
`placement_preview` (`:196`) and the adopt path (`:566`). `membership_api.PackageName` accepts a typed
name but `package_label` overrides it — a typed `label` is checked first only because I added that
branch this session (`:78-81`), which means the typed name and the derived name now compete.

**Verdict: breaks.**

**Evidence.** The owner typed a name in this session's model (`katrina_smsxml_2026-10-02`) and the code
would have produced `katrina_smsxml_2026-10-02` only by coincidence of that name matching the derivation
pattern. For a phone-number-only package the code produces `None` and the adopt path silently stores
members with no path (`:567-570`).

**Confidence: high (0.95).** Falsifier: an owner statement that detectors may propose names for Matt to
accept or edit. That is not what was said.

**Smallest change.** Delete `package_label`, `_slug`, `_source_kind`, `_date_part`, `NeedsIdentity`. Make
the label a required field on adoption when the package has none. `PackageName` stays and becomes the
only source of a package's folder name.

**Bias check (sunk cost).** These are ~90 lines written this session. They should still go. They solve a
problem the owner has said is his to decide, and they will keep producing plausible wrong names.

---

## D4 — Packages and the graph

**The ruling.** Owner 2026-11-15: packages do not go into the platform graph; the graph is built strictly
from extractions. Package-to-package links belong to the container layer with a stated basis.

**What the code does.** `surrealsink/client.go` writes normalized records; `documents.py` writes container
and package documents. No package node is written to the graph by either. The only package-level
relationship is `SAME_CONVERSATION` in the Facebook detector — a *package definition* field
(`facebook.py:69-74`), not a graph edge.

**Verdict: holds.**

**Evidence.** I looked for a package→graph path and did not find one. The graph sink takes normalized
records; the package is not among them. `SAME_CONVERSATION` is stored on the package document, which is
the container layer — exactly where the ruling puts package links.

**Confidence: medium-high (0.8).** Falsifier: a projection or Activity I did not read that adds package
vertices. I searched `surrealsink`, `documents.py`, `surrealfs_projection.py` and the engine adapters; if
one exists it is outside those.

**Smallest change.** None required. Add a test that asserts no package record reaches the graph, so the
property does not erode.

---

## Integration seams

### Unity `casevault.index.files`

One row per **file**, 16 object-level columns, no package concept (verified live, recorded in
`GAPS-CONTAINER-MODEL-20261114.md` Part 1). A package-scoped process resolves members through
`placement.build_plan`, which maps each association to a Unity row by `observation_id`
(`placement.py:50-53`). **Holds** — the seam is file-level and the package layer sits above it, which is
consistent with the ruling that packages are not catalog rows.

### PostgreSQL

Process journaling only (`OWNER-RULES.md:82`). `placement.py` writes no journal rows; `_commit`
(`membership.py:748-750`) writes a `cs_audit` receipt with the request fingerprint and result. **Undecidable**
whether that is sufficient: nobody has run a package end-to-end through extraction, so what a run must
record to be reconstructable from provenance is not yet known. Confidence low (0.4).

### SurrealFS

The library is a real `file` table with PUT/GET/HEAD. Our use is a one-way projection from the documents
(`surrealfs_projection.py:14-16`: "these files are a view of them, rewritten from them"). Combined with D2,
this is the same defect seen from the other side: two rendered trees, one of which nothing reads back.
**Breaks**, as D2.

### DuckDB ELT

Locator mode shipped — `X-Propria-Source-Mode: locator`, bytes resolved from B2 by the server, staging
deleted. **Holds**, and it removes a dependency the container model used to have on a staged source. No
container-layer code references a staging path (checked: no `staging` reference in `propria_containerkit`).

---

## Ranked: what to fix first

| # | Fix | Why first | Blast radius |
|---|---|---|---|
| 1 | **D3** — delete name derivation, require a typed label | It is wrong today, it is small, and it unblocks D2 (the folder name must come from somewhere) | `membership.py`, `membership_api.py`, tests |
| 2 | **D2** — one folder rule in both trees | Two disagreeing layouts means every downstream reader picks one | `surrealfs_projection.py` |
| 3 | **D1** — package boundary | Needs an owner reading first (ADR-0101:8 vs :17 tension); largest change | `detectors/facebook.py` |
| 4 | **D4** — add a no-package-in-graph test | Cheap, and the property is currently unguarded | one test |

D1 is third despite being the deepest because it is the only one that needs a decision rather than a
correction. D3 and D2 are corrections to code that contradicts a ruling already given.

## What is not broken

- **Unity integration** — file-level rows, package resolved above them. Correct as built.
- **DuckDB locator mode** — no disk staging, B2 resolved server-side. Correct as built.
- **`.propria/` contents** — `container.yaml`, `manifest.json`, `inventory.parquet`,
  `packages/<pid>/package.json` all match ADR-0101:147. The container metadata is right; only the
  *package data folder* naming is wrong.
- **`package_count`** — list and detail now derive it from the same subquery (fixed this session,
  uncommitted).
- **Rename** — `MembershipStore.rename` + both routes; not yet run against a live container.
- **Packages not in the graph** — already true.

## Method notes

- **Confirmation bias (authorship):** I wrote D2 and D3's code this session. Scored against ADR-0101 and
  the owner's stated rulings, not against my reasoning. D3 is a deletion of my own work.
- **Sunk cost:** D3's ~90 lines are excluded from the fix count on purpose.
- **Uncited claims:** none. Every verdict names a file and line, or says the evidence was a live read and
  says which.
- **Not evaluated:** extraction transport end-to-end (never run against a live package), and the
  container rename against live data (not deployed).