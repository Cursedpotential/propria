"""Local, reference-only extraction passes for approved chat pieces."""
from __future__ import annotations

import re

# The classifier never removes introductory attributions, modal verbs or negation.
REPORT = re.compile(r"\b(?:said|says|told|implied|wrote|reported|claims?|according to|texted)\b", re.I)
MEMORY = re.compile(r"\b(?:remember|recall|as far as I know|I haven't seen|I had seen)\b", re.I)
OBSERVE = re.compile(r"\b(?:I saw|I heard|I observed|I noticed|I watched)\b", re.I)
THOUGHT = re.compile(r"\b(?:I think|I feel|I believe|I suspect|I worry|I wonder|I don't know|will affect|might|perhaps)\b", re.I)
ASK = re.compile(r"^(?:can|could|would|should|is|are|was|were|does|did|do|how|why|who|where|when|what)\b", re.I)
LEAD = re.compile(r"\b(?:notice|e-?mails?|texts?|messages?|screenshots?|transcripts?|recordings?|orders?|reports?|plans?|photos?|receipts?|logs?)\b", re.I)
ACTION = re.compile(r"\b(?:hearing|arrived|called|filed|gave|happened|held|left|met|paid|received|sent|spoke|took|went|was born|was late|laid out|set up|was issued|attended|wrote)\b", re.I)
UNREAL = re.compile(r"\b(?:if|would|could|should|might|never|not|didn't|wasn't|hadn't|going to)\b", re.I)
BOUNDARY = re.compile(
    r"(?:[.!?](?=\s|$)|[\r\n;]+)|\s+(?=(?:and |but )?(?:I (?:had|was|have|did|don't|think|remember|recall|believe|saw|heard)|"
    r"we (?:went|had|saw)|it will|there's|it's (?:never|been)|nothing about|no \w+ has|as a matter of fact)\b)", re.I
)
ENTITIES = {"PERSON", "GPE", "LOC", "FAC", "ORG", "DATE", "TIME"}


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
            if prefix.count('"') % 2 or len(prefix.strip()) < 8:
                continue
        yield start, end
        start = end
    yield start, len(text)


def first_read(pieces):
    """Return piece-relative code point references. Only the target pieces can produce units."""
    results = []
    for i, piece in enumerate(pieces):
        text = piece["text"]
        if piece["role"] not in {"human", "user", "assistant"}:
            continue
        for a, b in ranges(text):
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


def omissions(pieces, first, nlp):
    """Rescan source for references and alternate readings, preserving the first pass."""
    extra, mentions = [], []
    for i, piece in enumerate(pieces):
        if piece["role"] not in {"user", "human"}:
            continue
        text = piece["text"]
        doc = nlp(text)
        for entity in doc.ents:
            if entity.label_ in ENTITIES:
                mentions.append([i, entity.start_char, entity.end_char, entity.label_])
        for index, a, b, kind in first:
            if index != i or kind in {"assistant_context", "question"}:
                continue
            quote = text[a:b]
            if LEAD.search(quote) and not re.search(r"\b(?:in order to|order issue)\b", quote, re.I):
                extra.append([i, a, b, "lead"])
            if re.match(r"^I (?:don't|do not) know (?:what|how|when|where|why|whether)\b", quote, re.I):
                extra.append([i, a, b, "implicit_question"])
            if kind in {"assertion", "recollection", "observation", "reported"} and ACTION.search(quote) and not UNREAL.search(quote):
                extra.append([i, a, b, "event_candidate"])
        # Inspect source sentences independently, including those too long for pass one.
        for sentence in doc.sents:
            a, b = sentence.start_char, sentence.end_char
            quote = text[a:b]
            if not 3 <= len(quote) <= 1200:
                continue
            for pattern, kind in ((OBSERVE, "observation"), (MEMORY, "recollection"), (THOUGHT, "thought")):
                if pattern.search(quote) and not REPORT.search(quote) and not quote.endswith("?"):
                    if not any(j == i and k == kind and l < b and r > a for j, l, r, k in first):
                        extra.append([i, a, b, kind])
    return {"extra": extra, "mentions": mentions}
