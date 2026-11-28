# Retired Workbench tokens → workspace tokens

> _Byline: Claude Code · Opus 5.5 · 2026-11-10_. Owner order 2026-11-10 09:46: "retired design tokens -- DELETE THIS SHIT".
> Scope: `modules/Probata/probata/modules/workbench/web/src`. Approved set: `--pw-*` (`docs/design/workspace-system/tokens.css`, rev 1.0.1).

## How the conversion works

- `workspace-tokens.css` is imported once from `globals.css`, and the class `propria-workspace-v1` goes on `<html>`, so every screen and every portal (dialogs, menus, toasts) gets the `--pw-*` values. The token file itself is unchanged; it must stay identical to the governed `tokens.css`.
- `globals.css` gets Tailwind aliases that point at the approved tokens and nothing else: `--color-pw-<role>: var(--pw-color-<role>)` and `--radius-pw-<role>: var(--pw-radius-<role>)`. That gives classes such as `bg-pw-surface`, `text-pw-text-muted`, `border-pw-border-subtle`, `rounded-pw-control`; `/10`-style opacity modifiers keep working.
- Every retired class and `var(--…)` is rewritten by a codemod driven by this table, then the retired definitions (`:root`, `.dark`, the old `@theme` entries, `.platform-*`), `components/sbv/grid-theme.ts` and the light/dark `ThemeProvider` are deleted.

## Colours (keyed by utility + token)

| Retired | Workspace | Notes |
|---|---|---|
| `bg-background`, `ring-offset-background`, `text-background` | `pw-canvas` | page |
| `text-foreground`, `fill-foreground`, `bg-foreground` | `pw-text-primary` | |
| `bg-card` | `pw-surface` | cards, panels |
| `text-card-foreground`, `text-popover-foreground`, `text-secondary-foreground`, `text-accent-foreground`, `text-sidebar-accent-foreground`, `text-nav-foreground` | `pw-text-primary` | |
| `bg-popover`, `fill-popover` | `pw-surface-raised` | "menus" per 01-foundations |
| `bg-primary`, `bg-sidebar-primary` | `pw-accent-fill` | filled primary action |
| `text-primary-foreground`, `text-sidebar-primary-foreground` | `pw-on-accent-fill` | label on the fill |
| `text-primary`, `border-primary`, `border-l-primary`, `border-b-primary`, `ring-primary`, `outline-primary` | `pw-accent` | links, active lines |
| `bg-secondary`, `bg-muted`, `fill-muted` | `pw-surface-tile` | |
| `text-muted-foreground`, `bg-muted-foreground` | `pw-text-muted` | 780 + 2 uses |
| `border-muted-foreground` | `pw-border-control` | |
| `bg-accent`, `fill-accent` | `pw-surface-hover` | retired `accent` was a subtle hover/selected surface, **not** blue |
| `bg-sidebar-accent` | `pw-surface-selected` | selected nav row |
| `text-destructive`, `border-destructive`, `ring-destructive`, `bg-destructive/NN` | `pw-danger` | |
| `border-border`, `divide-border`, `bg-border`, `stroke-border`, `border-sidebar-border`, `bg-sidebar-border` | `pw-border-subtle` | |
| `border-input`, `bg-input` | `pw-border-control` | control edges, switch track |
| `ring-ring`, `border-ring`, `outline-ring`, `ring-sidebar-ring` | `pw-accent` | focus |
| `bg-nav`, `bg-sidebar` | `pw-chrome` | |
| `text-sidebar-foreground` | `pw-text-secondary` | |
| `--chart-1…5` | deleted | defined, never used |

## Type and shape

| Retired | Workspace |
|---|---|
| `--font-inter` (Instrument Sans) / `font-sans` | `--pw-font-ui` (Inter, bundled) |
| `--font-geist-mono` (IBM Plex Mono) / `font-mono` | `--pw-font-mono` |
| `rounded-sm`, `rounded`, `rounded-md` (0–2 px) | `rounded-pw-control` (8 px) — default, see Q-C |
| `rounded-lg` (4 px) | `rounded-pw-inset` (10 px) |
| `rounded-xl`, `rounded-2xl` | `rounded-pw-card` (12 px) |
| `rounded-full` | unchanged (pill/circle) |

## Owner rulings, 2026-11-10 (no clear counterpart in the table above)

- **Q-A, solid danger fill:** pink fill with a dark label: `bg-pw-danger` + `text-pw-on-accent` (#07121C, about 9:1). White on `--pw-color-danger` fails contrast and there is no on-danger token.
- **Q-B, light mode:** removed. `ThemeProvider`, the header toggle, sonner's theme switch, the Storybook light/dark toolbar and the `dark:` variant go; each `dark:` value becomes the only value.
- **Q-C, corners:** by role: `rounded-sm`/`rounded`/`rounded-md` → control 8 px, `rounded-lg` → inset 10 px, `rounded-xl`/`rounded-2xl` → card 12 px, `rounded-full` unchanged.
- **Q-D, raw palette colours, converted in this pass:** amber/yellow/orange/purple/violet → `pw-attention` (no yellow); emerald/green/teal → `pw-positive`; red/rose → `pw-danger`; blue/sky/indigo/cyan → `pw-accent` (solid fills → `pw-accent-fill`); gray/slate/zinc → text primary/secondary/muted or border subtle/control by shade; white → `pw-text-primary` (a label on a fill takes that fill's on-colour). Light tints become `/10`–`/15` of the role colour; hard-coded `[#hex]` pairs map the same way by hue.
