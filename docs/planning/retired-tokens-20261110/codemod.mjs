// Byline: Claude Code · Opus 5.5 · 2026-11-10
// One-time codemod: retired Workbench tokens and raw palette colours -> approved workspace tokens.
// Rules are the table in MAPPING.md (owner rulings Q-A..Q-D, 2026-11-10).
// Usage: node codemod.mjs <dir> [--write]   (dry run prints every distinct before -> after with counts)
import fs from "node:fs";
import path from "node:path";

const root = process.argv[2];
const write = process.argv.includes("--write");

// ---- retired semantic tokens, keyed by utility + token -------------------------------------------
const RETIRED = {
  background: { _: "pw-canvas" },
  foreground: { _: "pw-text-primary" },
  card: { _: "pw-surface" },
  "card-foreground": { _: "pw-text-primary" },
  popover: { _: "pw-surface-raised" },
  "popover-foreground": { _: "pw-text-primary" },
  primary: { bg: "pw-accent-fill", _: "pw-accent" },
  "primary-foreground": { _: "pw-on-accent-fill" },
  secondary: { _: "pw-surface-tile" },
  "secondary-foreground": { _: "pw-text-primary" },
  muted: { _: "pw-surface-tile" },
  "muted-foreground": { border: "pw-border-control", _: "pw-text-muted" },
  accent: { _: "pw-surface-hover" },
  "accent-foreground": { _: "pw-text-primary" },
  destructive: { _: "pw-danger" },
  border: { _: "pw-border-subtle" },
  input: { _: "pw-border-control" },
  ring: { _: "pw-accent" },
  nav: { _: "pw-chrome" },
  "nav-foreground": { _: "pw-text-primary" },
  sidebar: { _: "pw-chrome" },
  "sidebar-foreground": { _: "pw-text-secondary" },
  "sidebar-primary": { _: "pw-accent-fill" },
  "sidebar-primary-foreground": { _: "pw-on-accent-fill" },
  "sidebar-accent": { _: "pw-surface-selected" },
  "sidebar-accent-foreground": { _: "pw-text-primary" },
  "sidebar-border": { _: "pw-border-subtle" },
  "sidebar-ring": { _: "pw-accent" },
};
// var(--x) outside Tailwind classes (inline styles, CSS files)
const RETIRED_VAR = {
  background: "canvas", foreground: "text-primary", card: "surface", "card-foreground": "text-primary",
  popover: "surface-raised", "popover-foreground": "text-primary", primary: "accent", "primary-foreground": "on-accent-fill",
  secondary: "surface-tile", "secondary-foreground": "text-primary", muted: "surface-tile", "muted-foreground": "text-muted",
  accent: "surface-hover", "accent-foreground": "text-primary", destructive: "danger", border: "border-subtle",
  input: "border-control", ring: "accent", nav: "chrome", "nav-foreground": "text-primary", sidebar: "chrome",
  "sidebar-foreground": "text-secondary", "sidebar-primary": "accent-fill", "sidebar-primary-foreground": "on-accent-fill",
  "sidebar-accent": "surface-selected", "sidebar-accent-foreground": "text-primary", "sidebar-border": "border-subtle",
  "sidebar-ring": "accent",
};
const UTILS = ["ring-offset", "border-t", "border-b", "border-l", "border-r", "border-x", "border-y", "border", "bg", "text",
  "ring", "outline", "fill", "stroke", "from", "via", "to", "divide", "placeholder", "caret", "accent", "shadow", "decoration"];
const utilBase = (u) => (u.startsWith("border") ? "border" : u);

// ---- raw palette ----------------------------------------------------------------------------------
const HUE_ROLE = {
  amber: "attention", yellow: "attention", orange: "attention", purple: "attention", violet: "attention", fuchsia: "attention", pink: "attention",
  emerald: "positive", green: "positive", teal: "positive", lime: "positive",
  red: "danger", rose: "danger",
  blue: "accent", sky: "accent", indigo: "accent", cyan: "accent",
};
const GRAYS = new Set(["gray", "slate", "zinc", "neutral", "stone"]);
const SHADE_L = { 25: 0.985, 50: 0.97, 100: 0.94, 200: 0.88, 300: 0.8, 400: 0.68, 500: 0.55, 600: 0.45, 700: 0.37, 800: 0.28, 900: 0.22, 950: 0.14 };

// The retired graphite neutrals are slightly blue; they stay neutral surfaces/borders.
const HEX_NEUTRAL = new Set(["#314050", "#202b33", "#172129", "#1f2a33", "#3d4952", "#3c4952", "#43505a", "#151e25", "#2c373f", "#242e36", "#1d252c"]);
function hexInfo(hex) {
  let h = hex.replace("#", "");
  if (h.length === 3) h = [...h].map((c) => c + c).join("");
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2, d = max - min;
  const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
  let hue = 0;
  if (d) hue = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
  hue = (hue * 60 + 360) % 360;
  let role = null;
  if (HEX_NEUTRAL.has("#" + h.toLowerCase())) return { role: null, l };
  if (s >= 0.25 && d >= 0.1) role = hue < 20 || hue >= 340 ? "danger" : hue < 70 ? "attention" : hue < 175 ? "positive" : hue < 255 ? "accent" : "attention";
  return { role, l };
}

/** Map one colour (role or gray, with lightness) for one utility; returns the new class body (no variants). */
function mapColour(util, role, l, mod) {
  const base = utilBase(util);
  const keepMod = mod || "";
  if (!role) { // neutral
    if (base === "text" || base === "placeholder" || base === "fill" || base === "stroke" || base === "caret")
      return `${util}-${l >= 0.85 || l <= 0.25 ? "pw-text-primary" : l >= 0.75 || l <= 0.4 ? "pw-text-secondary" : "pw-text-muted"}`;
    if (base === "bg") {
      if (l >= 0.85) return `bg-pw-surface-tile${keepMod}`;
      if (l <= 0.13) return `bg-pw-surface${keepMod}`;
      if (l <= 0.2) return `bg-pw-surface-raised${keepMod}`;
      if (l <= 0.3) return `bg-pw-surface-selected${keepMod}`;
      return `bg-pw-border-control${keepMod}`;
    }
    return `${util}-${l >= 0.75 || l <= 0.4 ? "pw-border-subtle" : "pw-border-control"}`;
  }
  const solidL = l > 0.3 && l < 0.75;
  if (base === "bg") {
    if (solidL) return `bg-pw-${role === "accent" ? "accent-fill" : role}${keepMod}`;
    return `bg-pw-${role}${mod || "/10"}`;
  }
  if (base === "border" || base === "ring" || base === "outline" || base === "divide")
    return `${util}-pw-${role}${mod || (l >= 0.75 ? "/40" : "")}`;
  return `${util}-pw-${role}${keepMod}`;
}

const VARIANTS = String.raw`((?:[a-z0-9@*-]+(?:-\[[^\]\s]+\])?:|\[[^\]\s]+\]:|[a-z-]+-\[[^\]\s]+\]:)*)`;
const UTIL_RE = `(${UTILS.join("|")})`;
const RETIRED_ALT = Object.keys(RETIRED).sort((a, b) => b.length - a.length).join("|");
const reRetired = new RegExp(String.raw`(?<![\w-])${VARIANTS}${UTIL_RE}-(${RETIRED_ALT})(\/\d+|\/\[[^\]\s]+\])?(?![\w-])`, "g");
const PAL_ALT = [...Object.keys(HUE_ROLE), ...GRAYS].join("|");
const rePalette = new RegExp(String.raw`(?<![\w-])${VARIANTS}${UTIL_RE}-(${PAL_ALT})-(25|50|[1-9]00|950)(\/\d+)?(?![\w-])`, "g");
const reHex = new RegExp(String.raw`(?<![\w-])${VARIANTS}${UTIL_RE}-\[(#[0-9a-fA-F]{3,8})\](\/\d+)?(?![\w-])`, "g");
const reWhite = new RegExp(String.raw`(?<![\w-])${VARIANTS}(bg|text|border|ring|divide|fill|stroke)-(white|black)(\/\d+)?(?![\w-])`, "g");
const reRounded = /(?<![\w-])((?:[a-z0-9-]+:)*)rounded(-[trblse]{1,2})?(?:-(sm|md|lg|xl|2xl|3xl))?(?![\w-])/g;
const ROUND = { "": "control", sm: "control", md: "control", lg: "inset", xl: "card", "2xl": "card", "3xl": "card" };
const reVar = new RegExp(String.raw`var\(--(${Object.keys(RETIRED_VAR).sort((a, b) => b.length - a.length).join("|")})([,)])`, "g");

const COLOR_WORD = new RegExp(String.raw`^(${[...Object.keys(RETIRED), ...Object.keys(HUE_ROLE), ...GRAYS, "white", "black", "transparent", "current", "inherit"].join("|")}|pw-|\[#)`);
const COLOR_UTILS = new Set(UTILS);
/** Conflict key for the dark: resolution: variants (without dark) + utility group. */
function groupKey(tok) {
  const parts = tok.split(":"); const base = parts.pop(); const variants = parts.filter((p) => p !== "dark").join(":");
  for (const u of [...COLOR_UTILS].sort((a, b) => b.length - a.length)) {
    if (base.startsWith(u + "-") && COLOR_WORD.test(base.slice(u.length + 1))) return `${variants}|${u}:color`;
  }
  const m = base.match(/^-?(scale|rotate|translate-[xy]|opacity|shadow)(?:-|$)/);
  return m ? `${variants}|${m[1]}` : null;
}

const report = new Map();
const note = (a, b) => { if (a !== b) report.set(`${a}  ->  ${b}`, (report.get(`${a}  ->  ${b}`) || 0) + 1); };

/** Resolve dark: inside one class string: the dark value wins, the conflicting light value goes. */
function resolveDark(str) {
  if (!str.includes("dark:")) return str;
  const toks = str.split(/(\s+)/);
  const darkKeys = new Set(toks.filter((t) => /(^|:)dark:/.test(t) && !/(^|:)dark:bg-destructive\//.test(t)).map(groupKey).filter(Boolean));
  return toks.map((t) => {
    if (/^\s+$/.test(t) || !t) return t;
    if (/(^|:)dark:bg-destructive\//.test(t)) { note(t, "(removed: solid danger fill, owner Q-A)"); return "\u0000"; }
    if (/(^|:)dark:/.test(t)) { const n = t.replace(/(^|:)dark:/, "$1"); note(t, n); return n; }
    const k = groupKey(t);
    if (k && darkKeys.has(k)) { note(t, "(removed: dark value wins)"); return "\u0000"; }
    return t;
  }).join("").replace(/\s*\u0000/g, "").replace(/^\u0000\s*/, "");
}

/** Labels on a solid fill take that fill's on-colour (owner Q-A). */
function fixFillLabels(str) {
  const fills = new Map(); // variant prefix -> label class
  for (const m of str.matchAll(/(?<![\w-])((?:[^\s:"'`]+:)*)bg-pw-(accent-fill|danger|positive|attention)(?![\w/-])/g)) {
    const label = m[2] === "accent-fill" ? "text-pw-on-accent-fill" : "text-pw-on-accent";
    if (!fills.has(m[1]) || label === "text-pw-on-accent") fills.set(m[1], label);
  }
  if (!fills.size) return str;
  return str.replace(/(?<![\w-])((?:[^\s:"'`]+:)*)text-(white|pw-text-primary|pw-on-accent-fill)(?![\w/-])/g, (m, v) => {
    const label = fills.get(v); if (!label) return m;
    const n = `${v}${label}`; note(`${m} (on fill)`, n); return n; });
}

function convertClasses(str) {
  str = resolveDark(str);
  str = str.replace(reRetired, (m, v, u, t, mod = "") => {
    const map = RETIRED[t]; const n = `${v}${u}-${map[utilBase(u)] || map._}${mod}`; note(m, n); return n; });
  str = str.replace(rePalette, (m, v, u, hue, shade, mod) => {
    const n = v + mapColour(u, GRAYS.has(hue) ? null : HUE_ROLE[hue], SHADE_L[shade], mod); note(m, n); return n; });
  str = str.replace(reHex, (m, v, u, hex, mod) => {
    const { role, l } = hexInfo(hex); const n = v + mapColour(u, role, l, mod); note(m, n); return n; });
  str = str.replace(reWhite, (m, v, u, c, mod) => {
    let n;
    if (c === "black") n = u === "text" ? `${v}text-pw-on-accent` : m; // scrims stay black
    else if (u === "text") n = `${v}text-pw-${mod && parseInt(mod.slice(1)) < 80 ? "text-secondary" : "text-primary"}`;
    else if (u === "bg") n = mod ? `${v}bg-pw-text-primary${mod}` : `${v}bg-pw-surface`;
    else n = `${v}${u}-pw-border-subtle`;
    note(m, n); return n; });
  str = str.replace(reRounded, (m, v, side = "", size = "") => { const n = `${v}rounded${side}-pw-${ROUND[size]}`; note(m, n); return n; });
  return fixFillLabels(str);
}

function convertFile(src, isCss) {
  let out = src.replace(reVar, (m, t, end) => { const n = `var(--pw-color-${RETIRED_VAR[t]}${end}`; note(m, n); return n; });
  if (isCss) return out.replace(/(@apply\s+)([^;]+);/g, (m, a, body) => a + convertClasses(body) + ";");
  // class strings: "...", '...', `...` (no nested quotes); comments untouched
  return out.replace(/(\/\/[^\n]*|\/\*[\s\S]*?\*\/)|"((?:[^"\\\n]|\\.)*)"|'((?:[^'\\\n]|\\.)*)'|`((?:[^`\\]|\\.)*)`/g, (m, comment, d, s, b) => {
    if (comment !== undefined) return m;
    const body = d ?? s ?? b; const q = m[0];
    return q + convertClasses(body) + q;
  });
}

const files = [];
(function walk(d) { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, e.name);
  if (e.isDirectory()) { if (e.name !== "node_modules" && e.name !== "upstream") walk(p); }
  else if (/\.(tsx?|css|mjs)(\.wip)?$/.test(e.name) && !p.endsWith(path.join("app", "globals.css")) && !p.endsWith("workspace-tokens.css")) files.push(p); } })(root);

const changed = [];
for (const f of files) {
  const src = fs.readFileSync(f, "utf8");
  const out = convertFile(src, f.endsWith(".css"));
  if (out !== src) { changed.push(path.relative(root, f).replaceAll("\\", "/")); if (write) fs.writeFileSync(f, out); }
}
console.log(`${write ? "WROTE" : "DRY RUN"}: ${changed.length} files`);
if (process.argv.includes("--files")) console.log(changed.join("\n"));
else console.log([...report].sort((a, b) => b[1] - a[1]).map(([k, n]) => `${n}\t${k}`).join("\n"));
