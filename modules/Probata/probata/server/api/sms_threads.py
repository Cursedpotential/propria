"""SBV's thread key in Python, for the DuckDB thread list, so a key picked from the list is the key SBV's copy selects.

Byline: Claude Code · Opus 5.5 · 2026-12-02 (Stele TASK-299 part C). DuckDB (template ``sms_xml_threads`` on duckdb-elt) groups
a backup's records by raw address and MMS addrs; this applies SBV's own rule to each group and merges groups with the same key:
- ``normalize`` is ``normalizePhoneNumber`` (modules/forks/sbv/internal/utils.go);
- the record address is ``convertSMSEntry`` / ``convertMMSEntry`` (internal/parser.go): an MMS with 3 or more distinct
  normalized addrs uses them sorted and joined with ","; otherwise the normalized address;
- the key is ``smsaddress.ConversationKey`` (pkg/smsaddress/keys.go) over that address.
"""

from __future__ import annotations

import html
import re
from typing import Any

_NOT_ADDRESS = {"", "null", "insert-address-token"}


def normalize(number: str) -> str:
    """normalizePhoneNumber: digits only; +1 for 10 digits and + for 11 starting with 1 when there was no +."""
    if not number:
        return ""
    digits = re.sub(r"[^0-9]", "", number)
    if not digits:
        return ""
    if not number.startswith("+"):
        if len(digits) == 10:
            return "+1" + digits
        if len(digits) == 11 and digits[0] == "1":
            return "+" + digits
        return digits
    return "+" + digits


def party(address: str) -> str:
    """smsaddress.Party."""
    t = address.strip().lower()
    if "@" in t:
        return t
    d = re.sub(r"[^0-9]", "", t)
    if not d:
        return t
    if len(d) == 10:
        return "+1" + d
    if len(d) == 11 and d.startswith("1"):
        return "+" + d
    if t.startswith("+"):
        return "+" + d
    return d


def join_parties(addresses: list[str], own: set[str]) -> str:
    """smsaddress.JoinParties."""
    parties = sorted({party(a) for a in addresses if a not in _NOT_ADDRESS} - own)
    return "~".join(parties) if parties else "self"


def conversation_key(address: str, addresses: list[str], own: set[str]) -> str:
    """smsaddress.ConversationKey."""
    a = address.strip()
    if a.lower().endswith("rcs.google.com"):
        return a.lower()
    if a not in _NOT_ADDRESS:
        return join_parties(a.split("~"), own)
    return join_parties(addresses, own)


def record_key(kind: str, address: str | None, addrs: list[str] | None, own: set[str]) -> tuple[str, str]:
    """The SBV key of one record, and the address SBV stores on it (the thread's participant)."""
    primary = normalize(html.unescape(address or ""))
    if kind == "sms":
        return conversation_key(primary, [primary] if primary else [], own), primary
    normalized = sorted({n for n in (normalize(html.unescape(a)) for a in addrs or []) if n})
    if len(normalized) >= 3:
        primary = ",".join(normalized)
    return conversation_key(primary, normalized, own), primary


def thread_rows(groups: list[tuple[dict[str, Any], dict[str, Any]]], own: set[str]) -> list[dict[str, Any]]:
    """Merge DuckDB's (group, counts) rows into one row per SBV key, largest first, as the API returns them."""
    threads: dict[str, dict[str, Any]] = {}
    for group, counts in groups:
        key, participant = record_key(group["kind"], group.get("address"), group.get("addrs"), own)
        t = threads.setdefault(key, {"thread_key": key, "participants": set(), "names": set(), "sms": 0, "mms": 0,
                                     "first_date": None, "last_date": None})
        t["sms"] += counts["sms"]
        t["mms"] += counts["mms"]
        t["participants"].add(participant)
        for name in counts.get("names") or []:
            if name and name != "(Unknown)":
                t["names"].add(html.unescape(name))
        for field, ms, pick in (("first_date", counts.get("first_ms"), min), ("last_date", counts.get("last_ms"), max)):
            if ms is not None:
                t[field] = ms // 1000 if t[field] is None else pick(t[field], ms // 1000)
    out = [dict(t, participants=sorted(t["participants"]), names=sorted(t["names"])) for t in threads.values()]
    return sorted(out, key=lambda t: (-(t["sms"] + t["mms"]), t["thread_key"]))
