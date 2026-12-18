**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Approved workspace baseline

Follow the [browser application guide](../../../AGENTS.md#active-workbench-design-authority). It routes current Search, Studio and Intake work to the latest owner-approved requirements and preserves shared visual primitives. The November 5 design approval retains its original reviewed scope; the November 28 workflow correction governs these interfaces. Use the actual approved visual assets for applicable styling, and the current owning contracts for interaction and acceptance. Geo and Dawarich remain deferred to their separate owner discussion. The old theme and rejected preview are history.
Compact cards are read-only. Agent Chat is no longer a card: on 2026-11-22 19:06 EST
the owner chose a right-side chat dock ("Go with A: right-side chat dock"), replacing
the 2026-11-14 compact chat card. The dock sits beside every view, collapses to a strip
(remembered per browser), and steps aside while the full Agent Chat page (`view=chat`)
is open. It keeps the composer, replies and model picker; its single live controller
survives every move. Metadata takes Chat's old top-row slot. Knowledge Processing has Proposed/Completed in one card.
Messages, Context, GPS Location Data ("Geo Data" until 2026-11-12; "GPS" in the menu) and Audio & Video have distinct roles; Photos is deferred.
Product Search excludes Docstore; derived SurrealFS work is cataloged separately from
its content-index status. Preserve all source/version/record links and return state.

Keep existing Sources/reader/backend ownership. Discuss material workflow/category
changes with the owner. Never fabricate data to resemble the PNG. Prove rendered
appearance and real behavior; browser checks use the existing VPS/CI only, never the
owner's host. Scoped slice: docs/design/workspace-system/implementation/S01-shell-and-overview.md.
