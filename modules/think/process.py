"""Versioned transitions for the reasoning artifacts Think owns."""

from copy import deepcopy


VERSION = 1
KINDS = ("thought", "branch", "action", "observation", "critique", "revision", "merge", "conclusion")
SUBTASK_STATUSES = ("open", "done", "cancelled")

# Strict 4-category taxonomy: structures, thinking modes, techniques and the
# execution/orchestration controls. Structures compose with the orthogonal
# layers (ReAct, sequential orchestration); nothing here mutates visual layout.
THINKING_MODES = ("systems", "second_order", "first_principles", "critical", "lateral", "divergent",
                  "convergent", "causal", "counterfactual", "analogical", "abductive", "deductive",
                  "inductive", "reflective")
TECHNIQUES = ("pre_mortem", "thought_experiment", "hypothesis_testing", "devils_advocate",
              "five_whys", "scenario_analysis", "assumption_testing", "decision_matrix")
DEPTHS = ("adaptive", "micro", "focused", "full")


def _categories(values):
    """Return thinking modes and techniques filtered to the strict vocabularies.

    Unknown values are dropped silently so older runs keep loading cleanly.
    """
    modes = [item for item in (values.get("thinking_modes") or []) if item in THINKING_MODES]
    techniques = [item for item in (values.get("techniques") or []) if item in TECHNIQUES]
    return modes, techniques


def _normalize_subtasks(items):
    """Return an ordered, revisable list of subtask items.

    Each item: id, title, status, dependencies, revision, verification.
    Missing ids are derived from position so the list stays addressable.
    """
    if not items:
        return []
    normalized = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        key = item.get("id") or f"subtask-{index}"
        status = item.get("status", "open")
        if status not in SUBTASK_STATUSES:
            status = "open"
        normalized.append({
            "id": str(key),
            "title": str(item.get("title", "")),
            "status": status,
            "dependencies": [str(dep) for dep in (item.get("dependencies") or [])],
            "revision": int(item.get("revision") or 0),
            "verification": str(item.get("verification", "")),
        })
    return normalized


def default_policy(scope):
    return {
        "id": "karpathy-guidelines",
        "version": 1,
        "scope": scope,
        "outcome": "defaulted",
        "checks": ["surface assumptions", "prefer the simplest sufficient approach",
                   "keep changes scoped", "identify observable verification"],
    }


def estimate(values, previous, sequence):
    planned = values.get("estimated_steps")
    if planned is not None and (type(planned) is not int or planned < 1):
        raise ValueError("estimated_steps must be a positive integer")
    return max(sequence, planned if planned is not None else previous)


# A decision is a comparison of alternatives, not a property of every graph.
# Each option has one current tip. Prior evaluations stay in the graph.
FOLLOW_UP = {
    "branch": "action", "revision": "action", "action": "observation",
    "observation": "critique", "critique": "revision",
}
GUIDE = {
    "branch": "Add a distinct way to solve the question, its immediate effect, downstream cost and falsifier.",
    "action": "Choose a check that could change this option. Perform it before recording the outcome.",
    "observation": "Report the actual result with evidence IDs or a source. Label simulations hypothetical.",
    "critique": "Change one assumption. Describe the downstream effect, what stays fixed and whether the option survives.",
    "revision": "Revise the affected option and retest it. Keep earlier results available.",
    "merge": "Compare all reviewed options on the original criteria, including interactions and open risks.",
    "conclusion": "Choose or defer. Explain the tradeoff, what would reverse the decision and the next action.",
}


def decision_choices(decision):
    options = decision["options"]
    if decision.get("comparison"):
        return ["conclusion", "revision", "branch"]
    if len(options) < 2:
        return ["branch"]
    if all(item["stage"] == "critique" for item in options):
        return ["merge", "revision", "branch"]
    return list(dict.fromkeys([FOLLOW_UP[item["stage"]] for item in options
                               if item["stage"] != "critique"] + ["revision", "branch"]))


def decide(decision, kind, values, node, parents):
    options = decision["options"]
    if kind == "branch":
        if parents != [decision["root"]]:
            raise ValueError("branch from the original decision root")
        title = values["title"].strip()
        if any(item["title"].casefold() == title.casefold() for item in options):
            raise ValueError("give each alternative a distinct title")
        options.append(dict(title=title, branch=node, tip=node, stage=kind))
        decision.pop("comparison", None)
    elif kind == "merge":
        if set(parents) != {item["tip"] for item in options}:
            raise ValueError("merge every current option critique together")
        decision["comparison"] = node
    elif kind == "conclusion":
        if parents != [decision["comparison"]]:
            raise ValueError("conclude from the current comparison")
        decision["result"] = node
    else:
        option = next((item for item in options if parents == [item["tip"]]), None)
        if not option or (kind != "revision" and FOLLOW_UP[option["stage"]] != kind):
            raise ValueError("use one current option tip and its next step, or revise that tip")
        if kind == "observation" and not (values.get("evidence") or (values.get("source") or "").strip()):
            raise ValueError("attach evidence or identify the source, including a named hypothetical if simulated")
        if kind == "revision":
            decision.pop("comparison", None)
        option.update(tip=node, stage=kind)
    for item in options:
        item["next"] = FOLLOW_UP[item["stage"]]


def _topology(state):
    # `structure` is the semantic topology (chain, sequential, tree, forest, dag,
    # network). `mode` is kept for backward compatibility with existing 3.1.1 runs.
    topology = state.get("structure") or state["mode"]
    aliases = {
        "sequential-thinking": "sequential",
        "tree-of-thoughts": "tree",
    }
    return aliases.get(topology, topology)


def allowed(state):
    if state["stage"] == "complete":
        return []
    if "decision" in state:
        return decision_choices(state["decision"])
    topology = _topology(state)
    if topology == "react":
        if state.get("pending_action"):
            return ["observation"]
        next_kinds = ["thought", "branch", "critique", "revision", "action"]
        return next_kinds + (["conclusion"] if state.get("observed") else [])
    if topology == "tree":
        if not state["frontier"]:
            return ["branch"]
        if state["stage"] == "planning":
            return ["thought", "branch"]
        next_kinds = ["thought", "branch", "critique", "revision"]
        return next_kinds + (["conclusion"] if set(state["frontier"]) & state["assessments"].keys() else [])
    if topology == "sequential":
        # Dual-role sequential: standalone structure plus orchestration. When
        # sequential_orchestration is active the run shares a single tips state
        # and never spawns duplicate runs.
        return [kind for kind in KINDS if kind != "merge"]
    # chain, forest, dag and network share graph semantics. network explicitly
    # allows many-to-many links and cycles; no cycle ban is applied here.
    return list(KINDS)


def start(mode, root, values):
    state = dict(version=VERSION, mode=mode, stage="planning", sequence=1, frontier=[root],
                 policy=default_policy("run"))
    # Orthogonal layers, independent of the reasoning structure/mode. ReAct is a
    # standing loop (default ON), not a mutually exclusive structure.
    state["structure"] = values.get("structure") or mode
    state["react_enabled"] = bool(values.get("react_enabled", True))
    state["sequential_orchestration"] = bool(values.get("sequential_orchestration", True))
    state["thinking_modes"], state["techniques"] = _categories(values)
    depth = values.get("depth") or "micro"
    if depth not in DEPTHS:
        depth = "micro"
    state["depth"] = depth
    state["manual_lock"] = bool(values.get("manual_lock", False))
    # Legacy read-only compatibility: saved runs with structure "react" keep
    # ReAct semantics and their orthogonality flag is forced on.
    if state["structure"] == "react":
        state["react_enabled"] = True
    # Objective anchoring: the task outcome is tracked separately from graph
    # completion. Completing a graph must not auto-mark the task complete.
    state["objective"] = values.get("objective", "") or ""
    state["deliverable"] = values.get("deliverable", "") or ""
    state["constraints"] = list(values.get("constraints") or [])
    state["success_criteria"] = list(values.get("success_criteria") or [])
    state["subtasks"] = _normalize_subtasks(values.get("subtasks"))
    topology = _topology(state)
    if topology == "sequential":
        state.update(tips={"main": root}, estimated_steps=estimate(values, 1, 1))
    elif topology == "tree":
        state.update(assessments={}, pruned=[])
    elif topology in {"graph-of-thoughts", "chain", "dag", "forest", "network"}:
        state["grounded_frontier"] = [root] if values.get("evidence") else []
        if topology == "graph-of-thoughts" and values.get("method") == "graph-thinking":
            state["decision"] = dict(root=root, options=[], next=GUIDE["branch"])
    state["allowed"] = allowed(state)
    track(state, values, root)
    return state


def track(state, values, node):
    todos = state.setdefault("todos", {})
    attempts = state.setdefault("attempts", [])
    state.setdefault("iteration", 1)
    changes = values.get("todos") or []
    if len(changes) > 24:
        raise ValueError("a step accepts up to 24 to-do changes")
    seen = set()
    for change in changes:
        key = change["id"]
        if not key or key != key.strip() or len(key) > 80 or key in seen:
            raise ValueError("to-do IDs must be distinct nonempty strings of at most 80 characters")
        seen.add(key)
        title = change.get("title", todos.get(key, {}).get("title", "")).strip()
        status = change["status"]
        if not title or len(title) > 500 or status not in {"open", "done", "cancelled"}:
            raise ValueError("a to-do needs a title and an open, done, or cancelled status")
        todos[key] = {"title": title, "status": status, "step": node}

    revised = values.get("subtasks")
    if revised is not None:
        state["subtasks"] = _normalize_subtasks(revised)

    attempt = values.get("attempt")
    if attempt:
        outcome = attempt["outcome"]
        retry_of = attempt.get("retry_of")
        if values["kind"] in {"start", "conclusion"} or outcome not in {"succeeded", "failed", "blocked"}:
            raise ValueError("record attempt results on an intermediate step as succeeded, failed, or blocked")
        if retry_of and not any(item["step"] == retry_of and item["outcome"] != "succeeded" for item in attempts):
            raise ValueError("retry_of must identify a failed or blocked attempt in this run")
        record = {"step": node, "title": values["title"], "outcome": outcome}
        if retry_of:
            record["retry_of"] = retry_of
        attempts.append(record)
    if values.get("kind") == "revision" or (attempt and attempt.get("retry_of")):
        state["iteration"] += 1


def parents_for(state, values):
    kind = values.get("kind")
    if kind not in state["allowed"]:
        raise ValueError(f"{kind} is unavailable during {state['stage']}; choose from {', '.join(state['allowed']) or 'no further steps'}")
    supplied = list(dict.fromkeys(values.get("parents") or []))
    if supplied:
        return supplied
    if "decision" in state:
        decision = state["decision"]
        if kind == "branch":
            return [decision["root"]]
        if kind == "merge":
            return [item["tip"] for item in decision["options"]]
        if kind == "conclusion":
            return [decision["comparison"]]
        tips = [item["tip"] for item in decision["options"]
                if kind == "revision" or FOLLOW_UP[item["stage"]] == kind]
        if len(tips) != 1:
            raise ValueError("choose the current tip of the option you want to advance")
        return tips
    topology = _topology(state)
    if topology == "sequential" and kind not in {"branch", "revision"}:
        branch = values.get("branch") or "main"
        tip = state["tips"].get(branch)
        if tip:
            return [tip]
    if topology != "sequential" and len(state["frontier"]) == 1 and kind != "merge":
        return [state["frontier"][0]]
    raise ValueError("choose a prior step for this operation")


def advance(previous, values, node, records):
    state = deepcopy(previous)
    kind = values["kind"]
    parents = [str(record["id"].id) for record in records]
    sequence = state["sequence"] + 1
    metadata = {"sequence": sequence}
    if kind == "branch":
        metadata["policy"] = default_policy("branch")
    topology = _topology(state)
    extra_links = []
    # Sequential, tree and ReAct each advance from one parent. Graph-family
    # topologies (graph-of-thoughts, chain, forest, dag, network) allow
    # many-to-many links; network explicitly permits cycles.
    if topology in {"sequential", "tree", "react"} and len(parents) != 1:
        raise ValueError("this topology requires one parent per step")

    if topology == "sequential":
        target = records[0]
        lane = target.get("branch") or "main"
        tips = state["tips"]
        if kind == "branch":
            lane = values.get("branch") or f"branch-{sequence}"
            if not isinstance(lane, str) or not lane.strip() or len(lane) > 80 or lane in tips:
                raise ValueError("choose a new branch name of at most 80 characters")
        else:
            if values.get("branch") and values["branch"] != lane:
                raise ValueError("the selected parent is on a different branch")
            if kind == "revision" and parents[0] != tips[lane]:
                extra_links.append({"to": tips[lane], "relation": "continues"})
            elif parents[0] != tips[lane]:
                raise ValueError("continue from the latest step on the selected branch")
        tips[lane] = node
        metadata["branch"] = lane
        state["frontier"] = list(tips.values())
        state["estimated_steps"] = estimate(values, state["estimated_steps"], sequence)
    elif topology == "tree":
        parent = parents[0]
        frontier = state["frontier"]
        assessments = state["assessments"]
        if parent in state["pruned"] or records[0]["kind"] == "critique":
            raise ValueError("choose an eligible tree candidate")
        if kind == "critique":
            if parent not in frontier or records[0]["kind"] == "start":
                raise ValueError("evaluate a candidate on the active tree frontier")
            assessment = values.get("assessment") or {}
            score = assessment.get("score")
            disposition = assessment.get("disposition")
            if score is None and not disposition:
                raise ValueError("tree evaluation requires a score or an explicit keep/prune decision")
            if score is not None and (type(score) not in {int, float} or not 0 <= score <= 1):
                raise ValueError("tree candidate score must be between 0 and 1")
            if disposition not in {None, "keep", "prune"}:
                raise ValueError("tree evaluation disposition must be keep or prune")
            review = {"disposition": disposition or "keep"}
            if score is not None:
                review["score"] = score
            metadata["assessment"] = review
            if review["disposition"] == "prune":
                frontier.remove(parent)
                state["pruned"].append(parent)
                assessments.pop(parent, None)
            else:
                assessments[parent] = review
        elif kind == "conclusion":
            if parent not in frontier or parent not in assessments:
                raise ValueError("conclude from an evaluated active tree candidate")
        else:
            if parent in frontier:
                frontier.remove(parent)
            assessments.pop(parent, None)
            frontier.append(node)
        frontier.sort(key=lambda item: (item not in assessments, -assessments.get(item, {}).get("score", 0)))
    elif topology == "react":
        if parents != state["frontier"]:
            raise ValueError("continue from the current ReAct step")
        if kind == "action":
            state["pending_action"] = node
        elif kind == "observation":
            if parents != [state.get("pending_action")]:
                raise ValueError("an observation must answer the pending action")
            state.pop("pending_action")
            state["observed"] = True
        state["frontier"] = [node]
    else:
        if "decision" in state:
            decide(state["decision"], kind, values, node, parents)
        if kind == "merge" and len(parents) < 2:
            raise ValueError("merge requires two distinct steps from this run")
        grounded = bool(values.get("evidence")) or any(record.get("grounded") for record in records)
        metadata["grounded"] = grounded
        if "decision" in state:
            options = state["decision"]["options"]
            # Only linked evidence from the current check can support an option.
            # Initial context, a simulation or a superseded check cannot do so.
            if kind in {"merge", "conclusion"}:
                grounded = all(item["grounded"] for item in options)
            else:
                item = next(item for item in options if item["tip"] == node)
                if kind == "observation":
                    item["grounded"] = bool(values.get("evidence"))
                elif kind != "critique":
                    item["grounded"] = False
                grounded = item["grounded"]
            metadata["grounded"] = grounded
        state["frontier"] = [entry for entry in state["frontier"] if entry not in parents] + [node]
        state["grounded_frontier"] = [entry for entry in state["grounded_frontier"] if entry not in parents]
        if grounded:
            state["grounded_frontier"].append(node)

    if "decision" in state and kind not in {"merge", "conclusion"}:
        # Reopening a merged alternative restores the other current tips too.
        state["frontier"] = [item["tip"] for item in state["decision"]["options"]]
        state["grounded_frontier"] = [item["tip"] for item in state["decision"]["options"]
                                      if item.get("grounded")]
    stage = "awaiting-observation" if state.get("pending_action") else kind
    if kind == "conclusion":
        stage = "complete"
        state["frontier"] = []
        if topology == "graph-of-thoughts":
            state["grounded_frontier"] = []
    elif topology == "tree" and not state["frontier"]:
        stage = "backtracking"
    state.update(stage=stage, sequence=sequence)
    track(state, values, node)
    if values.get("attempt", {}).get("retry_of"):
        extra_links.append({"to": values["attempt"]["retry_of"], "relation": "retries"})
    state["allowed"] = allowed(state)
    if "decision" in state:
        state["decision"]["next"] = GUIDE[state["allowed"][0]] if state["allowed"] else "Decision recorded. Reopen the result or start a linked run."
    return state, metadata, extra_links


def remap(state, entry_id):
    result = deepcopy(state)
    if "decision" in result:
        decision = result["decision"]
        for key in ("root", "comparison", "result"):
            if key in decision:
                decision[key] = entry_id(decision[key])
        for option in decision["options"]:
            for key in ("branch", "tip"):
                option[key] = entry_id(option[key])
    for field in ("frontier", "grounded_frontier", "pruned"):
        if field in result:
            result[field] = [entry_id(value) for value in result[field]]
    if result.get("pending_action"):
        result["pending_action"] = entry_id(result["pending_action"])
    if "tips" in result:
        result["tips"] = {lane: entry_id(value) for lane, value in result["tips"].items()}
    if "assessments" in result:
        result["assessments"] = {entry_id(key): value for key, value in result["assessments"].items()}
    for item in result.get("todos", {}).values():
        item["step"] = entry_id(item["step"])
    for item in result.get("attempts", []):
        item["step"] = entry_id(item["step"])
        if item.get("retry_of"):
            item["retry_of"] = entry_id(item["retry_of"])
    return result
