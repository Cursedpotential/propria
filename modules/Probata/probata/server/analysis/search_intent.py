"""Resolve conversational questions against versioned Reference definitions and active global dictionaries."""
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import yaml



# English question scaffolding. Keep the complete question for judging meaning.
_FUNCTION_WORDS = frozenset("""
a an the this that these those if or and but in on of for from with about at into to by
what when where why who whom whose which how any all every ever show give find list search me my mine
you your our us we he she him her his hers they them their it its i i'm i'd was were are am is be
has have had does did do would should could can will may might been being as then there here
said say says tell told telling ask asked message messages text texts instances times conversation
""".split())


def words(text):
    return [w for w in re.findall(r"[^\W_]+(?:'\w+)?", text.casefold().replace("\u2019", "'"))
            if len(w) > 1 and w not in _FUNCTION_WORDS]


@lru_cache(maxsize=1)
def behavior_dictionary():
    path = Path(__file__).resolve().parents[2] / "modules/ConflictAnalysisApp/src/rules/behaviors.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def dictionary_hints(question):
    """Only use literal alternatives from the existing dictionary for retrieval."""
    normalized = " " + " ".join(question.casefold().split()) + " "
    for category, patterns in behavior_dictionary().items():
        category_requested = category.replace("_", " ") in normalized
        for entry in patterns:
            pattern = entry if isinstance(entry, str) else entry["pattern"]
            group = pattern.split("|") if isinstance(entry, dict) and entry.get("regex") else [pattern]
            literals = [x for x in group if re.fullmatch(r"[\w ',-]+", x)]
            if category_requested or any(re.search(r"(?<!\w)" + re.escape(x.casefold()) + r"(?!\w)",
                                                    normalized) for x in literals):
                yield from literals


async def plan_question(question, rule):
    from server.api.sms_routes import _sql

    definitions, entries = await _sql(
        "SELECT id,name,status,kind,ref_rev,inclusion_criteria,exclusion_criteria "
        "FROM behavior_definition WHERE status IN ['approved','draft'] ORDER BY name",
        "SELECT term,canonical,category,pack_id,pack_version FROM lexicon_entry "
        "WHERE scope = 'global' AND status = 'active' AND kind IN ['keyword','phrase','variant','concept'] "
        "AND pack_id IN (SELECT VALUE pack_id FROM lexicon_pack WHERE status = 'active' AND scope = 'global')",
    )
    counts = Counter(words(question))
    refs = set(rule.get("references", []))
    selected = []
    for item in definitions:
        name = item["name"].partition(":")[-1].strip().casefold()
        explicit = item["id"] in refs or item["name"] in refs
        if explicit or re.search(r"(?<!\w)" + re.escape(name) + r"s?(?!\w)", question.casefold()):
            selected.append(item)
    direct = [token for token, _ in counts.most_common()]
    terms = list(dictionary_hints(question))
    for item in selected:
        terms.append(item["name"].partition(":")[-1].strip())
    # Retain inflected words and look for their base forms independently.
    for token in direct:
        for suffix in ("ed", "ing", "ness", "s"):
            if token.endswith(suffix) and len(token) >= len(suffix) + 3:
                stem = token[:-len(suffix)]
                if len(stem) > 3 or suffix not in {"ed", "ing"}:
                    terms.append(stem)
                if suffix in {"ed", "ing"}:
                    terms.append(stem + "e")
                break
    packs = set()
    for entry in entries:
        forms = [entry.get(k) for k in ("term", "canonical", "category") if entry.get(k)]
        if any(x.casefold().replace("_", " ") in counts or
               (" " in x and x.casefold() in question.casefold()) for x in forms):
            terms.extend(x for x in (entry.get("term"), entry.get("canonical")) if x)
            packs.add((entry["pack_id"], entry["pack_version"]))
    hints = list(dict.fromkeys(t for t in terms if t and t not in direct))
    return selected, direct or [question], sorted(packs), hints


def meaning_question(positive_criteria: str, exclusion_criteria: str | None) -> dict:
    return {
        "type": "choice",
        "instructions": "Judge ONLY TARGET against request. Received means addressed to me, sent means "
                        "authored by me. Resolve pronouns, idioms and implied subjects. A direct imperative "
                        "can be very brief.",
        "criteria": {
            "match": "Yes, TARGET is an instance of: " + positive_criteria,
            "excluded": "No, the requested event is absent. Different meaning, subject, speaker, or recipient."
                        + (" " + exclusion_criteria if exclusion_criteria else ""),
            "unclear": "Cannot resolve who or what the TARGET refers to",
        },
    }


def supported_choice(answer: dict) -> str:
    """Keep a split vote visible for review. Confidence and probability are distinct."""
    choice = answer.get("choice") or "unclear"
    votes = answer.get("probabilities") or {}
    if votes and votes.get(choice, 0) <= 0.5:
        return "unclear"
    return choice
