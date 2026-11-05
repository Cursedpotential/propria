---
status: proposed-for-owner-approval
version: 1.0.0-rc.1
---

# Visual foundations

The workspace should read like the approved image: dense, calm, neutral charcoal, thin quiet boundaries, blue accents, left-aligned information, and different shapes for different jobs. The background is not blue-gray; the cards are not a collection of centered placeholder icons. Large headings, oversized empty space, bright panel outlines, warm paper and yellow accents do not belong in this baseline.

## Observed versus specified

Observed raster anchors at the supplied resolution: left rail about 182 px; top bar about 54 px; content begins around x=205; first card row around y=140. Reference surface sample (400,150) is `#101213`; an edge sample (400,140) is `#181A1C`. These observations are evidence, not a recovered token sheet. Anti-aliasing, compression and gradients make a sampled pixel unsuitable as an entire palette.

The values below are deliberate proposals to reproduce that appearance consistently, with legible controls and text. The PNG does not establish its font family or unseen states.

## Color roles

| Token | Value | Use |
|---|---|---|
| canvas | `#0C0D0E` | Page and persistent shell |
| surface | `#111315` | Main cards and expanded work surfaces |
| surface-raised | `#181B1F` | Inset summaries, menus, selected tool areas |
| surface-hover | `#1D242B` | Interactive hover, used sparingly |
| surface-selected | `#162433` | Selected navigation/row background |
| border-subtle | `#23272B` | Decorative panel separation; not a focus indicator |
| border-control | `#697580` | Necessary input/control boundary against dark surfaces |
| text-primary | `#F1F3F5` | Titles and important values |
| text-secondary | `#C4CBD3` | Field labels and body detail |
| text-muted | `#9CA7B3` | Captions and nonessential metadata |
| accent | `#58ADFF` | Active icons, links, focus and primary action fill |
| accent-hover | `#80C1FF` | Hover treatment for accent controls |
| on-accent | `#07121C` | Primary-action label; do not use low-contrast white on pale blue |
| positive | `#58D7AF` | Explicit positive data state when appropriate |
| attention | `#C6A0FF` | Attention/uncertainty with a text label; no yellow |
| danger | `#FF8793` | Failed operation or contradiction, with a specific label |

Status semantics are not interchangeable. A blue processing check means the named operation succeeded; it does not mean reviewed, proven or evidence. “Supported” requires sources and a defined review meaning. Neutral, blue, green, purple and red labels always include words or distinguishable shapes. Node colors identify a displayed category, never personal significance or credibility.

## Type

**Proposed family: Inter**, locally bundled at implementation with its font license. This is a new explicit choice for consistent metrics across browsers, not a claim that Inter was used in the original PNG. Use weights 400, 500 and 600; 700 only for small numeric totals when the visual comparison justifies it. Fallback: `Segoe UI`, system sans-serif. Monospaced locators/hashes use `ui-monospace`, `Cascadia Code`, monospace.

| Role | Size / line height | Weight |
|---|---|---|
| Page heading | 28 / 34 px | 600 |
| Expanded-module heading | 22 / 28 px | 600 |
| Selected source name | 18 / 24 px | 600 |
| Card title | 15 / 20 px | 600 |
| Body / readable field value | 14 / 20 px | 400 |
| Dense row / label | 13 / 18 px | 400 or 500 |
| Caption / timestamp / pill | 12 / 16 px | 400 or 500 |
| Metric value | 20 / 26 px | 600, tabular numerals |

Do not use 10 px critical text to force all rows above the fold. Do not uppercase whole sentences. Small uppercase section labels may use 0.08em tracking. Long names retain a full accessible value; truncate only where an adjacent disclosure or expanded view makes the original available. Reading surfaces support adjustable text size independently of shell density.

Inter's official source documents UI-oriented metrics, tabular figures and its open font license: [Inter](https://rsms.me/inter/). Choosing it still requires a rendered comparison before implementation acceptance.

## Spacing and geometry

Spacing scale: 2, 4, 6, 8, 12, 14, 16, 20, 24, 32 px. Use 14 px between overview cards; 16–20 px card content inset; 12 px compact component spacing; 6–8 px icon/text spacing. Use 8 px increments for expanded-view grouping where the denser reference rhythm is not needed.

| Shape | Radius / geometry | Purpose |
|---|---|---|
| Card / expanded container | 12 px | Stable section boundary |
| Inset block / preview | 8 px | Nested information |
| Button / input / thumbnail | 6 px | Manipulable control or source media |
| Status / category pill | Full pill | Short categorical state |
| Message bubble | 12 px; 4 px on source-side lower corner | Sender-aware conversation rhythm |
| Avatar / workflow marker | Circle | Person or discrete progression point |
| Divider | 1 px | Structural separation |
| Focus ring | 2 px with 2 px offset | Clear keyboard target |

Corners have meaning; do not make every icon, graph node, status and thumbnail the same rounded square. Avoid glow, broad drop shadows and decorative gradients. Raised overlays may use a restrained black shadow to separate layers. The reference's subtle lighting is not a reason to add noisy textures.

## Icons and assets

Proposed shell family: existing Lucide outline icons, selected because the reference uses thin, simple outline home/folder/file/link/message/clock/network shapes. Use 20 px in navigation and headings, 16 px in dense controls, usually 1.75 px stroke. This is a proposal with a visual-match requirement, not a default import decision. Do not mix unrelated icon weights. [Lucide official guide](https://lucide.dev/guide/).

Preserve the actual Propria brand asset if available; do not redraw its logo as an approximate new mark. Source thumbnails come from actual source media. A missing image gets an honest file-type representation and text, not generated evidence-like imagery. Avatars reflect actual metadata or initials; no fabricated faces.

## Interaction and motion

Default action height 32 px; compact controls may be 28 px while maintaining a minimum 24 × 24 px target. Primary navigation is 44 px high. Hover may change a surface or underline, not layout. Focus is visible independently of hover. Motion is 120 ms for hover and 180 ms for expansion affordances; avoid animating a whole dense dashboard. Respect reduced-motion preferences. Loading does not pulse entire blocks of source text or steal focus.

## Accessibility baseline

Target WCAG 2.2 AA: normal text contrast at least 4.5:1, large text at least 3:1, and necessary non-text boundaries/focus indicators at least 3:1 against adjacent colors. Decorative card edges may remain quiet because headings and spacing establish grouping. Provide keyboard operation, visible unobscured focus, meaningful names, text alternatives for charts/maps, and reflow/zoom without losing controls. The relevant primary reference is the [W3C quick reference](https://www.w3.org/WAI/WCAG22/quickref/).

These are design targets, not a compliance claim. Token-pair contrast is checked in the package validation; actual composites, disabled states, browser focus, screen readers, zoom and keyboard operation require implementation tests. Keep critical status text legible; disabled controls show why they are unavailable.

## Token ownership

`tokens.json` is the proposed semantic source. `tokens.css` is its generated, scoped projection under `.propria-workspace-v1`, held in this documentation package only. The app does not import it yet. After approval, adapters consume semantic roles rather than copying donor colors. Restrict overrides to the Workbench boundary; avoid broad selectors that recolor every nested donor component or other product.
