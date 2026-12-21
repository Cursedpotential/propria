"""Resolve conversational questions against versioned Reference definitions and active global dictionaries."""
import re
from collections import Counter

from server.api.sms_routes import _sql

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


async def plan_question(question, rule):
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
    terms = [token for token, _ in counts.most_common()]
    # Retain inflected words and look for their base forms independently.
    for token in list(terms):
        for suffix in ("ed", "ing", "ness", "s"):
            if token.endswith(suffix) and len(token) >= len(suffix) + 3:
                stem = token[:-len(suffix)]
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
    return selected, list(dict.fromkeys(terms)) or [question], sorted(packs)
