"""Execute one pinned owner-defined pass. Return references, not source text, to Temporal."""
from __future__ import annotations

import json
import time

from server.analysis import chat_semantic as semantic
from server.core import llm
from server.core.chat_pass_config import ChatPass, render_prompt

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


def _chat(config, step, system, prompt, data, timeout):
    answer = llm.chat(
        config["model"],
        [{"role": "system", "content": system},
         {"role": "user", "content": prompt + "\n" + _format(step.kind) + "\n" +
          json.dumps(data, ensure_ascii=False)}],
        route=config["provider"], timeout=timeout, **step.parameters,
    ).strip()
    if answer.startswith(("```json\n", "```\n")) and answer.endswith("```"):
        answer = answer.split("\n", 1)[1][:-3]
    obj = json.loads(answer)
    if not isinstance(obj, dict) or not isinstance(obj.get("proposals"), list):
        raise ValueError("Invalid response")
    return obj["proposals"]


def _decisions(config, step, system, prompt, data, timeout):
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


def run_step(params, opened, pin):
    settings = params["settings"]
    result = params.get("read_chat_units") or {
        "pin": pin, "units": [], "semantic": {"metadata": [], "sentiment": [], "passes": [],
                                            "calls": 0, "issues": []},
    }
    state = result["semantic"]
    steps = settings["passes"]
    index = len(state["passes"])
    if result["pin"] != pin or index >= len(steps) or params["pass_id"] != steps[index]["id"]:
        raise ValueError("Source or pass order changed")
    step = ChatPass.model_validate(steps[index])
    config = settings["tasks"][step.task]
    detail = {"id": step.id, "kind": step.kind, "task": step.task, **config,
              "outputs": 0, "calls": 0, "issues": []}
    issues = detail["issues"]
    system = render_prompt(step.system, step.variables)
    prompt = render_prompt(step.prompt, step.variables)
    lineage = {"pass_id": step.id, "pass_number": index + 1, "model": config["model"]}
    deadline = time.monotonic() + step.timeout_seconds

    def ask(data):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            issues.append("Pass timeout before batch")
            return []
        detail["calls"] += 1
        try:
            invoke = _decisions if config["provider"] == "openrouter_decisions" else _chat
            return invoke(config, step, system, prompt, data, remaining)
        except llm.LLMError:
            issues.append("Provider request failed")
        except (TypeError, ValueError, KeyError, AttributeError):
            issues.append("Malformed model response")
        return []

    if step.kind in {"sentiment", "extraction"}:
        if step.kind == "extraction" and not any(p["kind"] == "extraction" for p in state["passes"]):
            from server.analysis.chat_passes import first_read
            result["units"] = first_read(opened["pieces"])
        batches, limited = semantic._batches(opened["pieces"])
        if limited:
            issues.append("Selection exceeded batch limit")
        for batch in batches:
            context = semantic._context(opened, batch)
            rows = {r["id"]: r for r in batch + context}
            proposals = ask({"primary": batch, "context": context})
            if len(proposals) > semantic.MAX_ROWS:
                issues.append("Proposal limit reached")
            for item in proposals[:semantic.MAX_ROWS]:
                if step.kind == "sentiment":
                    value = _sentiment(item, rows)
                    invalid = not value
                else:
                    value, invalid = semantic._proposal(item, rows)
                if invalid or not value:
                    issues.append("Ambiguous or invalid source reference")
                if not value:
                    continue
                value.update(lineage)
                target = state["sentiment" if step.kind == "sentiment" else "metadata"]
                if value not in target:
                    target.append(value)
                    detail["outputs"] += 1
                if step.kind == "extraction" and value["unit"] not in result["units"]:
                    result["units"].append(value["unit"])
        if not detail["outputs"]:
            issues.append("No validated readings returned")
    else:
        readings = state["metadata"]
        if not readings:
            issues.append("No model readings available to check")
        for start in range(0, len(readings), semantic.MAX_CHECKED):
            group = readings[start:start + semantic.MAX_CHECKED]
            samples = _checks(opened, group, step.kind)
            answers = ask({"checks": samples})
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
