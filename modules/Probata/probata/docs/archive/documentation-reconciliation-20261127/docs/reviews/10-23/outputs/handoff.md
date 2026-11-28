# Handoff — live Probata Workbench browser audit, 14 October 2026

Read-only human-style audit completed against the existing private Workbench at https://workbench.tilapia-skilift.ts.net using the existing authorized VPS/devbox browser. Desktop 1440×900 and phone width 390×844 were exercised. No Windows desktop browser automation, public exposure, code change, processing, evidence decision, saved context revision, or destructive action was performed. Existing private messages were read with owner authorization; message bodies are omitted from all deliverables.

The six-step goal remains: open indexed source → inspect original/relevance → inspect hash/provenance → choose suitable parser and process → read extracted result → fill gaps/context. The safe original was LEVEL-2-ARCHITECTURE.md; format recommendation and original preview worked, but SHA256 was not hashed and no catalog record resolved. No processing was started. Existing records supplied the read/review branch; this is not successful acceptance of one complete newly processed journey.

Highest-priority observed problems:

1. Activity → Completed → message_3.json → View completed import reaches `/read?resource=p_pAEt_NplL8ouJR5ESTqAj2ruBPW5Xf&mode=LIVE` and fails with 409: preview mode cannot be verified; old run needs an explicit durable mode receipt. Operation details return 200. The page misleadingly shows source verification in progress; 46 of 50 preview runs are hidden for unknown mode. The same filename can be read through the imported conversation path. Preserve action safeguards; provide a truthful read-only result path and a governed legacy-receipt repair path.
2. Imported message_3.json conversation: 40 rendered messages contained 7 distinct body/time pairs; after Load earlier, 80 contained 14. Inspected repeats have distinct Original record IDs. Root cause is unverified; reconcile source/version/generation/storage/projection before changing records. Do not delete originals or deduplicate on text alone. The displayed 60,000 count is not verified unique messages.
3. Read analysis repeatedly calls `/api/analysis/projections` and receives 404. Retry fails; ordinary reading is pushed below the broken panel.
4. Sources at 390×844 retains three panes: folder names collapse, file text clips, and details wrap into an approximately 100px column.
5. Original preview is below metadata/handler/history/catalog controls; reading is below selection/search/analysis. Content needs the primary screen space.
6. INDEX.md search from Code shows 70 loaded same-basename results without parent paths; breadcrumb and root-wide scope are difficult to reconcile.
7. Canceled preview mixes canceled/stopped/in-progress states, a continuation action, and multiple re-run choices. Writes were not clicked; unsafe backend execution is not established.

P2: unrelated phone/AI controls on Markdown; raw diagnostic and version-ID text; working folder/search lost through main navigation; Dev scope unclear; raw serialized export text in search results; Done/Completed/Extractions describe different stages without a coherent availability explanation.

Confirmed successes: original text loads, folder navigation works, a unique Full text query returns a proper empty state, Activity status filtering works, source/conversation selection and message paging work, Source records and Extractions open, Add context opens and Cancel discards an unsaved draft, folder URL refresh/browser Back preserve location, and basic Tab/Enter navigation works. Saved revision persistence, actual processing, attachments, physical-phone behavior, and formal accessibility remain untested.

Implementation groups: (A) restore completion-to-readable-result and deployed API alignment; (B) reconcile message identity/counts; (C) unify attempt state/actions and explain Dev/parsed/extracted scope; (D) content-first and mobile single-pane layouts; (E) searchable paths/readable snippets/preserved navigation; (F) conditional controls and human-readable errors; (G) authorized controlled six-step acceptance with durable receipts and reopen proof. Hash/custody controls must not become a new mandatory gate for ordinary context ingestion; AI conversation material remains distinct from formal evidence.

Exact deployed revision was not established. Matching navigation was found in portal-health-repair-20261011; analysis implementation exists in extracted-package-web-20261012. Deployment mismatch is a hypothesis to verify, not a proven diagnosis.

Local evidence package: `E:\AI_Workspace\2026-10-14\referenced-chatgpt-conversation-this-is-an\outputs`. Main report: `Probata-live-browser-audit-2026-10-14.md`; gallery: `evidence-gallery.html`; reproducible click log: `click-sequence.csv`; sanitized request/count observations: `observations.json`. This handoff does not supersede prior decisions or authorize repairs, deployment, data changes, or new processing.
