"""Seed alias-table.csv (the one editable alias source) from master-contacts.csv plus the registry aliases.

Byline: Claude Code · Opus 5.5 · 2026-11-30 (Stele TASK-21). Run once; afterwards the owner edits alias-table.csv and
reloads it with ``identity_registry_to_surreal.py --alias-csv``. Rules (owner 2026-11-30 12:04-12:17):
- every named contact is a person, its saved name the identity; its numbers and emails are aliases; unnamed numbers
  stay plain numbers (no placeholder people); T-Mobile blocks and short codes are class ``system``, not people;
- dedup only by a shared number (the sheet is already merged by number); names on the same number are one person;
- two contacts with the same name are different people: each keeps its own person, the name gets its number (or email)
  appended, and a merge candidate is written only for a same full name in the same area code (never a first name
  alone, never across area codes); every Brandi is listed as unsure for the owner;
- Matt Salem and Katrina Kinzel are the registry people ("Matthew S. Salem", "Katrina Kinzel") with every registry
  alias and period.

Usage: alias_table_from_contacts.py MASTER_CSV REGISTRY_JSON OUT_CSV UNSURE_CSV
REGISTRY_JSON is ``SELECT record::id(in) AS key, out.name AS person, raw_value, source_kind, state, valid_from,
valid_to, period_stated, basis FROM identifies`` from reference/case.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict

COLUMNS = ["alias_id", "person", "kind", "raw_value", "platform", "account_scope", "label", "organization", "class",
           "valid_from", "valid_to", "confidence", "state", "source", "notes"]
PARTIES = {"matt salem": "Matthew S. Salem", "katrina kinzel": "Katrina Kinzel"}


def party(value: str) -> str:
    """The SBV party rule (fn::sbr_party), so CSV keys equal the identifier keys messages mint."""
    t = value.strip().lower()
    if "@" in t:
        return t
    d = re.sub(r"[^0-9]", "", t)
    if not d:
        return t
    if len(d) == 10:
        return "+1" + d
    if len(d) == 11 and d.startswith("1"):
        return "+" + d
    return "+" + d if t.startswith("+") else d


def kind_of(norm: str) -> str:
    if "@" in norm:
        return "email"
    return "short_code" if len(norm) <= 6 else "phone"


def name_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def area(norm: str) -> str:
    return norm[2:5] if norm.startswith("+1") and len(norm) == 12 else ""


def main(master: str, registry: str, out: str, unsure_out: str) -> int:
    rows = list(csv.DictReader(open(master, encoding="utf-8-sig")))
    aliases: list[dict] = []
    unsure: list[dict] = []
    contacts = []
    for n, row in enumerate(rows, start=2):
        names = [x.strip() for x in row["names_seen"].split("|") if x.strip()]
        phones = [p.strip() for p in row["phones"].split("|") if p.strip()]
        truncated = [p for p in phones if "more)" in p]
        phones = [p.split(" ...")[0].strip() for p in phones if p.strip() and "more)" not in p]
        emails = [e.strip() for e in row["emails"].split("|") if e.strip()]
        system = row["type"] == "carrier/system"
        party_name = PARTIES.get(row["person"].strip().lower()) or (PARTIES.get(names[0].lower()) if names else None)
        contacts.append({"row": n, "names": names, "phones": [party(p) for p in phones], "raw_phones": phones,
                         "emails": emails, "org": row["organization"], "system": system, "party": party_name,
                         "source": row["sources"], "truncated": bool(truncated)})
        if truncated:
            unsure.append({"kind": "truncated_numbers", "detail": f"row {n} {names}: the sheet lists only some numbers ({row['phones']})"})

    # Person names: the party, else the first saved name; same name twice -> each gets its number or email appended.
    by_name = defaultdict(list)
    for c in contacts:
        if not c["party"] and not c["system"] and c["names"]:
            by_name[name_key(c["names"][0])].append(c)
    for group in by_name.values():
        for c in group:
            first = c["names"][0]
            c["person"] = first if len(group) == 1 else f"{first} ({(c['phones'] or c['emails'] or ['row ' + str(c['row'])])[0]})"
        multi = len(group) > 1 and len(group[0]["names"][0].split()) > 1
        if multi:
            for i, a in enumerate(group):
                for b in group[i + 1:]:
                    aa, bb = {area(p) for p in a["phones"]}, {area(p) for p in b["phones"]}
                    if not a["phones"] or not b["phones"] or aa & bb:
                        unsure.append({"kind": "merge_candidate", "detail": f"same name {a['names'][0]!r}: "
                                       f"{a['person']} {a['raw_phones']} / {b['person']} {b['raw_phones']}"})
    for c in contacts:
        if any("brandi" in name.lower() for name in c["names"]):
            unsure.append({"kind": "brandi", "detail": f"{c.get('person')} saved as {c['names']} at {c['raw_phones']}"})

    for c in contacts:
        person = c["party"] or ("" if c["system"] else c.get("person", ""))
        label = c["names"][0] if c["names"] else ""
        for value, norm in zip(c["raw_phones"], c["phones"], strict=True):
            kind = kind_of(norm)
            cls = "system" if c["system"] or kind == "short_code" else ("person_line" if person else "unknown")
            aliases.append({"alias_id": f"{kind}:{norm}", "person": "" if cls == "system" else person, "kind": kind,
                            "raw_value": value, "label": label + (" (system)" if cls == "system" and "system" not in label.lower() else ""),
                            "organization": c["org"], "class": cls, "state": "from_contacts",
                            "source": c["source"], "notes": " | ".join(c["names"][1:])})
        for email in c["emails"]:
            aliases.append({"alias_id": f"email:{party(email)}", "person": person, "kind": "email", "raw_value": email,
                            "label": label, "organization": c["org"], "class": "person_line" if person else "unknown",
                            "state": "from_contacts", "source": c["source"]})
        if person and not c["system"]:
            for name in c["names"]:
                aliases.append({"alias_id": f"name:{name_key(name)}:{name_key(person)}", "person": person,
                                "kind": "name", "raw_value": name, "label": name, "class": "person_line",
                                "state": "from_contacts", "source": c["source"]})

    for r in json.load(open(registry, encoding="utf-8"))[0]["result"]:
        kind, norm = r["key"]
        aliases.append({"alias_id": f"{kind}:{norm}:registry:{r['valid_from'] or 'open'}", "person": r["person"],
                        "kind": kind, "raw_value": r["raw_value"], "label": r["person"], "class": "person_line",
                        "valid_from": r["valid_from"] or "", "valid_to": r["valid_to"] or "",
                        "state": r["state"], "source": "registry", "notes": " | ".join(
                            x for x in (r.get("period_stated") or "", r.get("basis") or "") if x)})

    seen, final = set(), []
    for a in aliases:
        if a["alias_id"] in seen:
            continue
        seen.add(a["alias_id"])
        final.append({k: a.get(k, "") for k in COLUMNS})
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(final)
    with open(unsure_out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "detail"])
        w.writeheader()
        w.writerows(unsure)
    print(json.dumps({"aliases": len(final), "persons": len({a["person"] for a in final if a["person"]}),
                      "unsure": len(unsure)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:5]))
