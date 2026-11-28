# Matt's run-through — 2026-11-23

_Notes kept while Matt goes through the live flow. Matt, 07:21 EST: "don't change, don't push anything out yet … I'm going to try and get all the way through the process as much as we can." Nothing here has been changed or deployed._

## Proposal `prop_b61a5ce54b6e6e7eb061ea30658cce04`: adopt `sms-20251102230302.xml` into a new container, SMS-M_SALEM

Matt is approving it with a generic package name.

| # | What Matt saw | What the record shows (read-only GET) | Likely cause |
|---|---|---|---|
| 1 | The format dropdown opens **white on white**: the option text can't be read. | — | A native `<select>` drop-down in a dark page. The options inherit light text, but the open list is drawn white. Needs `color-scheme: dark` or styled `option`s on that control. |
| 2 | **The rail and brand are cut off on the left** ("orkspace", "ources"). | — | Probably mine. The framed Proposals page lost `overflow-x: hidden` (`.pp-shell--framed`, 2026-11-23), so the long fingerprint and ID text can push the page sideways. |
| 3 | The detector "doesn't appear to have read anything": no message count, no participants, no date range. | The package's only proposed inputs are `date` 1762142582142 (backup header, 2025-11-03), `holder` Matt Salem (from container metadata) and `source_kind` sms_backup. The detected format is `smsbackuprestore_xml`. No counts, participants or date range are recorded. | Detection reads the header only. The byte-sniff metadata rule from 2026-11-20 (counts, parties, date span) isn't in this output. |
| 4 | **The preview features are gone**: you can't look inside the file before approving. | — | To check: the proposal screen has no file preview for this package. |
| 6 | Matt, 08:37 EST: "The workflow in general is just. It's terrible." | — | Collecting his specific complaints from the "App planning handoff" chat (he split the work at 08:36: that chat keeps the rest, this one does the UI). |
| 5 | ~~The dropdown shows chatgpt_official_json as the chosen format.~~ | The detector sniffed `smsbackuprestore_xml`. | **Not a bug.** Matt, 08:36 EST: "I was hovering." |
