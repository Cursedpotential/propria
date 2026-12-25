"""Execute one pinned owner-defined pass. Return references, not source text, to Temporal."""
from __future__ import annotations

import json
import time
from typing import Any

from server.analysis import chat_semantic as semantic
from server.core import llm
from server.core.chat_pass_config import pass_from_snapshot, render_pass_runtime
from server.analysis import chat_windows

# Wire formats and controlled vocabularies are part of the stored data contract.
_SENTIMENTS = {"positive", "negative", "mixed", "neutral", "unclear", "unexpressed", "unknown"}
_INTENSITIES = {"low", "moderate", "high", "unknown"}
_JUDGMENTS = {"agree", "disagree", "uncertain"}


def _format(kind):
    if kind == "sentiment":
        return ('{"proposals":[{"row":"primary row id","cue":"literal source substring",'
                '"target":"optional literal substring","label":' + str(sorted(_SENTIMENTS)) +
                ',"intensity":' + str(sorted(_INTENSITIES)) + '}]} Choose one value per field.')
    if kind == "extraction":
        return semantic.extraction_schema()
    return '{"proposals":[{"id":integer,"status":"agree" or "disagree" or "uncertain"}]}'


def _chat(config, step, system, prompt, data, timeout, detail):
    answer = llm.chat(
        config["model"],
        [{"role": "system", "content": system},
         {"role": "user", "content": prompt + "\n" + _format(step.kind) + "\n" +
          json.dumps(data, ensure_ascii=False)}],
        route=config["provider"], timeout=timeout, **step.parameters,
    ).strip()
    if answer.startswith(("```json\n", "```\n")) and answer.endswith("```"):
        answer = answer.split("\n", 1)[1][:-3]
    try:
        obj = json.loads(answer)
    except ValueError:
        detail["malformed"] += 1
        if not detail["repair_json"]:
            raise
        from server.tools.repair.json_repair_text import repair_json_text
        obj, changes, _ = repair_json_text(answer)
        detail["repairs"] += len(changes)
        detail["repaired_batches"] += 1
    if not isinstance(obj, dict) or not isinstance(obj.get("proposals"), list):
        raise ValueError("Invalid response")
    return obj["proposals"]


def _decisions(config, step, system, prompt, data, timeout, detail):
    from server.core.openrouter_decisions import request_decisions

    if step.kind not in {"classification", "attribution"} or step.parameters:
        raise ValueError("Invalid decision pass")
    questions = {
        f"q{x['id']}": {
            "type": "choice",
            "instructions": f"{system}\n{prompt}\nEvaluate only item {x['id']}.",
            "criteria": {"agree": "Supported by source wording", "disagree": "Contradicted by wording",
                         "uncertain": "Missing, unclear or ambiguous"},
        } for x in data["checks"]
    }
    result = request_decisions(config["model"], json.dumps(data, ensure_ascii=False), questions, timeout)
    return [{"id": x["id"], "status": result["answers"][f"q{x['id']}"]["choice"]} for x in data["checks"]]


def _sentiment(value, rows):
    if not isinstance(value, dict) or not isinstance(value.get("row"), str):
        return None
    row = rows.get(value["row"])
    if not row or row["kind"] != "primary" or row["role"] not in semantic.HUMAN_ROLES:
        return None
    interval = semantic._interval(row, value.get("cue"), value.get("start"))
    target = semantic._interval(row, value.get("target")) if value.get("target") else None
    if not interval or (value.get("target") and not target):
        return None
    return {"source": [row["index"], *interval], "target_ref": [row["index"], *target] if target else None,
            "label": semantic._choice(value.get("label"), _SENTIMENTS, "unknown"),
            "intensity": semantic._choice(value.get("intensity"), _INTENSITIES, "unknown")}


def _checks(opened, readings, kind):
    samples = []
    for i, reading in enumerate(readings):
        idx, left, right, _ = reading["unit"]
        text = opened["pieces"][idx]["text"]
        sample = {"id": i, "quote": text[left:right], "context": text[max(0, left-240):right+240]}
        if kind == "classification":
            sample["form"] = reading["form"]
        else:
            sample["attribution"] = {role: semantic._reference_text(reading[role], opened)[:240]
                                     for role in ("reporter", "speaker", "subject", "recipient")}
        samples.append(sample)
    return samples


def run_step(params, opened, pin, *, allowed_ranges=None):
    settings = params["settings"]
    result = params.get("read_chat_units") or {
        "pin": pin, "units": [], "semantic": {"metadata": [], "sentiment": [], "passes": [],
                                            "calls": 0, "issues": [], "failed_spans": [], "limited_spans": []},
    }
    state = result["semantic"]
    state.setdefault("failed_spans", [])
    state.setdefault("limited_spans", [])
    steps = settings["passes"]
    index = len(state["passes"])
    if result["pin"] != pin or index >= len(steps) or params["pass_id"] != steps[index]["id"]:
        raise ValueError("Source or pass order changed")
    snapshot = steps[index]
    step = pass_from_snapshot(snapshot)
    legacy = "prompt_hash" not in snapshot
    baseline = settings.get("baseline", {})
    state["baseline_issues"] = baseline.get("issues", [])
    config = settings["tasks"][step.task]
    detail: dict[str, Any] = {"id": step.id, "kind": step.kind, "task": step.task, **config,
                              "outputs": 0, "calls": 0, "issues": []}
    issues = detail["issues"]
    detail.update(prompt_ref=snapshot.get("prompt_ref"), prompt_hash=snapshot.get("prompt_hash"),
                  resolution=step.window.resolution, repair_json=step.repair_json and not legacy,
                  malformed=0, repairs=0, repaired_batches=0, invalid_references=0,
                  recovered=0, windows=[], skipped=0, limited=False, failed_batches=0)
    originals = {tuple(item["unit"]) for item in baseline.get("readings", []) + state["metadata"]}
    lineage = {"pass_id": step.id, "pass_number": index + 1, "model": config["model"]}
    deadline = time.monotonic() + step.timeout_seconds

    def ask(data, position=0, total=1, prior=(), gaps=()):
        runtime = chat_windows.runtime(step, data, opened, position, total, _format(step.kind), prior, gaps)
        effective = render_pass_runtime(snapshot, runtime)
        system, prompt = effective["system"], effective["prompt"]
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            issues.append("Pass timeout before batch")
            return None
        detail["calls"] += 1
        try:
            invoke = _decisions if config["provider"] == "openrouter_decisions" else _chat
            return invoke(config, step, system, prompt, data, remaining, detail)
        except llm.LLMError:
            issues.append("Provider request failed")
        except (TypeError, ValueError, KeyError, AttributeError):
            issues.append("Unrecoverable or invalid response format")
        return None

    if step.kind in {"sentiment", "extraction"}:
        if step.kind == "extraction" and not any(p["kind"] == "extraction" for p in state["passes"]):
            from server.analysis.chat_passes import first_read
            result["units"] = first_read(opened["pieces"], allowed_ranges=allowed_ranges)
        if legacy:
            rows_in, limited = semantic._batches(opened["pieces"], allowed_ranges=allowed_ranges)
            batches: list[Any] = [(b, [], [], []) for b in rows_in]
        else:
            batches, limited, detail["skipped"] = chat_windows.plan(
                opened, step, state, baseline.get("readings", []), allowed_ranges=allowed_ranges)
        if limited:
            issues.append("Selection exceeded batch limit")
            detail["limited"] = True
            last_piece = max((r["index"] for b, *_ in batches for r in b), default=-1)
            for p_idx, p in enumerate(opened["pieces"]):
                if p["role"] in semantic.HUMAN_ROLES and p["text"].strip() and p_idx > last_piece:
                    state["limited_spans"].append([p_idx, 0, len(p["text"])])
        for position, (batch, prior, gaps, triggers) in enumerate(batches):
            context = semantic._context(opened, batch) if legacy else chat_windows.context_for(opened, batch, step.window)
            rows = {r["id"]: r for r in batch + context}
            data = {"primary": batch, "context": context}
            if not legacy:
                for row in batch:
                    piece = opened["pieces"][row["index"]]
                    row["said_at"] = (piece.get("time") or {}).get("said_at")
                if "detected_entities" in snapshot.get("runtime_variables", []):
                    from server.analysis.chat_nlp import chat_nlp
                    for row in batch:
                        row["mentions"] = [{"label": ent.label_, "text": ent.text} for ent in chat_nlp(row["text"]).ents]
            if step.include_prior:
                data["prior"] = prior
            targets = [[r["index"], r["start"], r["start"] + len(r["text"])] for r in batch]
            trace = {"targets": targets, "triggers": triggers, "gaps": gaps, "accepted": 0, "status": "completed"}
            detail["windows"].append(trace)
            proposals = ask(data, position, len(batches), prior, gaps)
            if proposals is None:
                trace["status"] = "failed"
                detail["failed_batches"] += 1
                state["failed_spans"].extend(targets)
                continue
            if len(proposals) > semantic.MAX_ROWS:
                issues.append("Proposal limit reached")
                detail["limited"] = True
                state["limited_spans"].extend(targets)
            for item in proposals[:semantic.MAX_ROWS]:
                if step.kind == "sentiment":
                    value = _sentiment(item, rows)
                    invalid = not value
                else:
                    value, invalid = semantic._proposal(item, rows)
                if invalid or not value:
                    detail["invalid_references"] += 1
                    issues.append("Ambiguous or invalid source reference")
                if not value:
                    continue
                trace["accepted"] += 1
                value.update(lineage)
                target = state["sentiment" if step.kind == "sentiment" else "metadata"]
                if value not in target:
                    if step.kind == "extraction" and tuple(value["unit"]) not in originals:
                        detail["recovered"] += 1
                        originals.add(tuple(value["unit"]))
                    target.append(value)
                    detail["outputs"] += 1
                if step.kind == "extraction" and value["unit"] not in result["units"]:
                    result["units"].append(value["unit"])
        if batches and not detail["outputs"]:
            issues.append("No validated readings returned")
    else:
        readings = state["metadata"]
        if step.when:
            eligible, _, _ = chat_windows.plan(
                opened, step, state, baseline.get("readings", []), allowed_ranges=allowed_ranges)
            readings = [r for r in readings if any(
                row["index"] == r["unit"][0] and row["start"] < r["unit"][2]
                and row["start"] + len(row["text"]) > r["unit"][1]
                for batch, *_ in eligible for row in batch)]
            detail["skipped"] = len(state["metadata"]) - len(readings)
        if not readings and not step.when:
            issues.append("No model readings available to check")
        for start in range(0, len(readings), semantic.MAX_CHECKED):
            group = readings[start:start + semantic.MAX_CHECKED]
            samples = _checks(opened, group, step.kind)
            answers = ask({"checks": samples}, start // semantic.MAX_CHECKED, (len(readings) + semantic.MAX_CHECKED - 1) // semantic.MAX_CHECKED)
            if answers is None:
                detail["failed_batches"] += 1
                for r in group:
                    state["failed_spans"].append(list(r["unit"][:3]))
                continue
            seen = set()
            for answer in answers:
                i = answer.get("id") if isinstance(answer, dict) else None
                status = answer.get("status") if isinstance(answer, dict) else None
                if (type(i) is not int or i not in range(len(group)) or i in seen or
                        not isinstance(status, str) or status not in _JUDGMENTS):
                    issues.append("Invalid check result")
                    continue
                seen.add(i)
                group[i].setdefault("checks", []).append({**lineage, "kind": step.kind, "status": status})
                group[i][step.kind + "_check"] = status
                detail["outputs"] += 1
            if len(seen) != len(group):
                issues.append("Incomplete checks")
                detail["limited"] = True
                for pos, r in enumerate(group):
                    if pos not in seen:
                        state["limited_spans"].append(list(r["unit"][:3]))
    detail["issues"] = sorted(set(issues))
    state["issues"].extend(f"{step.id}: {issue}" for issue in detail["issues"])
    state["calls"] += detail["calls"]
    state["passes"].append(detail)
    return result


def sentiments_for_piece(state, opened, index):
    piece = opened["pieces"][index]
    for item in state.get("sentiment", []):
        source = item["source"]
        if source[0] != index:
            continue
        yield {"model": item["model"], "pass_id": item["pass_id"], "turn_id": piece["turn_id"],
               "label": item["label"], "intensity": item["intensity"],
               "cue": semantic._reference_text(source, opened),
               "target": semantic._reference_text(item["target_ref"], opened) if item.get("target_ref") else None,
               "start": piece["turn_start"] + source[1], "end": piece["turn_start"] + source[2]}
