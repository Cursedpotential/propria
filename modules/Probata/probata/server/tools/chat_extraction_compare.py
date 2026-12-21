"""Compare Workbench chat extraction runs using a private approved-window checkpoint.

Run with --manifest CHECKPOINT.json --base-url URL --out REPORT.html. If supplied,
--additional accepts a second checkpoint or a JSON object mapping 1-based window
numbers to extraction run IDs. The companion snapshot keeps completed, verified
baseline observations immutable as later windows finish. This uses GET routes only.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from html import escape
import json
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import urlopen

_PIN_FIELDS = (
    "package_id", "occurrence_id", "version_id", "archive_member", "generation_id",
    "plan_ref", "plan_revision", "plan_digest",
)
_ANCHOR_FIELDS = ("conversation_id", "turn_id", "field_pointer")
_LIMIT = 100


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(content, encoding="utf-8")
    pending.replace(path)


def _get(base, route, **params):
    suffix = "?" + urlencode(params) if params else ""
    with urlopen(f"{base}/v1/{route}{suffix}", timeout=25) as response:
        return json.load(response)


def _checkpoint(data):
    windows = {index: window for index, window in enumerate(data["windows"], start=1)}
    runs = {
        row["window"]: row for row in data["results"]
        if row.get("record_type") == "WINDOW" and row.get("state") == "completed"
    }
    if not runs.keys() <= windows.keys():
        raise ValueError("Completed window is outside the approved checkpoint")
    return {key: data["pin"][key] for key in _PIN_FIELDS}, windows, runs


def _anchor(span):
    return tuple(span[key] for key in _ANCHOR_FIELDS)


def _inside(span, selection):
    return any(
        _anchor(span) == _anchor(target) and target["start"] <= span["start"] < span["end"] <= target["end"]
        for target in selection
    )


def _collect(base, pin, selection, checkpoint):
    run_id = checkpoint["id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", run_id):
        return {"error": "Invalid extraction run ID"}
    try:
        receipt = _get(base, "extraction/runs/" + quote(run_id, safe=""))
        if receipt["extraction_run_id"] != run_id or receipt["state"] != "completed":
            return {"error": "The live run has no completed receipt"}
        expected = receipt["candidates"]
        if not isinstance(expected, int) or expected < 0 or expected > _LIMIT:
            return {"error": "Receipt count exceeds the candidate-list scope or is unavailable"}
        if any(not isinstance(receipt[key], int) or receipt[key] < 0 for key in ("model_calls", "reused")):
            return {"error": "Receipt model call or reuse counts are invalid"}
        for key in ("candidates", "model_calls", "reused"):
            if key in checkpoint and checkpoint[key] != receipt[key]:
                return {"error": f"Checkpoint and live receipt disagree on {key}"}
        rows = _get(base, "review/candidates", extraction_run_id=run_id, limit=_LIMIT)["items"]
        if len(rows) != expected or len({row["id"] for row in rows}) != expected:
            return {"error": "Candidate count or unique IDs differ from the completed receipt"}
        for row in rows:
            citation = row["citation"]
            if row["extraction_run_id"] != run_id or any(citation.get(k) != pin[k] for k in _PIN_FIELDS):
                return {"error": "A candidate differs from the approved run or original pin"}
            spans = citation["spans"]
            if (citation["chunk_id"] != selection["chunk_id"] or not spans or
                    not all(_inside(span, selection["spans"]) for span in spans)):
                return {"error": "A candidate lies outside the approved chunk or selected turn spans"}
        fields = ("id", "status", "candidate_type", "form", "pass_number", "occurrence_year", "exact_text", "citation")
        return {
            "run_id": run_id, "captured_at": datetime.now(UTC).isoformat(),
            "receipt": {field: receipt.get(field) for field in (
                "candidates", "model_calls", "additions", "reused", "omissions", "passes", "mode_id",
                "settings_revision",
            )},
            "rows": [{field: row.get(field) for field in fields} for row in rows],
        }
    except HTTPError as error:
        return {"error": f"Workbench read returned HTTP {error.code}"}
    except (URLError, TimeoutError):
        return {"error": "Workbench read timed out or was unreachable"}
    except (KeyError, TypeError, ValueError):
        return {"error": "Workbench returned an unexpected response shape"}


def _coverage(spans):
    grouped = {}
    for span in spans:
        grouped.setdefault(_anchor(span), []).append((span["start"], span["end"]))
    size = 0
    for intervals in grouped.values():
        end = 0
        for start, stop in sorted(intervals):
            size += max(0, stop - max(start, end))
            end = max(end, stop)
    return size


def _spans(row):
    return tuple(sorted((*_anchor(span), span["start"], span["end"]) for span in row["citation"]["spans"]))


def _groups(rows):
    groups = {}
    for row in rows:
        form = row["form"] or f"Unspecified form ({row['candidate_type']})"
        groups.setdefault((_spans(row), form), []).append(row)
    return groups


def _overlap(left, right):
    return any(a[:-2] == b[:-2] and a[-2] < b[-1] and b[-2] < a[-1] for a in left for b in right)


def _relation(key, other, available):
    spans, _ = key
    if not available:
        return "Other run unavailable"
    if key in other:
        return "Exact span and form"
    if any(spans == candidate for candidate, _ in other):
        return "Exact span, different form"
    if any(_overlap(spans, candidate) for candidate, _ in other):
        return "Overlap only"
    return "No overlapping candidate"


def _link(base, label, **params):
    href = escape(f"{base}/workspace?{urlencode(params)}", quote=True)
    return f'<a href="{href}" target="_blank" rel="noopener noreferrer">{escape(label)}</a>'


def _report_run(base, name, capture, selection):
    if "rows" not in capture:
        checkpoint = capture.get("checkpoint")
        summary = ""
        if checkpoint:
            stats = [
                f"{checkpoint[key]} {label}"
                for key, label in (
                    ("candidates", "candidates"), ("model_calls", "model calls"), ("reused", "reused"),
                    ("sentiment_outputs", "sentiment outputs"), ("sentiment_issues", "sentiment issues"),
                    ("semantic_outputs", "semantic outputs"),
                )
                if isinstance(checkpoint.get(key), int)
            ]
            if isinstance(checkpoint.get("omissions"), list):
                stats.append(f"{len(checkpoint['omissions'])} receipt omissions")
            if stats:
                summary = (
                    '<p class="note">Checkpoint receipt, awaiting live verification · '
                    + escape(" · ".join(stats)) + "</p>"
                )
            if checkpoint.get("id"):
                summary += '<p>' + _link(
                    base, "Draft Graph for checkpoint run", view="graph", chat_extraction=checkpoint["id"]
                ) + "</p>"
        return f"<p><strong>{name}</strong> · Unavailable. {escape(capture['error'])}.</p>{summary}"
    receipt = capture["receipt"]
    rows = capture["rows"]
    coverage = _coverage(span for row in rows for span in row["citation"]["spans"])
    turns = len({_anchor(span)[:2] for row in rows for span in row["citation"]["spans"]})
    link = _link(base, "Draft Graph", view="graph", chat_extraction=capture["run_id"])
    active = receipt.get("passes") or []
    issues = sum(len(p.get("issues", [])) for p in active)
    passes = ", ".join(
        f"{p.get('id', p.get('kind', 'pass'))}: {p.get('outputs', 0)} outputs, "
        f"{p.get('calls', 0)} calls, {len(p.get('issues', []))} issues" for p in active
    )
    selected = _coverage(selection["spans"])
    return (
        f'<p><strong>{name}</strong> · {len(rows)} candidates across {turns} cited turns, '
        f'{coverage:,}/{selected:,} selected characters cited · {receipt["model_calls"]} model calls · '
        f'{issues} pass issues · {len(receipt.get("omissions") or [])} receipt omissions · '
        f'{receipt["reused"]} reused · {link}</p>'
        f'<p class="note">{escape(str(receipt.get("mode_id") or "Mode not reported"))} · '
        f'settings rev {escape(str(receipt.get("settings_revision") or "unknown"))} · '
        f'captured {escape(capture["captured_at"])}{(" · " + escape(passes)) if passes else ""}</p>'
    )


def _candidate_table(base, baseline, additional):
    left = _groups(baseline.get("rows", []))
    right = _groups(additional.get("rows", [])) if additional is not None else {}
    items = []
    for key in sorted(left.keys() | right.keys()):
        spans, form = key
        left_rows, right_rows = left.get(key, []), right.get(key, [])
        if additional is None:
            relation = "Baseline"
        elif left_rows:
            relation = _relation(key, right, "rows" in additional)
        else:
            relation = _relation(key, left, "rows" in baseline)
        entries = left_rows + right_rows
        words = entries[0]["exact_text"] or ""
        position = ", ".join(f"{start}–{end}" for _, _, _, start, end in spans)
        cell = []
        for rows in (left_rows, right_rows) if additional is not None else (left_rows,):
            targets = []
            for row in rows:
                label = "Review"
                if row["occurrence_year"]:
                    label += f" · year {row['occurrence_year']}"
                targets.append(
                    _link(base, label, view="claims", chat_review=row["id"], tl_kind="claim", tl_axis="said") +
                    f' <span class="status">{escape(row["status"] or "")}</span>'
                )
            cell.append(f"<td>{'<br>'.join(targets) or '—'}</td>")
        items.append(
            f'<tr data-result="{escape(relation, quote=True)}"><td>{escape(relation)}</td>'
            f'<td>{escape(form)}</td><td><blockquote>{escape(words)}</blockquote>'
            f'<span class="note">Source offsets {escape(position)}</span></td>{"".join(cell)}</tr>'
        )
    if not items:
        return ""
    extra = "<th>Additional</th>" if additional is not None else ""
    return (
        '<table><thead><tr><th>Match</th><th>Form</th><th>Exact excerpt</th><th>Baseline</th>'
        f'{extra}</tr></thead><tbody>{"".join(items)}</tbody></table>'
    )


def _html(base, pin, windows, baseline, additional):
    sections = []
    for number, selection in windows.items():
        left = baseline[number]
        right = additional.get(number) if additional is not None else None
        verified = "rows" in left
        status = "Verified" if verified else "Unavailable"
        if verified and not left["rows"]:
            status = "Uncovered"
        sections.append(
            f'<section data-window="{number}" data-state="{status}"><h2>Window {number} '
            f'<small>{status} · {len({_anchor(s)[:2] for s in selection["spans"]})} selected turns</small></h2>'
            f'{_report_run(base, "Baseline", left, selection)}'
            f'{_report_run(base, "Additional", right, selection) if right is not None else ""}'
            f'{_candidate_table(base, left, right)}</section>'
        )
    captured = sum("rows" in run for run in baseline.values())
    summary = f"{captured}/{len(windows)} windows verified"
    if captured:
        summary += f" · {sum(len(run.get('rows', [])) for run in baseline.values())} verified baseline candidates"
    else:
        summary += " · Live candidate counts unavailable"
    provisional = [
        run["checkpoint"]["candidates"] for run in baseline.values()
        if isinstance(run.get("checkpoint", {}).get("candidates"), int)
    ]
    if provisional:
        summary += (
            f" · {len(provisional)} checkpoint windows awaiting verification "
            f"({sum(provisional)} reported candidates)"
        )
    if additional is not None:
        added_runs = sum("rows" in run for run in additional.values())
        added_rows = sum(len(run.get("rows", [])) for run in additional.values())
        summary += f" · {added_runs} additional windows verified · {added_rows} additional candidates"
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        '<meta name="referrer" content="no-referrer"><title>Chat extraction comparison</title>'
        '<style>body{max-width:1200px;margin:32px auto;padding:0 24px;font:15px/1.55 system-ui;color:#182337;background:#f7f9fc}'
        'section,header{background:#fff;border:1px solid #dce2eb;border-radius:9px;padding:16px;margin:18px 0}'
        'h1,h2,p{margin:5px 0 12px}small,.note,.status{color:#4a5870;font-size:.85em}a{color:#0c53a7}'
        'table{border-collapse:collapse;width:100%;margin-top:16px}td,th{padding:8px;border-bottom:1px solid #dce2eb;'
        'text-align:left;vertical-align:top}blockquote{margin:0;white-space:pre-wrap;overflow-wrap:anywhere}'
        'td:nth-child(3){width:48%}label{display:inline-block;margin:6px 14px 6px 0}input,select{font:inherit}'
        '</style><header><h1>Chat extraction comparison</h1>'
        f'<p><strong>{summary}</strong></p><p class="note">Original version {escape(pin["version_id"])}</p>'
        '<p>Verified rows match the live run count, original pin, and approved turn offsets. '
        'Unavailable windows lack a verified completed readback. Uncovered windows completed and returned zero candidates. '
        'Overlap is a source-position comparison. Use Review to reopen the original and assess the reading.</p>'
        '<label>Window status <select id="state"><option value="">All statuses</option>'
        '<option>Verified</option><option>Uncovered</option><option>Unavailable</option></select></label>'
        '<label>Candidate match <select id="match"><option value="">All matches</option><option>Exact span and form</option>'
        '<option>Exact span, different form</option><option>Overlap only</option><option>No overlapping candidate</option>'
        '<option>Other run unavailable</option></select></label><label>Find text <input id="search" type="search"></label>'
        '</header>' + "".join(sections) +
        '<script>const controls = ["state", "match", "search"].map(id => document.getElementById(id));'
        'function filter() { const [state, match, search] = controls.map(el => el.value);'
        'const term = search.trim().toLowerCase();document.querySelectorAll("section").forEach(section => {'
        'const rows = Array.from(section.querySelectorAll("tr[data-result]"));'
        'rows.forEach(row => {row.hidden = (match && row.dataset.result !== match) ||'
        '(term && !row.textContent.toLowerCase().includes(term));});'
        'section.hidden = (state && section.dataset.state !== state) ||'
        '(match && !rows.some(row => !row.hidden)) || (term && !rows.some(row => !row.hidden) &&'
        '!section.querySelector("h2").textContent.toLowerCase().includes(term));'
        '}); } controls.forEach(control => control.addEventListener("input", filter));</script></html>'
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--additional", type=Path)
    parser.add_argument("--checkpoint-only", action="store_true", help="Reuse the snapshot and show provisional checkpoint receipts without network reads")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    url = urlsplit(base)
    if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None or url.query or url.fragment:
        parser.error("Supply a Workbench base URL without user info, query or fragment")
    out = args.out.resolve()
    if any((folder / ".git").exists() for folder in out.parents):
        parser.error("Save the private report and snapshot outside a Git checkout")
    snapshot_path = out.with_suffix(".snapshot.json")
    pin, windows, completed = _checkpoint(_read(args.manifest))
    source = {"pin": pin, "windows": list(windows.values()), "base_url": base}
    saved = _read(snapshot_path) if snapshot_path.exists() else {"source": source, "baseline": {}}
    if saved["source"] != source:
        parser.error("The existing snapshot is scoped to another approved source or Workbench")
    frozen = saved["baseline"]
    checked = {int(number): row for number, row in frozen.items()}
    if any(number in completed and completed[number]["id"] != row["run_id"] for number, row in checked.items()):
        parser.error("A frozen baseline run was replaced in the checkpoint. Use --additional or another report path.")
    baseline = {i: {"error": "No completed checkpoint entry"} for i in windows}
    baseline.update({
        i: {"error": "Live verification was deferred", "checkpoint": row} for i, row in completed.items()
    })
    baseline.update(checked)
    additional = None
    incoming = {}
    if args.additional:
        data = _read(args.additional)
        if "results" in data:
            other_pin, other_windows, incoming = _checkpoint(data)
            if pin != other_pin or any(windows.get(i) != other_windows[i] for i in incoming):
                parser.error("The additional checkpoint does not use the same selected source windows")
        else:
            incoming = {int(number): {"id": run} for number, run in data.items()}
        if not incoming.keys() <= windows.keys():
            parser.error("An additional run references a window outside the baseline selection")
        additional = {i: {"error": "No additional run supplied"} for i in windows}
    if args.checkpoint_only and additional is not None:
        additional.update({
            i: {"error": "Live verification was deferred", "checkpoint": row} for i, row in incoming.items()
        })
    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = {
            **{("baseline", i): pool.submit(_collect, base, pin, windows[i], row)
               for i, row in completed.items() if i not in checked and not args.checkpoint_only},
            **{("additional", i): pool.submit(_collect, base, pin, windows[i], row)
               for i, row in incoming.items() if not args.checkpoint_only},
        }
        for (side, number), request in requests.items():
            capture = request.result()
            if side == "baseline":
                baseline[number] = capture if "rows" in capture else {**capture, "checkpoint": completed[number]}
                if "rows" in capture:
                    frozen[str(number)] = capture
            else:
                additional[number] = capture if "rows" in capture else {**capture, "checkpoint": incoming[number]}
    _write(snapshot_path, json.dumps(saved, ensure_ascii=False, indent=2) + "\n")
    _write(out, _html(base, pin, windows, baseline, additional))
    print(f"Verified {len(frozen)}/{len(windows)} baseline windows; wrote private report and snapshot.")


if __name__ == "__main__":
    main()
