"""Render a saved geo report run: database record -> Markdown -> HTML page.

A run (vestigia db/graph/017_reports.surql, fn::report_run) holds what each section's analysis returned when it ran.
These functions only format that stored result; they read no database and run no analysis, so a report can be rendered
at any time and always shows what was saved (owner 2026-11-12 15:47: "save them to surreal then they can be rendered
anytime.. DB to markdown to html /pdf").

Byline: Claude Code · Fable 5.2 · 2026-11-12. Design: vestigia docs/design/2026-11-11-reports-and-analysis.md.
"""

from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import quote

from markdown_it import MarkdownIt

MAX_ROWS = 1000
MAX_COLUMNS = 14
DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
HIDE = re.compile(r"(^|_)(id|ids|key|loc_key)$")
UNITS = (("_et", " (ET)"), ("_hm", ""), ("_mi", " (mi)"), ("_pct", " %"), ("_s", " (s)"), ("_m", " (m)"))
FIRST = (
    "day",
    "date",
    "month",
    "silent_from_et",
    "silent_to_et",
    "start_et",
    "end_et",
    "at_et",
    "time_et",
    "first_et",
    "last_et",
    "weekday",
    "hour",
)
NAMES = (
    "place",
    "place_name",
    "address",
    "before_place",
    "before_address",
    "after_place",
    "after_address",
    "from_place",
    "from_address",
    "to_place",
    "to_address",
)


def words(key: str) -> str:
    """A field name as a column heading, with its unit ("silent_from_et" -> "Silent from (ET)", "gap_hm" -> "Gap")."""
    for suffix, unit in UNITS:
        if key.endswith(suffix):
            return key[: -len(suffix)].replace("_", " ").strip().capitalize() + unit
    return key.replace("_", " ").strip().capitalize()


def rank(column: str) -> tuple[int, int, str]:
    """Where a column sits in reading order: when, then where, then the measures by name, with links last."""
    if column in FIRST:
        return (0, FIRST.index(column), column)
    if column in NAMES:
        return (1, NAMES.index(column), column)
    return (3 if column.endswith(("_link", "_url")) else 2, 0, column)


def ordered(columns: list[str]) -> list[str]:
    """Columns in reading order. The database returns an object's fields in name order, which puts "address" before
    "day"; a seconds column is dropped when the same measure is already shown as hours and minutes."""
    return sorted((c for c in columns if not (c.endswith("_s") and c[:-2] + "_hm" in columns)), key=rank)


def cell(value: Any) -> str:
    """One value as Markdown table text: links for addresses that are URLs, plain text otherwise, pipes escaped."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, list):
        return ", ".join(cell(v) for v in value[:8]) + (" …" if len(value) > 8 else "")
    if isinstance(value, dict):
        return "; ".join(f"{words(k)}: {cell(v)}" for k, v in list(value.items())[:6])
    text = str(value)
    if text.startswith(("http://", "https://")):
        return f"[map]({text})"
    return text.replace("|", "\\|").replace("\n", " ")


def day_link(text: str) -> str:
    """A date as a link that opens that day on the GPS page with every layer drawn."""
    found = DATE.match(text)
    if not found or len(found.group(1)) != 10:
        return text
    day = found.group(1)
    layers = quote('["visits","activities","paths","points","homes"]')
    return f"[{text}](/workspace?view=geo&g_start={day}&g_end={day}&g_layers={layers})"


def table(rows: list[dict[str, Any]]) -> str:
    """A list of records as a Markdown table: at most MAX_COLUMNS columns and MAX_ROWS rows, id fields left out, and the
    first date-like column linked to its day on the map."""
    columns: list[str] = []
    for row in rows[:50]:
        for key in row:
            if key not in columns and not HIDE.search(key):
                columns.append(key)
    columns = ordered(columns)[:MAX_COLUMNS]
    if not columns:
        return "_No columns._\n"
    first = rows[0]
    linked = next(
        (c for c in columns if isinstance(first.get(c), str) and len(first[c]) >= 10 and DATE.match(first[c])), None
    )
    lines = ["| " + " | ".join(words(c) for c in columns) + " |", "|" + "|".join(" --- " for _ in columns) + "|"]
    for row in rows[:MAX_ROWS]:
        cells = []
        for column in columns:
            text = cell(row.get(column))
            cells.append(day_link(text) if column == linked and isinstance(row.get(column), str) else text)
        lines.append("| " + " | ".join(cells) + " |")
    note = (
        f"\n_First {MAX_ROWS:,} of {len(rows):,} rows; the saved run holds them all._\n" if len(rows) > MAX_ROWS else ""
    )
    return "\n".join(lines) + "\n" + note


def value_markdown(value: Any, level: int = 3) -> str:
    """Whatever an analysis returned, as Markdown: a list of records becomes a table, an object becomes its plain values
    followed by one sub-heading per list or object inside it, and a plain value becomes a line."""
    if value is None:
        return "_Nothing returned._\n"
    if isinstance(value, list):
        if not value:
            return "_None found._\n"
        if all(isinstance(v, dict) for v in value):
            return f"{len(value):,} rows\n\n" + table(value)
        return ", ".join(cell(v) for v in value) + "\n"
    if isinstance(value, dict):
        plain = [(k, v) for k, v in value.items() if not isinstance(v, list | dict)]
        nested = [(k, v) for k, v in value.items() if isinstance(v, list | dict)]
        out = "".join(f"- **{words(k)}:** {cell(v)}\n" for k, v in plain)
        for key, inner in nested:
            if isinstance(inner, dict) and all(not isinstance(v, list | dict) for v in inner.values()):
                out += f"\n**{words(key)}:** " + "; ".join(f"{words(k)} {cell(v)}" for k, v in inner.items()) + "\n"
            else:
                out += f"\n{'#' * min(level, 6)} {words(key)}\n\n" + value_markdown(inner, level + 1)
        return out or "_Nothing returned._\n"
    return cell(value) + "\n"


def run_markdown(saved: dict[str, Any]) -> str:
    """The whole saved run as one Markdown document: title, label, what was asked, each section's stored result, and a
    method section naming every function, option and rule threshold. Input: fn::report_run's result. Reads nothing."""
    run, sections = saved["run"], saved.get("sections") or []
    params = run.get("params") or {}
    period = f"{params.get('start')} – {params.get('end')}" if params.get("start") else "Whole record"
    lines = [
        f"# {run.get('title', 'Report')}",
        "",
        f"**{run.get('label') or ''}**",
        "",
        f"- **Person:** {run.get('subject') or 'Unknown person'}",
        f"- **Period (Eastern):** {period}",
        f"- **Made:** {run.get('made_et')} ET",
        f"- **Export:** sha256 `{run.get('source')}`",
        f"- **Status:** {run.get('status')}",
        "",
    ]
    for section in sections:
        lines += [f"## {section.get('heading')}", ""]
        if section.get("error") == "Not built":
            lines += ["_Not built._", ""]
        elif section.get("error"):
            lines += [f"**This section failed:** {section['error']}", ""]
        else:
            lines += [value_markdown(section.get("value")), ""]
    lines += [
        "## Method",
        "",
        "Each section is what one stored function returned when the report ran. Nothing was edited afterwards.",
        "",
    ]
    lines += ["| Section | Analysis | Function | Seconds |", "| --- | --- | --- | --- |"]
    for section in sections:
        if section.get("error") != "Not built":
            lines.append(
                f"| {section.get('heading')} | {section.get('analysis')} | `{section.get('calls')}` | {cell(section.get('seconds'))} |"
            )
    options = {k: v for k, v in params.items() if k not in ("start", "end") and v is not None}
    lines += ["", f"- **Database:** `{run.get('database')}`", f"- **Options sent:** {cell(options) or 'none'}"]
    rules = run.get("rules") or {}
    night = rules.get("night_rules") if isinstance(rules.get("night_rules"), dict) else None
    if night:
        lines.append(
            "- **Night-label rules in force:** " + "; ".join(f"{words(k)} {cell(v)}" for k, v in night.items())
        )
    if isinstance(rules.get("rules"), list):
        lines += ["", "### Rules and thresholds in force", "", "| Rule | Value |", "| --- | --- |"]
        lines += [f"| {row.get('rule')} | {cell(row.get('value'))} |" for row in rules["rules"]]
    elif rules and not night:
        lines.append(f"- **Rule thresholds in force:** {cell(rules)}")
    return "\n".join(lines) + "\n"


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: light dark; --bg: #fff; --text: #16181b; --muted: #5d6670; --line: #d9dde2; --head: #f3f5f7; --link: #1a5fb4; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg: #111316; --text: #f2f3f5; --muted: #9aa1a9; --line: #2a2f35; --head: #1a1d21; --link: #5aa8f7; }} }}
body {{ margin: 0; padding: 24px 28px 48px; background: var(--bg); color: var(--text); font: 13px/18px Inter, "Segoe UI", system-ui, sans-serif; }}
main {{ max-width: 1400px; margin: 0 auto; }}
h1 {{ margin: 0 0 4px; font-size: 20px; line-height: 26px; }}
h2 {{ margin: 28px 0 8px; padding-top: 12px; border-top: 1px solid var(--line); font-size: 15px; line-height: 20px; }}
h3, h4, h5 {{ margin: 16px 0 6px; font-size: 13px; }}
a {{ color: var(--link); text-decoration: none; }} a:hover {{ text-decoration: underline; }}
ul {{ margin: 6px 0; padding-left: 18px; }} p {{ margin: 6px 0; }}
code {{ font: 12px ui-monospace, "Cascadia Code", monospace; overflow-wrap: anywhere; }}
.tools {{ display: flex; gap: 8px; align-items: center; margin: 6px 0; }}
.tools input {{ height: 26px; width: 240px; padding: 0 8px; border: 1px solid var(--line); border-radius: 6px; background: var(--bg); color: var(--text); font: inherit; }}
.tools span {{ color: var(--muted); font-size: 12px; }}
.wrap {{ overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 12px; line-height: 16px; font-variant-numeric: tabular-nums; }}
th, td {{ padding: 4px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; white-space: nowrap; }}
td {{ max-width: 340px; overflow: hidden; text-overflow: ellipsis; }}
th {{ position: sticky; top: 0; background: var(--head); cursor: pointer; user-select: none; }}
th[aria-sort="ascending"]::after {{ content: " ▲"; }} th[aria-sort="descending"]::after {{ content: " ▼"; }}
tr:last-child td {{ border-bottom: 0; }}
.bar {{ display: flex; gap: 12px; align-items: center; margin-bottom: 12px; color: var(--muted); font-size: 12px; }}
.bar button {{ height: 26px; padding: 0 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--head); color: var(--text); font: inherit; cursor: pointer; }}
@media print {{ body {{ padding: 0; font-size: 10pt; }} .bar, .tools {{ display: none; }} .wrap {{ overflow: visible; border: 0; }} td, th {{ white-space: normal; max-width: none; }}
  th {{ position: static; }} h2 {{ break-after: avoid; }} tr {{ break-inside: avoid; }} a {{ color: inherit; }} }}
</style></head><body><main>
<div class="bar"><button type="button" onclick="print()">Print or save as PDF</button><a href="?format=md">Markdown</a></div>
{body}
</main>
<script>
// Each table can be sorted by a click on a column heading and filtered by typing; nothing is fetched.
for (const table of document.querySelectorAll("table")) {{
  const wrap = document.createElement("div"); wrap.className = "wrap"; table.before(wrap); wrap.append(table);
  const rows = () => [...table.tBodies[0].rows];
  if (rows().length > 8) {{
    const tools = document.createElement("div"); tools.className = "tools";
    const input = document.createElement("input"); input.type = "search"; input.placeholder = "Filter rows"; input.setAttribute("aria-label", "Filter rows");
    const count = document.createElement("span"); tools.append(input, count); wrap.before(tools);
    input.addEventListener("input", () => {{ const q = input.value.trim().toLowerCase(); let shown = 0;
      for (const r of rows()) {{ const on = !q || r.textContent.toLowerCase().includes(q); r.hidden = !on; if (on) shown++; }}
      count.textContent = q ? shown.toLocaleString() + " shown" : ""; }});
  }}
  [...table.tHead.rows[0].cells].forEach((th, i) => th.addEventListener("click", () => {{
    const down = th.getAttribute("aria-sort") === "ascending";
    for (const other of table.tHead.rows[0].cells) other.removeAttribute("aria-sort");
    th.setAttribute("aria-sort", down ? "descending" : "ascending");
    const value = r => r.cells[i]?.textContent.trim() ?? "", number = t => {{ const n = Number(t.replace(/[,$%]/g, "")); return t !== "" && !Number.isNaN(n) ? n : null; }};
    const sorted = rows().sort((a, b) => {{ const x = value(a), y = value(b), nx = number(x), ny = number(y);
      const c = nx !== null && ny !== null ? nx - ny : x.localeCompare(y); return down ? -c : c; }});
    table.tBodies[0].append(...sorted);
  }}));
}}
</script></body></html>
"""


def run_html(saved: dict[str, Any]) -> str:
    """The saved run as one self-contained HTML page: the Markdown rendered, tables that sort and filter in the browser,
    day links back to the GPS page, a print layout (the browser's "Save as PDF"), and nothing fetched from elsewhere."""
    body = MarkdownIt("commonmark").enable("table").render(run_markdown(saved))
    return PAGE.format(title=html.escape(str(saved["run"].get("title", "Report"))), body=body)
