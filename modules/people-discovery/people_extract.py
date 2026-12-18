"""Extract source-attributed candidates from placed People Discovery materials."""

import csv
import io
import re
from datetime import date


EXTRACTOR_VERSION = "1"

LABELS = {
    "person_name": (
        "name", "full name", "person name", "subject name", "first name", "given name",
        "middle name", "last name", "surname", "family name", "candidate name",
    ),
    "alias": ("alias", "aliases", "also known as", "known as", "aka", "alternate name"),
    "date_of_birth": ("date of birth", "birth date", "dob", "birth year"),
    "age": ("age", "reported age"),
    "address": (
        "address", "addresses", "street address", "current address", "current addresses",
        "previous address", "previous addresses", "past address", "past addresses", "former address",
        "former addresses", "address history", "last known address", "mailing address",
        "property address", "city", "state", "zip", "zip code", "postal code", "location",
    ),
    "phone": (
        "phone", "phones", "phone number", "phone numbers", "telephone", "mobile",
        "mobile phone", "home phone", "current phone", "current phone number",
        "current phone numbers", "previous phone", "previous phones", "previous phone numbers",
        "prior phone", "past phone numbers", "former phone", "phone history", "landline",
    ),
    "email": ("email", "emails", "email address", "email addresses", "e mail address"),
    "relationship": (
        "relationship", "relative", "relatives", "possible relatives", "known relatives",
        "associate", "associates", "possible associates", "known associates", "household member",
        "family", "family member", "family members", "possible family members",
        "parent", "mother", "father", "child", "son", "daughter", "sister", "brother",
        "sibling", "spouse", "former spouse", "grandparent", "cousin", "aunt", "uncle",
    ),
    "court_reference": (
        "case number", "case no", "court", "court name", "docket number", "disposition",
        "court case", "case name", "charge", "charges", "defendant", "plaintiff", "register of actions",
    ),
    "voter_registration": (
        "voter status", "voter registration", "voter registration status", "registration date", "political party",
    ),
    "occupation": ("occupation", "employer", "employment", "job title", "license type", "profession"),
    "date": ("date", "record date", "last reported", "first reported", "last seen", "filing date"),
    "source_link": ("url", "source url", "profile url", "profile link", "source link", "link", "website"),
    "search_address": ("search address", "searched address", "address searched", "address query",
                       "query address", "lookup address", "reverse lookup address"),
}
LABEL_KINDS = {label: kind for kind, labels in LABELS.items() for label in labels}
HEADER_ONLY = frozenset({
    "dob range", "ssn", "social security number", "person id", "record id", "id", "gender", "sex",
    "country", "county", "phone type", "line type", "carrier", "email type", "profile", "type",
    "description", "report id", "date range", "first seen", "verification status", "match score",
    "street", "unit", "house number", "street number", "street suffix", "street prefix", "city name",
    "latitude", "longitude", "county name", "postal code", "address type", "start date", "end date",
    "address line 1", "address line 2", "address 1", "address 2", "full address", "phonenumber",
})
NULLS = frozenset({"", "-", "—", "n/a", "na", "none", "unknown", "not available", "not reported", "no data"})
CSV_LOCATOR = re.compile(r"row:\d+;lines:(\d+)-(\d+);bytes:\[(\d+),(\d+)\);fields:(\d+)")
HEADING = re.compile(r"^[ \t]{0,3}#{1,6}[ \t]+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^[ \t]{0,3}((?:\x60{3,}|~{3,}))(.*)$")
BULLET = re.compile(r"^\s*(?:(?:[-+*]|\d+[.)])\s+)?")
LABEL_VALUE = re.compile(r"(?P<label>[^:\n]{1,65}):[ \t]*[*_]*[ \t]*(?P<value>.*)")
COLUMN_VALUE = re.compile(r"(?P<label>[A-Za-z][A-Za-z #./-]{0,60}?)[ \t]{2,}(?P<value>\S.*)")
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])")
PHONE = re.compile(r"(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?!\d)")
LINK = re.compile(r"https?://[^\s<>\])]+", re.I)
CARD = re.compile(r"(?P<name>[\wÀ-ÖØ-öø-ÿ][\w\sÀ-ÖØ-öø-ÿ.'’-]{2,72}?)[,\s–—-]+\bAge\s*:?\s*(?P<age>\d{1,3})\s*$", re.I)
CSV_FIELD = re.compile(r'"(?:[^"]|"")*"|[^,"\r\n]*')
REVERSE = re.compile(
    r"^(?:(?:reverse\s+|search\s+by\s+)?address\s+(?:lookup|search|results?|lookup results?)|"
    r"(?:reverse\s+lookup|search\s+by\s+address)|(?:residents?|people)\s+(?:at|associated with)\s+(?:this|the)\s+address)\b",
    re.I,
)
RESIDENT_SECTION = frozenset({"residents", "current residents", "previous residents", "past residents",
                              "people at this address", "people associated with this address",
                              "address search results", "address lookup results"})
TIME_WORDS = {
    "current": "current", "previous": "previous", "former": "previous", "prior": "previous", "past": "previous",
}
NAME_LINE = re.compile(r"[^\W\d_][\w.'’-]*(?:[ \t]+[^\W\d_][\w.'’-]*){1,5}", re.UNICODE)
FAMILY_WORDS = frozenset({
    "family", "relative", "relatives", "parent", "mother", "father", "child", "son", "daughter",
    "sibling", "sister", "brother", "spouse", "grandparent", "cousin", "aunt", "uncle",
})


def normalize_label(value):
    value = re.sub(r"([a-z])([A-Z])", r"\1 \2", value.strip(" *_.:#\t"))
    value = re.sub(r"([A-Za-z])(\d+)$", r"\1 \2", value)
    return " ".join(re.sub(r"[\W_]+", " ", value.casefold()).split())


def source_kind(label):
    label = normalize_label(label)
    if label in {"former name", "previous name", "past name", "alternate names"}:
        return "alias"
    kind = LABEL_KINDS.get(label)
    if kind is None and label.split() and label.split()[0] in TIME_WORDS:
        return LABEL_KINDS.get(label.split(" ", 1)[-1])
    return kind


def section_kind(label):
    strict = source_kind(label)
    if strict:
        return strict
    value = normalize_label(label)
    for separator in (" for ", " of "):
        prefix, marker, _ = value.partition(separator)
        if marker and source_kind(prefix) in {"address", "phone", "relationship", "alias"}:
            return source_kind(prefix)
    return None


def attribute(item, label, section):
    kind = item["kind"]
    label = normalize_label(label or "")
    section = normalize_label(section or "")
    if kind in {"address", "phone", "alias", "relationship"}:
        # A generic section elsewhere on the card cannot change a labelled value.
        context = label
        if not any(word in TIME_WORDS for word in label.split()) and section_kind(section) == kind:
            context = section
        qualifier = next((TIME_WORDS[word] for word in context.split() if word in TIME_WORDS), "unknown")
        if qualifier == "unknown" and context.endswith(" history"):
            qualifier = "previous"
        item["temporal_qualifier"] = qualifier
    if kind == "search_address":
        item["role"] = "query_subject"
    elif kind == "relationship":
        item["role"] = label or section or "unspecified"
    elif kind == "person_name":
        item["role"] = "reported_subject" if label in {"subject name", "full name"} else "reported_name"
    elif kind == "alias":
        item["role"] = "reported_alias"


def residence(page, candidate, search_address, section):
    person = {"value": candidate["value"], "locator": candidate["locator"]}
    address = {"kind": "address", "value": search_address["value"], "locator": search_address["locator"]}
    timing = next((TIME_WORDS[word] for word in normalize_label(section or "").split()
                   if word in TIME_WORDS), "unknown")
    span = person["locator"]["span"]
    edge = page.item("relationship", person["value"], span["start"], span["end"],
                     section or "Address search result", section)
    edge.update(role="candidate_resident", temporal_qualifier=timing, association={
        "kind": "residence", "assertion": "inferred", "basis": "reverse_address_listing",
        "timing": timing, "person": person, "target": address,
    })
    return edge


def bind(item, subject):
    if subject is None:
        return
    kind = item["kind"]
    role = item.get("role", "")
    association = {"address": "residence", "phone": "phone", "alias": "alias"}.get(kind)
    if kind == "relationship" and FAMILY_WORDS.intersection(role.split()):
        association = "family"
    if association is None:
        return
    target_kind = "person_name" if association == "family" else kind
    item["association"] = {
        "kind": association, "assertion": "explicit", "basis": "same_labelled_subject_record",
        "timing": item.get("temporal_qualifier", "unknown"), "role": item.get("label", role),
        "person": {"value": subject["value"], "locator": subject["locator"]},
        "target": {"kind": target_kind, "value": item["value"], "locator": item["locator"]},
    }


def is_missing(value):
    return value.strip().casefold() in NULLS


def typed_value(kind, value):
    if is_missing(value):
        return None
    if kind == "age" and re.fullmatch(r"\d{1,3}", value.strip()):
        return int(value)
    return value


def plausible(kind, value):
    value = value.strip()
    if is_missing(value) or source_kind(value):
        return False
    if kind == "age":
        return re.fullmatch(r"\d{1,3}(?:\s+years?(?:\s+old)?)?", value, re.I) is not None
    if kind in {"date", "date_of_birth"}:
        return any(char.isdigit() for char in value)
    if kind == "phone":
        return PHONE.search(value) is not None or re.fullmatch(r"\+?[\d ().-]{7,20}", value) is not None
    if kind == "email":
        return EMAIL.search(value) is not None
    if kind == "source_link":
        return LINK.search(value) is not None
    if kind in {"person_name", "alias", "relationship"}:
        return any(char.isalpha() for char in value) and not value.startswith(("http:", "https:"))
    return True


def field_value(kind, value):
    selected = LINK.search(value) if kind == "source_link" else None
    normalized = typed_value(kind, value)
    if kind in {"date", "date_of_birth"} and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            pass
    return selected[0] if selected else normalized


class Page:
    def __init__(self, source, record):
        self.source = source
        self.record = record
        self.text = record["text"]
        locator = record["locator"]
        self.csv = CSV_LOCATOR.fullmatch(locator) if isinstance(locator, str) else None
        self.byte_start = None
        self.first_line = 1
        self.basis = "stored_text_utf8"
        if self.csv:
            self.first_line = int(self.csv[1])
            self.byte_start = int(self.csv[3])
        elif isinstance(locator, dict):
            self.first_line = locator.get("line_start", 1)
            byte_range = locator.get("byte_span", {})
            if byte_range.get("basis") == "source_bytes":
                self.byte_start = byte_range.get("start")
        elif (source["loader"] in {"text", "markdown"} and len(source["pages"]) == 1
              and locator == "document:1"):
            prefix = source["size"] - len(self.text.encode("utf-8"))
            if prefix in {0, 3}:
                self.byte_start = prefix

    def locator(self, start, end):
        byte_start = len(self.text[:start].encode("utf-8"))
        byte_end = byte_start + len(self.text[start:end].encode("utf-8"))
        basis = self.basis
        if self.byte_start is not None:
            byte_start += self.byte_start
            byte_end += self.byte_start
            basis = "source_bytes"
        first_line = self.first_line + self.text.count("\n", 0, start)
        last_line = self.first_line + self.text.count("\n", 0, max(start, end - 1))
        return {
            "ordinal": self.record["ordinal"], "source_locator": self.record["locator"],
            "span": {"start": start, "end": end}, "line_start": first_line, "line_end": last_line,
            "byte_span": {"start": byte_start, "end": byte_end, "basis": basis},
        }

    def item(self, kind, value, start, end, label=None, section=None, reason=None):
        result = {
            "kind": kind, "value": value, "locator": self.locator(start, end),
            "source_id": self.source["id"], "source_sha256": self.source["sha256"],
        }
        if label:
            result["label"] = label
        if section:
            result["section"] = section
        if self.text[start:end] != value:
            result["source_text"] = self.text[start:end]
        if reason:
            result["reason"] = reason
        else:
            value_typed = field_value(kind, value)
            if value_typed != value:
                result["normalized"] = value_typed
        attribute(result, label, section)
        return result


def text_fields(page, records, unresolved, state=None):
    section = None
    pending = None
    fence = None
    offset = 0
    reverse_lookup = bool(re.search(r"\b(?:reverse[-_ ]+address|address[-_ ]+(?:lookup|search))\b",
                                    page.source["path"], re.I))
    search_address = state.get("search_address") if state else None
    last_reported = None
    subject = state.get("subject") if state else None

    def report(kind, value, start, end, label):
        nonlocal reverse_lookup, search_address, last_reported, subject
        item = page.item(kind, value, start, end, label, section)
        if kind == "search_address":
            reverse_lookup, search_address = True, item
            subject = None
        is_resident = kind == "person_name" and search_address and normalize_label(section or "") in RESIDENT_SECTION
        if kind == "person_name" and not is_resident and not search_address and section_kind(section or "") != "relationship":
            subject = item
            item["role"] = "reported_subject"
        bind(item, subject if not search_address else None)
        if (kind == "date" and last_reported is not None
                and normalize_label(label) in {"last reported", "first reported", "last seen"}
                and item["locator"]["line_start"] - last_reported["locator"]["line_end"] <= 2
                and last_reported.get("section") == item.get("section")):
            last_reported["stated_time"] = {"value": value, "label": label, "locator": item["locator"]}
            if normalize_label(label) != "first reported":
                year = re.search(r"\b(?:19|20)\d{2}\b", value)
                if year:
                    last_reported["last_seen_year"] = int(year[0])
                    if int(year[0]) < 2015:
                        last_reported["review_priority"] = "lower"
        last_reported = item if kind in {"address", "phone", "alias", "relationship"} else None
        records.append(item)
        if is_resident:
            item["role"] = "candidate_resident"
            records.append(residence(page, item, search_address, section))

    for raw_line in page.text.splitlines(keepends=True):
        start = offset
        offset += len(raw_line)
        text = raw_line.rstrip("\r\n")
        marker = FENCE.match(text)
        if marker:
            if fence is None:
                fence = marker[1]
            elif marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
            pending = None
            continue
        if fence or not text.strip():
            continue

        heading = HEADING.match(text)
        content_start = heading.start(1) if heading else BULLET.match(text).end()
        content = heading[1] if heading else text[content_start:]
        content = content.rstrip()
        base = start + content_start
        if heading:
            section = content
            pending = None
            last_reported = None
        reverse_heading = REVERSE.match(content.strip(" *_"))
        if reverse_heading:
            reverse_lookup = True
            normalized_heading = normalize_label(content)
            if normalized_heading not in RESIDENT_SECTION:
                search_address = None
                subject = None
                remainder = content[reverse_heading.end():].strip(" :-—–")
                if remainder and any(char.isdigit() for char in remainder):
                    start_value = base + content.index(remainder, reverse_heading.end())
                    report("search_address", remainder, start_value, start_value + len(remainder), "Address search")
                else:
                    pending = ("search_address", "Address search")
                continue
        match = LABEL_VALUE.match(content) or COLUMN_VALUE.match(content)
        kind = source_kind(match["label"]) if match else None
        if kind:
            label = match["label"]
            value = match["value"].rstrip(" *_")
            if reverse_lookup and search_address is None and normalize_label(label) == "address":
                kind = "search_address"
            if value and plausible(kind, value):
                at = base + match.start("value")
                report(kind, value, at, at + len(value), label)
            elif not is_missing(value):
                at = base + match.start("value")
                unresolved.append(page.item(kind, value, at, at + len(value), label, section,
                                            "reported value does not match the label"))
            pending = (kind, label) if not value else None
            continue

        label_kind = section_kind(content) if heading else source_kind(content)
        if label_kind:
            pending = (label_kind, content)
            continue
        card = CARD.fullmatch(content.strip(" *_"))
        if card:
            shift = base + len(content) - len(content.lstrip(" *_"))
            candidate = page.item("person_name", card["name"], shift + card.start("name"),
                                  shift + card.end("name"), section=section,
                                  reason="subject candidate shown on a listing or heading")
            if search_address is not None:
                candidate["role"] = "candidate_resident"
                records.append(residence(page, candidate, search_address, section))
            else:
                subject = candidate
            unresolved.append(candidate)
            records.append(page.item("age", card["age"], shift + card.start("age"),
                                     shift + card.end("age"), "Age", section))
            pending = None
            continue
        if pending:
            kind, label = pending
            value = content.strip(" *_")
            at = base + len(content) - len(content.lstrip(" *_"))
            if plausible(kind, value) and (kind != "search_address" or any(char.isdigit() for char in value)):
                report(kind, value, at, at + len(value), label)
                pending = None
                continue
            pending = None

        value = content.strip(" *_")
        at = base + len(content) - len(content.lstrip(" *_"))
        if search_address and normalize_label(section or "") in RESIDENT_SECTION and NAME_LINE.fullmatch(value):
            candidate = page.item("person_name", value, at, at + len(value), section=section,
                                  reason="listed under an address query; identity unresolved")
            candidate["role"] = "candidate_resident"
            unresolved.append(candidate)
            records.append(residence(page, candidate, search_address, section))
            continue
        context_kind = section_kind(section or "")
        is_section_item = (
            context_kind == "address" and re.match(r"^\d+\s+\S+", value)
            or context_kind == "phone" and PHONE.match(value)
            or context_kind in {"alias", "relationship"} and NAME_LINE.fullmatch(value)
        )
        if not heading and is_section_item and plausible(context_kind, value):
            report(context_kind, value, at, at + len(value), section)
            continue

        for kind, expression in (("email", EMAIL), ("phone", PHONE), ("source_link", LINK)):
            for reference in expression.finditer(content):
                value = reference[0].rstrip(".,;:")
                if value:
                    unresolved.append(page.item(kind, value, base + reference.start(),
                                                base + reference.start() + len(value), section=section,
                                                reason="unlabelled reference; identity and relationship unresolved"))
    if state is not None:
        state.update(search_address=search_address, subject=subject)


def csv_cells(page):
    row = next(csv.reader(io.StringIO(page.text, newline=""), strict=True))
    spans = []
    at = 0
    for _ in row:
        match = CSV_FIELD.match(page.text, at)
        if match is None:
            raise ValueError("CSV cell span is unreadable")
        spans.append(match.span())
        at = match.end() + 1
    return row, spans


def header_row(cells, section_boundary=False):
    labels = [normalize_label(cell) for cell in cells]
    recognized = sum(label in LABEL_KINDS or label in HEADER_ONLY for label in labels)
    if recognized >= 2 and recognized * 4 >= len(cells):
        return True
    # Exported tables may use provider-specific internal headers. At an actual
    # section boundary retain a broad, mostly label-shaped row intact.
    return (
        section_boundary and len(cells) >= 7 and recognized >= 2
        and len(set(labels) - {""}) * 2 >= len(cells)
        and all(not cell or re.fullmatch(r"[A-Za-z][A-Za-z0-9 _()./#-]{0,38}", cell) for cell in cells)
    )


def make_table(page, cols, section, start=0, end=None):
    return {
        "label": section, "columns": list(cols),
        "locator": page.locator(start, len(page.text) if end is None else end), "rows": [],
    }


def csv_body(source, pages, records, unresolved, tables):
    initial_columns = source.get("metadata", {}).get("headers", [])
    section = "Source CSV"
    table = None
    columns = initial_columns
    last_line = None
    for page in pages:
        if not page.csv:
            rendered_cells(page, records, unresolved, tables, initial_columns)
            continue
        try:
            cells, spans = csv_cells(page)
        except (csv.Error, StopIteration, ValueError):
            unresolved.append(page.item("csv_record", page.text, 0, len(page.text), section=section,
                                        reason="stored CSV row could not be decoded"))
            continue

        first_line, end_line = int(page.csv[1]), int(page.csv[2])
        after_separator = last_line is not None and first_line > last_line + 1
        last_line = end_line
        if header_row(cells, table is None or after_separator):
            columns = cells
            table = make_table(page, columns, section)
            tables.append(table)
            continue
        if len(cells) == 1 and after_separator and valid_section(cells[0]):
            section = cells[0]
            columns = []
            table = None
            unresolved.append(page.item("csv_section", cells[0], *spans[0], section=section,
                                        reason="section delimiter retained separately from its rows"))
            continue
        if table is None:
            table = make_table(page, columns, section)
            tables.append(table)
        values = []
        row_fields = []
        subject = None
        search_address = None
        for index, (cell, span) in enumerate(zip(cells, spans)):
            label = columns[index] if index < len(columns) else None
            kind = source_kind(label) if label else None
            values.append(typed_value(kind, cell))
            if kind and plausible(kind, cell):
                item = page.item(kind, cell, *span, label, section)
                row_fields.append(item)
                if kind == "person_name" and normalize_label(label) in {"name", "subject name", "full name", "person name", "candidate name"}:
                    subject = item if subject is None else False
                elif kind == "search_address":
                    search_address = item
            elif not is_missing(cell) and (kind or label is None):
                category = kind or "csv_value"
                reason = "reported value does not match the label" if kind else "column has no established header"
                unresolved.append(page.item(category, cell, *span, label, section, reason))
        for item in row_fields:
            bind(item, subject if subject and not search_address else None)
        records.extend(row_fields)
        if subject and search_address:
            subject["role"] = "candidate_resident"
            records.append(residence(page, subject, search_address, section))
        table["rows"].append({
            "locator": page.locator(0, len(page.text)), "raw": cells, "values": values,
            "role": "record" if len(cells) == len(columns) else "unmatched_width",
        })


def valid_section(value):
    words = normalize_label(value)
    return (
        len(value) <= 75 and not any(c.isdigit() for c in value)
        and not EMAIL.search(value) and not LINK.search(value)
        and (words in LABEL_KINDS or any(word in words.split() for word in (
            "addresses", "relatives", "associates", "phones", "emails", "properties",
            "records", "licenses", "results", "summary", "employment", "education",
        )))
    )


def rendered_cells(page, records, unresolved, tables, columns):
    if not tables:
        tables.append(make_table(page, columns, "Source CSV (rendered)", 0, 0))
    text_fields(page, records, unresolved)
    # Older rectangular rows are rendered as label/value lines by the loader.
    # They cannot establish original CSV field byte coordinates.
    recovered = {}
    for line in page.text.splitlines():
        label, separator, value = line.partition(": ")
        if separator and label in columns and label not in recovered:
            recovered[label] = value
    cells = [recovered.get(col) for col in columns]
    tables[-1]["rows"].append({
        "locator": page.locator(0, len(page.text)), "raw": cells,
        "values": [typed_value(source_kind(col), value) if value is not None else None
                   for col, value in zip(columns, cells)],
        "role": "rendered_record",
    })


def extract(source):
    """Project private review candidates; coordinates address the supplied source version."""
    records, unresolved, tables = [], [], []
    pages = [Page(source, record) for record in source["pages"]]
    if source["loader"] == "csv":
        csv_body(source, pages, records, unresolved, tables)
    elif source["loader"] in {"text", "markdown", "pdf", "html"}:
        state = {}
        for page in pages:
            text_fields(page, records, unresolved, state)
    return {"records": records, "unresolved": unresolved, "tables": tables}
