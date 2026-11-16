# Evaluation brief — container/package model integration

Rewrite of the "MFS integration" request (which was a stray paste, not a task) against the work
actually in flight: the Container Studio container/package model, the tools this repo has, and the
integrations those tools imply.

---

## The question

**Does the current container/package integration plan hold up, and where does it break?**

Not "which of N competing architectures wins" — there is one architecture (ADR-0101 + owner rulings,
2026-11-09 → 2026-11-14). The question is whether the code, the stores and the contracts agree with it,
and where they don't.

## What is being evaluated

Four decisions made or implied this session, each with live code as evidence:

| # | Decision | Where it lives | State |
|---|---|---|---|
| D1 | **Package boundary** — ADR-0101 says a package is the *processing unit, not a conversation*; its Messenger example is `message_1..7.json` **plus** the media folders. `facebook.py:37` emits one package per representation, then links them with `SAME_CONVERSATION`. | `detectors/facebook.py` | Contradiction, unresolved |
| D2 | **Two container trees** — `home.build_home` writes `<package folder>/<original names>` in B2; `surrealfs_projection.py` writes `<ctr_id>/<package_id>/package.json`. Same package, two layouts, disagreeing folder names. | `home.py`, `surrealfs_projection.py` | Contradiction, unresolved |
| D3 | **Package naming** — owner types it, human-in-the-loop, no derivation. `package_label` / `_slug` / `_source_kind` / `_date_part` still derive names and are still called from the adopt path. | `membership.py`, `membership_api.py` | Code contradicts the ruling |
| D4 | **Packages and the graph** — packages never enter the platform graph; the graph is built strictly from extractions. Package-to-package links live in the container layer with a stated basis. | `surrealsink/client.go`, `documents.py` | Ruled; not yet enforced |

Plus the integration seams those four touch:

- **Unity `casevault.index.files`** — one row per *file*, 16 object-level columns, no package concept.
  How does a package-scoped process resolve its members?
- **PostgreSQL** — process journaling only. What exactly must be recorded for a run to be reconstructable
  from provenance alone, given packages are not graph nodes?
- **SurrealFS** — a real filesystem surface (the library does PUT/GET/HEAD on a `file` table), but our use
  of it is a one-way projection from the documents. What reads it as a primary path, if anything?
- **DuckDB ELT** — locator mode shipped (`X-Propria-Source-Mode: locator`), so bytes stream from B2 with no
  disk staging. Does the container model still assume a staged source anywhere?

## Method

1. **Rubric first.** Derive criteria from ADR-0101, `OWNER-RULES.md`, and the owner rulings in
   `GAPS-CONTAINER-MODEL-20261114.md` — not from what the code currently does. The code is the thing under
   test, so it cannot supply the criteria.
2. **Pairwise, per decision.** For each of D1–D4, compare the code's behaviour against the ruled model on
   each criterion. Record where the code is right and the doc is stale as readily as the reverse.
3. **Bias mitigation.** Two named biases to check explicitly:
   - *Confirmation*: this session built the code, so its choices look correct by authorship. Score the code
     against the ADR text, not against the reasoning that produced it.
   - *Sunk cost*: `package_label` and its helpers are ~90 lines written this session. Deleting them is the
     likely answer to D3. Score that honestly.
4. **Confidence, calibrated.** Per finding, state confidence and *what would change it* — a file, a line, a
   ruling. No finding without a named falsifier.
5. **Evidence rule.** Every claim cites a file and line, or a live read. No claim from a design document alone.

## Output shape

Per decision: **verdict** (holds / breaks / undecidable), **evidence**, **confidence + falsifier**,
**smallest change that resolves it**. Then one ranked list of what to fix first, and an explicit
**what is not broken** section so settled things don't get re-litigated.

## Explicitly out of scope

- Naming a package automatically (owner types it; ruled out 2026-11-15).
- Any MFS / MemFS integration — that text was a stray paste, not a task.
- Re-deriving the architecture. ADR-0101 and the owner rulings are the criteria, not candidates.