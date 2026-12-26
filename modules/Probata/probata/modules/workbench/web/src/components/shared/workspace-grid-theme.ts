// Byline: Claude Code · Opus 5.5 · 2026-11-10 (moved from app/unit-workspace/geo/geo-grid.tsx; replaces the retired components/sbv/grid-theme.ts)
import type { Theme } from "@glideapps/glide-data-grid";
import { useMemo } from "react";

/** Approved token values (docs/design/workspace-system/tokens.css), used only if a custom property cannot be read. */
const FALLBACK = {
  accent: "#5CE0CE",
  onAccent: "#041113",
  surface: "#141414",
  surfaceRaised: "#191919",
  surfaceTile: "#27272A",
  surfaceHover: "#2A2A2E",
  surfaceSelected: "#303034",
  borderSubtle: "#353539",
  textPrimary: "#FAFAFA",
  textSecondary: "#D4D4D7",
  textMuted: "#BABABF",
  fontUi: 'Inter, "Segoe UI", system-ui, sans-serif',
} as const;

/**
 * Glide Data Grid theme read from the approved workspace tokens on the grid's host element.
 * Input: the element that hosts the grid (null until mounted). Output: a Glide `Theme` override,
 * or undefined until the host exists. No side effects. Glide paints to a canvas and cannot inherit
 * CSS, so every grid in the Workbench (messages, packages, imports, catalog events, geo) uses this
 * hook instead of hard-coded colours; it needs no React provider.
 */
export function useWorkspaceGridTheme(host: HTMLElement | null): Partial<Theme> | undefined {
  return useMemo(() => {
    if (!host) return undefined;
    const css = getComputedStyle(host);
    const v = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
    return {
      accentColor: v("--pw-color-accent", FALLBACK.accent),
      accentLight: v("--pw-color-surface-selected", FALLBACK.surfaceSelected),
      textDark: v("--pw-color-text-primary", FALLBACK.textPrimary),
      textMedium: v("--pw-color-text-secondary", FALLBACK.textSecondary),
      textLight: v("--pw-color-text-muted", FALLBACK.textMuted),
      textHeader: v("--pw-color-text-secondary", FALLBACK.textSecondary),
      textHeaderSelected: v("--pw-color-on-accent", FALLBACK.onAccent),
      bgCell: v("--pw-color-surface", FALLBACK.surface),
      bgCellMedium: v("--pw-color-surface-raised", FALLBACK.surfaceRaised),
      bgHeader: v("--pw-color-surface-raised", FALLBACK.surfaceRaised),
      bgHeaderHasFocus: v("--pw-color-surface-hover", FALLBACK.surfaceHover),
      bgHeaderHovered: v("--pw-color-surface-hover", FALLBACK.surfaceHover),
      bgBubble: v("--pw-color-surface-tile", FALLBACK.surfaceTile),
      bgSearchResult: v("--pw-color-surface-selected", FALLBACK.surfaceSelected),
      borderColor: v("--pw-color-border-subtle", FALLBACK.borderSubtle),
      horizontalBorderColor: v("--pw-color-border-subtle", FALLBACK.borderSubtle),
      linkColor: v("--pw-color-accent", FALLBACK.accent),
      fontFamily: v("--pw-font-ui", FALLBACK.fontUi),
      baseFontStyle: "13px",
      headerFontStyle: "600 12px",
    };
  }, [host]);
}
