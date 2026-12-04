# ReUI source fork for Probata review

Byline: Codex · GPT-6 · 2026-10-20.

This is a vendored, adapted subset of the donor, used by the review controls.
It is not a newly installed framework or a hosted GitHub fork.

Upstream repository: https://github.com/keenthemes/reui

Pinned revision: `067aa0dc7f8bbfec1cd76fc5ad31f842be5f569a`.
The GitHub commits API resolved that revision before retrieval. Raw files were
downloaded using that exact SHA, never a floating branch for the copied bytes.

| Adapted file | Exact upstream path                        | Retained original SHA-256                                          |
| ------------ | ------------------------------------------ | ------------------------------------------------------------------ |
| `tabs.tsx`   | `registry/bases/radix/ui/tabs.tsx`         | `96ad5bec050c42dc755c8254c9d7408a04969df29ce5230d29196d1c64bff497` |
| `alert.tsx`  | `registry-reui/bases/radix/reui/alert.tsx` | `feebd86218ef90c8a6d98056ba52db7529859a20fe79ff3e9c179c1794f9148c` |

Unmodified originals are retained in `upstream/*.tsx.txt`. The exact upstream
MIT notice is retained in `LICENSE.md` (Copyright 2025 Keenthemes Inc).
MIT permits use/modification/distribution subject to retaining its notice.
The pinned source and license, rather than a marketing-page badge, establish
provenance and reuse terms.

## Adaptations

- Keep the donor's compositional API, CVA variants, Radix behavior, data slots,
  tab line treatment, and responsive alert action layout.
- Route `cn` through Probata's existing `@/lib/utils`; no `cn` package install.
- Translate donor `data-active`, `data-horizontal` and `data-vertical` selectors
  into the installed Radix `data-state` / `data-orientation` selectors.
- Forward `orientation` to Radix Root (the downloaded wrapper consumed it).
- Replace donor style-pack markers with existing tokens and radius; retain only
  supported default/destructive alert variants rather than invent new global colors.
- Let tabs wrap, provide 44px targets, preserve visible keyboard focus, and avoid
  clipping the alert title. Existing `Button` supplies actions.
- Remove unused exported style factory, and add component contract comments.

## Actual utilization

`../../review-controls.tsx` imports the forked tabs and alert components.
`ReviewResultTabs` adds only caller-supplied IDs/content and visible disabled
reasons; `ReviewResultNotice` supplies the result state and recovery action.
The Storybook Ready/Loading/Empty/Error specimens exercise those imports.
VPS keyboard and width checks target the rendered donor-based composition.

## Updating the fork

Resolve a new explicit upstream commit, compare it against the retained originals,
revalidate its license, and preserve these compatibility adaptations. Verify
orientation, activation, disabled states, focus and phone layout before adoption.
Do not run a registry installer over existing primitives or overwrite local changes.
