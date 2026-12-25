"""Local, reference-only extraction passes for approved chat pieces."""
from __future__ import annotations

import re

# The classifier never removes introductory attributions, modal verbs or negation.
REPORT = re.compile(r"\b(?:said|says|told|implied|wrote|reported|claims?|according to|texted)\b", re.I)
MEMORY = re.compile(r"\b(?:remember|recall|as far as I know|I haven't seen|I had seen)\b", re.I)
OBSERVE = re.compile(r"\b(?:I saw|I heard|I observed|I noticed|I watched)\b", re.I)
THOUGHT = re.compile(r"\b(?:I think|I feel|I believe|I suspect|I worry|I wonder|I don't know|will affect|might|perhaps)\b", re.I)
ASK = re.compile(r"^(?:can|could|would|should|is|are|was|were|does|did|do|how|why|who|where|when|what)\b", re.I)
LEAD = re.compile(r"\b(?:notice|e-?mails?|texts?|messages?|screenshots?|transcripts?|recordings?|orders?|reports?|plans|photos?|receipts?|logs?)\b", re.I)
OBSERVED_THEN_REPORTED = re.compile(
    r"^(?:and )?(?:I saw|I heard|she sat|he sat|they sat|I watched)\b.+?(?=\s+(?:as|while)\s+.+?\b(?:implied|said|told|reported)\b)", re.I
)
ACTION = re.compile(r"\b(?:hearing|arrived|called|filed|gave|happened|held|left|met|paid|received|sent|spoke|took|went|was born|was late|laid out|set up|was issued|attended|wrote)\b", re.I)
ATTRIBUTED = re.compile(
    r"\b(?:a |the )?(?:comment|statement|remark|request|accusation|threat|promise) "
    r"(?:made|sent|written|issued) by\b[^.!?\r\n]+?(?=\s+it['’]s\b|[.!?\r\n]|$)", re.I
)
UNREAL = re.compile(r"\b(?:if|would|could|should|might|never|not|didn't|wasn't|hadn't|going to)\b", re.I)
BOUNDARY = re.compile(
    r"(?:[.!?](?=\s|$)|[\r\n;]+)|\s+(?=(?:and |but )?(?:I (?:had|was|have|did|don't|think|remember|recall|believe|saw|heard)|"
    r"we (?:went|had|saw)|it will|there's (?:only|no|a)|it's (?:never|been)|nothing about|no \w+ has|"
    r"so when |if this |she just |as a matter of fact|we've been |and yet |but when )\b)", re.I
)
ENTITIES = {
    "PERSON", "GPE", "LOC", "FAC", "ORG", "DATE", "TIME",
    "EVENT", "PRODUCT", "WORK_OF_ART", "LAW", "MONEY", "QUANTITY",
}
QUALIFIER = re.compile(
    r"\b(?:never|not|didn't|did not|wasn't|was not|hadn't|maybe|perhaps|possibly|approximately|roughly|about|around)\b",
    re.I,
)


def ranges(text):
    start = 0
    for boundary in BOUNDARY.finditer(text):
        end = boundary.end()
        if boundary[0].isspace() and "\n" not in boundary[0]:
            prefix = text[start:boundary.start()]
            if REPORT.search(prefix) and not re.search(r"\b(?:notice|message|letter|document|report)\b", prefix, re.I):
                continue
            if re.search(r"\b(?:because|though|when|that|if|until|while|whether|as|before|after)$", prefix, re.I):
                continue
            if prefix.count('"') % 2 or len(prefix.strip()) < 8 or ASK.match(prefix):
                continue
        yield start, end
        start = end
    yield start, len(text)


def _inside_allowed(a: int, b: int, ranges_list: list[tuple[int, int]] | None) -> bool:
    if ranges_list is None:
        return True
    return any(lo <= a and b <= hi for lo, hi in ranges_list)


def first_read(pieces, *, allowed_ranges=None):
    """Return piece-relative code point references. Only the target pieces can produce units."""
    results = []
    for i, piece in enumerate(pieces):
        text = piece["text"]
        if piece["role"] not in {"human", "user", "assistant"}:
            continue
        piece_allowed = allowed_ranges.get(i, []) if allowed_ranges is not None else [(0, len(text))]
        for sub_lo, sub_hi in piece_allowed:
            sub_text = text[sub_lo:sub_hi]
            for a, b in ranges(sub_text):
                a = sub_lo + a
                b = sub_lo + b
                a += len(text[a:b]) - len(text[a:b].lstrip())
                b = a + len(text[a:b].rstrip())
                quote = text[a:b]
                if not 3 <= len(quote) <= 1200:
                    continue
                if piece["role"] == "assistant":
                    kind = "assistant_context"
                elif quote.endswith("?") or ASK.match(quote):
                    kind = "question"
                elif REPORT.search(quote):
                    kind = "reported"
                elif re.match(r"^(?:if|until|unless|when|but when)\b", quote, re.I):
                    kind = "thought"
                elif MEMORY.search(quote):
                    kind = "recollection"
                elif OBSERVE.search(quote):
                    kind = "observation"
                elif THOUGHT.search(quote):
                    kind = "thought"
                else:
                    kind = "assertion"
                results.append([i, a, b, kind])
    return results


def omissions(pieces, first, nlp, *, allowed_ranges=None):
    """Rescan source for references and alternate readings, preserving the first pass."""
    extra, mentions = [], []
    for i, piece in enumerate(pieces):
        if piece["role"] not in {"user", "human"}:
            continue
        text = piece["text"]
        piece_allowed = allowed_ranges.get(i) if allowed_ranges is not None else None
        doc = nlp(text)
        # A question can contain a separately attributed account. Keep its exact
        # attribution, including the qualifier, and never replace the question.
        for match in ATTRIBUTED.finditer(text):
            if len(match[0]) <= 1200 and _inside_allowed(match.start(), match.end(), piece_allowed) and any(
                j == i and left <= match.start() < match.end() <= right and k == "question"
                for j, left, right, k in first
            ):
                extra.append([i, match.start(), match.end(), "reported"])
                extra.append([i, match.start(), match.end(), "event_candidate"])
        occupied = []
        for entity in doc.ents:
            if entity.label_ in ENTITIES and _inside_allowed(entity.start_char, entity.end_char, piece_allowed):
                mentions.append([i, entity.start_char, entity.end_char, entity.label_])
                occupied.append((entity.start_char, entity.end_char))
        for pattern, label in ((ACTION, "EVENT_PHRASE"), (QUALIFIER, "QUALIFIER")):
            for match in pattern.finditer(text):
                a, b = match.start(), match.end()
                if not _inside_allowed(a, b, piece_allowed):
                    continue
                if any(not (b <= s or a >= e) for s, e in occupied):
                    continue
                mentions.append([i, a, b, label])
                occupied.append((a, b))
        for index, a, b, kind in first:
            if index != i or kind in {"assistant_context", "question"}:
                continue
            if not _inside_allowed(a, b, piece_allowed):
                continue
            quote = text[a:b]
            observed = OBSERVED_THEN_REPORTED.search(quote)
            if kind == "reported" and observed:
                extra.append([i, a, a + observed.end(), "observation"])
            if LEAD.search(quote) and not re.search(r"\b(?:in order to|order issue|moment['’]s notice)\b", quote, re.I):
                extra.append([i, a, b, "lead"])
            if re.match(r"^I (?:don't|do not) know (?:what|how|when|where|why|whether)\b", quote, re.I):
                extra.append([i, a, b, "implicit_question"])
            if kind in {"assertion", "recollection", "observation", "reported"} and ACTION.search(quote) and not UNREAL.search(quote):
                extra.append([i, a, b, "event_candidate"])
        # Inspect source sentences independently, including those too long for pass one.
        for sentence in doc.sents:
            a, b = sentence.start_char, sentence.end_char
            quote = text[a:b]
            if not 3 <= len(quote) <= 1200 or not _inside_allowed(a, b, piece_allowed):
                continue
            for pattern, kind in ((OBSERVE, "observation"), (MEMORY, "recollection"), (THOUGHT, "thought")):
                if pattern.search(quote) and not REPORT.search(quote) and not quote.endswith("?"):
                    if not any(j == i and k == kind and left_span < b and r > a for j, left_span, r, k in first):
                        extra.append([i, a, b, kind])
    return {"extra": extra, "mentions": mentions}
