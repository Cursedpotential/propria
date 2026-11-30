# HANDOFF 2026-11-30: TASK-72 Workbench UI plan (for Codex)

> _Byline: Claude Code · Opus 5.5 · 2026-11-30. The owner asked for this prompt at 11:33 EST._

STATUS: PLAN ONLY. Write no code. A Claude agent builds the plan after Matt approves it.

## DEAD (never use or bring back)

- Superindex and the `si.*` tables
- Weaviate
- Neo4j
- Agno and AgentOS
- Xplorer
- walks
- Portkey
- Authentik
- Keycloak
- Infisical
- n8n
- the old Propria portal and its oauth2-proxy (2026-11-30)

See `docs/DEAD-PIVOTED.md`.

## RULINGS that apply

- Root `AGENTS.md` HARD RULES: cross-reference Engram and Stele, commit when settled, finish tasks in order, no temporary deployments, no extra guardrails, keep it simple.
- `docs/DONORS.md` is mandatory reading before any UI work. Reuse donor components; do not invent new ones.
- One of each thing: one API, one component per job, no duplicate screens.
- Real data only. No mock screens presented as working.
- Matt alone makes review decisions. The UI must never act for him.
- Use real names, never party labels. Never redact.

## THE DIRECTION: build from the approved design proposal (read this first)

The governing record is `docs/design/ui-ux-audit-20261128/README.md`: the owner amendments and the "Proposed post-audit concept direction". The gallery is `GALLERY.md` and the assets are in `assets/`. The plan builds on the **seven concept images the owner liked**. It does not patch today's screens.

- **The current Search, Container Studio and intake screens are rejected as a whole.** They are not patterns to preserve. Keep only their contracts and their reusable functional code: source identity, provenance, whole-package boundaries, adoption authorization, and placement kept separate from processing.
- **Concept surfaces to plan:**
  - unified search and inspection
  - reconstruction workspace
  - intake workspace
  - investigation workspace and cockpit
  - analysis cross-reference with derived works
  - post-adoption corpus workspace
- **Authorized scope:** isolated frontend prototype skeletons plus adapter seams. Make no backend changes in this task.
- **Visual system:** keep the existing workspace dark tokens (`docs/design/workspace-system/`). Do not add a new theme.
- **Donors are distinct applications only** (owner correction 2026-11-28). Libraries and components are not donors.
  - The application donors are SBV, Timesketch (interaction patterns only), RAGFlow (selected components), Dremio (selected browsing UI), Weavit/turbopuffer-gui (viewer components), Spacedrive and Filestash (through Holdings only), and Retab/Extend (candidates).
  - `docs/DONORS.md` is stale (UX-007). Take each donor's capability from the audit's per-donor section, not from DONORS.md.
- **INITE Brain is under review.** Owner, 2026-11-30: the Brain fork may be replaced by a modular extraction pipeline, made of Docling, spaCy and Presidio, LangExtract and a decision model, run by Temporal and stored in Surreal. See `docs/planning/extraction-bakeoff-brief-20261130.md`. Plan the review screens against review-decision contracts, not against Brain-specific UI.
- **Deferred:** Geo and Dawarich (TASK-29). Semantica is dead.
- **Filestash is reachable from outside only through MCP.** In the UI, file viewing goes through Holdings.

## Owner requirements already given (verbatim where quoted)

- **Search screen: rejected as "AI slop".**
  - Remove the "Good / Bad copies / Everything" toggle.
  - Bad copies are only a name list, used to find the matching good copy. They are never searchable.
  - Add a file tree and real filters: type, file, device and more.
- **Case "people and identifiers" screen:** "the screen shouldn't even exist anymore". It reads the dead `si.si_comm_events_20260918`. Plan its removal.
- **Open items in `modules/Consignatio/docs/URGENT-TODO.md`** about the Workbench. Read that file's Workbench and Studio items and plan for each one:
  - white-on-white screen
  - preview gone
  - package view shows nothing read from the file
  - no next-step feedback after Approve
  - "Run queue now" fails
  - upload button needed
  - failures must be loud
  - remove the Provenance card
  - member labels show scan paths
  - chunk labels show record ordinals
  - P2 chunk review ignores donor decisions
  - "sources screen is god awful"
  - "One of everything"
- **The P3 Brain review screen loses Matt's choices when the tab closes.** Plan server-side saving through the existing Temporal review-decision path. Add no second state store.
- **Version two must not be designed out:** a WebMCP in-page agent that can see and drive every screen, and an MCP App inside the Claude and ChatGPT desktop apps.

## Objective

Produce one Workbench UI plan that fixes the items above and simplifies the screens.

## Read first

- `docs/specifications/00_START_HERE.md`
- `docs/DONORS.md`
- the Workbench code under `modules/Probata/probata/modules/workbench/`
- Stele TASK-72 (project `propria-bhian`) and its comments
- Engram project Propria: search "workbench", "search screen", "TASK-72"

## Deliverable

Write `docs/planning/task72-ui-plan-20261130.md`. It contains:

1. **Screen inventory:** each current screen with keep, merge or remove, and the reason.
2. **Per screen kept:**
   - purpose in one line
   - the data it reads (exact API route and table)
   - layout
   - the donor components it reuses
   - the URGENT-TODO items it closes
3. **The Search screen in detail:** the tree, the filters and how a good copy is found from a bad-copy name.
4. **Removals:** the Case people screen, the toggle and the Provenance card, each with the code paths to delete.
5. **Build order:** small slices, each one verifiable on the live Workbench.
6. **Questions only Matt can answer.** List them; do not guess.

Then commit the plan, add a comment on TASK-72 and append a labelled summary to Engram.
