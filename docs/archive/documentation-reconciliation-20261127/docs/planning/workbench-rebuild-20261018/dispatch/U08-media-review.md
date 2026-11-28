# U08 - Probata — images, audio and video review

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Image/audio/video viewer adapters, transcript/OCR alignment and applicable bounded media tools. No source placement, common host, graph or global schema ownership.

## Existing implementation to reconcile

- `modules/Probata/probata/server/tools`
- `modules/Probata/probata/modules/workbench/web/src/components`
- `docs/planning/workbench-rebuild-20261018/REBUILD-PLAN.md`

## Functional deliverable

Reuse current media tools, including authorized TwelveLabs integration where present, to show original media alongside timed transcript/OCR and extraction results. Select media controls only for supported source types. Resolve full source package references, attachment errors and exact time/frame/region links. No automatic paid processing or media publication.

## Required proof

Controlled image region, audio/video offset, missing track, partial transcript, player/source synchronization and repeat-open; readable keyboard and phone controls. Validate actual existing tool registrations before extending.

Acceptance: A05, A16, A23, A24, A26, A27. Dependencies: U01, U04, U10.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing OCR/STT/video tools and native media viewers
- D054: swiper.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/swiper-js/
- D055: fancybox.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/fancybox-js/
- D056: lightgallery.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/lightgallery-js/
- D058: hammer.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/hammer-js/
- D081: howler.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/howler-js/
- D082: model-viewer.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/model-viewer-js/
- D114: TwelveLabs - Reuse only existing authorized bounded video tool where needed. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-media-review-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
