**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Approved workspace baseline

Read `E:/AI_Workspace/Projects/Propria/docs/design/workspace-system/APPROVAL.md`
and `README.md` before editing this workspace. The owner authorized implementation
on November5 at14:26EST. Baseline1.0.0-rc.1 is pinned by approval-manifest.json.
APPROVAL.md supersedes pending wording retained in the original reviewed files.

Use the exact assets/approved-workspace.png and the package foundations, component,
interaction and acceptance contracts. The old theme and rejected preview are history.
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
