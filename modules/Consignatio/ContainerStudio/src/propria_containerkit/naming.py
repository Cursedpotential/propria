"""Container and package names: Matt's template as data, the name guard, and template suggestions with explicit gaps.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studioproc: "Fix the process that makes the listing")_

Matt's template (OWNER-ANSWERS-20261116.md C4, example ``SMS-K_KINZEL`` / ``SMS-KK-8102689630-021825``; 2026-11-16 10:27
"use the account and date"; 10:29 replace ``.`` with ``_``; 10:30 names must never break a file system):

* container ``<SOURCE>-<holder first initial>_<HOLDER LAST NAME>``;
* package, and the package's folder, ``<SOURCE>-<holder initials>-<account or device identifier>-<date MMDDYY>``.

The template lives in ``name_templates.json`` beside this module (the one place it is kept). ``suggest_names`` fills it
from detector metadata (holder from the device or account, the identifier, the date); an input it cannot find is
listed in ``gaps`` and the name stays empty, never guessed. Matt edits every name at approval. ``check_name`` is the
guard every new or changed name passes, on the server here and on the approval page (``nameProblem`` in
``studio-proposals.ts`` mirrors it): only ``A-Z a-z 0-9 _ -``, at most ``MAX_LENGTH`` characters, and no name equal to
another container's or package's name ignoring case (``name_collisions``).

Detectors only detect (HARD RULE, ``docs/OWNER-RULES.md`` top): the inputs read here are detector metadata (headers,
account signals, dates); nothing is split, extracted or normalized to make a name.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from importlib import resources
from zoneinfo import ZoneInfo

from .metadata_paths import is_metadata_path

NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")
_NOT_ALLOWED = re.compile(r"[^A-Za-z0-9_-]")


@lru_cache(maxsize=1)
def templates() -> dict:
    """The naming template data (``name_templates.json``), read once. Output: the parsed JSON object. Pure after load."""
    text = resources.files("propria_containerkit").joinpath("name_templates.json").read_text(encoding="utf-8")
    return json.loads(text)


MAX_LENGTH = int(templates()["max_length"])


def name_problem(value) -> str | None:
    """Why a typed name is refused, in Matt's words, or None when it is usable. Pure.

    Input: the name as typed. Output: None, or one sentence naming the problem (empty, too long, or which characters
    are not allowed). Surrounding spaces are not trimmed away silently: a name with a space is refused like any other
    character outside ``A-Z a-z 0-9 _ -``.
    """
    if not isinstance(value, str) or not value:
        return "Type a name."
    if len(value) > MAX_LENGTH:
        return f"Up to {MAX_LENGTH} characters (this one has {len(value)})."
    if not NAME_PATTERN.match(value):
        bad = sorted(set(_NOT_ALLOWED.findall(value)))
        shown = ", ".join("space" if c == " " else repr(c) for c in bad)
        return f"Only letters, digits, '_' and '-' are allowed; not {shown}. Use '_' in place of '.'."
    return None


def check_name(value, what: str = "name") -> str:
    """Return a name that passes the guard, or raise MembershipError 422 ``invalid_name`` with the reason.

    Inputs: the name and what it names (``container``, ``package``) for the message. Output: the name, unchanged.
    Never rewrites a name: what Matt typed is used exactly, or refused. Pure.
    """
    from .membership import MembershipError  # membership imports this module; import here to avoid a cycle

    problem = name_problem(value)
    if problem:
        raise MembershipError("invalid_name", f"The {what} name {value!r} cannot be used: {problem}", 422,
                              name=value, what=what, reason=problem)
    return value


def name_collisions(ws, name: str, kind: str, exclude: frozenset[str] | set[str] = frozenset()) -> list[dict]:
    """Every working container (``kind`` 'container') or adopted package ('package') already called ``name``
    ignoring case (read-only).

    Inputs: the workspace, the name, the kind of record it names, and the IDs being renamed (left out, so renaming
    ``a`` to ``A`` is allowed). Output: ``[{kind, id, name}]``. Reads ``cs_container`` working rows or ``cs_package``
    adopted rows. Two names that differ only in case collide on a case-insensitive file system.
    """
    key = name.casefold()
    if kind == "container":
        rows = ws._query("SELECT unit_id, label AS name FROM cs_container WHERE record_kind = 'working';") or []
    else:
        rows = ws._query("SELECT unit_id, group_key AS name FROM cs_package WHERE (owner_container_id ?? '') != '';") \
            or []
    return [{"kind": kind, "id": row["unit_id"], "name": row["name"]} for row in rows
            if row.get("unit_id") not in exclude and isinstance(row.get("name"), str) and row["name"].casefold() == key]


def home_folder_name(_container_id: str, label: str) -> str:
    """Use the approved label once when creating a Cell in the existing Propria Cells library."""
    from .membership import MembershipError

    name = check_name(label, "container")
    if is_metadata_path(name) or _windows_device_name(name):
        raise MembershipError("invalid_name", f"The Cell folder name {name!r} is reserved", 422)
    return name


def _windows_device_name(name: str) -> bool:
    return bool(re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])", name))


def safe_folder_name(label) -> str:
    """A package's label as a folder name: the label itself when it passes ``check_name``, else made safe by
    ``segment`` (``+19062044529`` -> ``19062044529``; ``.`` and other characters become ``_``). A name Matt typed was
    already held to ``check_name`` exactly (``membership.package_folder``), so only a detector's label is made safe
    here. Raises MembershipError 422 ``invalid_name`` when nothing usable is left. Pure.
    """
    if name_problem(label) is None:
        return label
    safe = segment(label if isinstance(label, str) else None)
    if safe and len(safe) > MAX_LENGTH:
        safe = safe[:MAX_LENGTH].rstrip("_-")
    return check_name(safe or label, "package")


AI_CHAT_SERVICES = ("chatgpt", "claude", "gemini", "perplexity", "qwen", "venice")  # detectors.ai_chat.PLATFORMS


def chat_service_path(definition: dict) -> dict | None:
    """Where an AI-chat package sits inside its container home, above its own folder: ``<service>/<account>``.

    Matt's rulings (OWNER-RULES 2026-11-13, 2026-11-18 08:54-08:55, 2026-11-23 08:36 and 17:05, relayed by the
    coordinator 2026-11-23): one "AI Chats" container; inside it packages sit under service then account folders,
    ``<container home>/<service>/<account>/<package name>/``. Input: a package definition. Output: None for a package
    that is not an AI chat (no service path), else ``{path, service, account, account_known}``: the service is the
    detector's ``identity.platform``, else the platform a format ID starts with (``chatgpt_official_json`` ->
    ``chatgpt``); the account is ``identity.account`` made safe (``account_identifier``: an e-mail's part before
    ``@``). An unknown account leaves the service folder alone (``account_known`` False, said in the result); an
    unknown service gives no service path. Pure.
    """
    identity = definition.get("identity") or {}
    fmt = definition.get("package_format") or (identity.get("fingerprint") or {}).get("format") \
        or identity.get("format") or ""
    platform = identity.get("platform")
    service = platform if platform in AI_CHAT_SERVICES else next(
        (s for s in AI_CHAT_SERVICES if fmt.startswith(s + "_")), None)
    if definition.get("kind") != "ai_conversation" and service is None:
        return None
    if service is None:
        return None
    account = account_identifier(identity.get("account"))
    path = f"{service}/{account}" if account else service
    return {"path": path, "service": service, "account": account, "account_known": bool(account)}


def package_folder_name(name: str, taken, parent: str | None = None, *, dated: bool = False) -> str:
    """Assign new package folders with human-readable names and refuse path conflicts."""
    from .membership import MembershipError

    folder = name if dated else safe_folder_name(name)
    full = f"{parent}/{folder}" if parent else folder
    key = full.casefold()
    used = {str(item).casefold() for item in taken if item}
    if (any(key == item or key.startswith(item + "/") or item.startswith(key + "/") for item in used)
            or is_metadata_path(full) or any(_windows_device_name(part) for part in full.split("/"))):
        raise MembershipError("duplicate_package_folder", f"The Package folder {full!r} is unavailable", 409,
                              folder=full)
    return full


def dated_package_layout(definition: dict, approved_label: str = "") -> tuple[str, dict[str, str]] | None:
    """Return a date folder and exact destination names for a recognized whole-file backup."""
    identity = definition.get("identity") or {}
    fmt = (definition.get("package_format") or identity.get("format")
           or (identity.get("fingerprint") or {}).get("format") or "")
    members = {m["path"]: m.get("role") for m in definition.get("members") or [] if m.get("path")}
    backup_formats = {"smsbackuprestore_sms_xml", "smsbackuprestore_calls_xml",
                      "smsbackuprestore_xml", "callsbackuprestore_xml"}
    if fmt in backup_formats or "sms_backup_xml" in members.values():
        originals = [p for p, role in members.items() if role == "sms_backup_xml"]
        if not originals:
            originals = [p for p in members if p.lower().endswith(".xml")]
        if len(originals) != 1 or any(role != "attachment" for p, role in members.items() if p not in originals):
            return None
        original = originals[0]
        name = original.rsplit("/", 1)[-1]
        stamp = re.fullmatch(r"(?:sms|calls?)[-_](\d{8})[-_ ]?(\d{6})\.xml", name, re.IGNORECASE)
        if not stamp:
            return None
        try:
            moment = datetime.strptime("".join(stamp.groups()), "%Y%m%d%H%M%S")
        except ValueError:
            return None
        paths = {original: "Original.xml"}
        for path in members.keys() - {original}:
            parts = path.split("/")
            index = next((i + 1 for i, value in enumerate(parts[:-1]) if value.casefold() == "attachments"),
                         len(parts) - 1)
            paths[path] = "Attachments/" + "/".join(parts[index:])
        return moment.strftime("%Y-%m-%d %H%M%S"), paths
    chat = chat_service_path(definition)
    if chat and chat["service"] == "chatgpt" and len(members) == 1:
        original = next(iter(members))
        if not original.lower().endswith(".zip"):
            return None
        named_date = re.fullmatch(r"Export[-_ ](\d{4}-\d{2}-\d{2})", approved_label, re.IGNORECASE)
        value = named_date[1] if named_date else identity.get("export_date")
        try:
            date = datetime.strptime(str(value), "%Y-%m-%d").date()
        except ValueError:
            return None
        return f"Export {date.isoformat()}", {original: "Original.zip"}
    return None


def check_unique(ws, name: str, what: str, *, kind: str, exclude: frozenset[str] | set[str] = frozenset()) -> None:
    """Raise MembershipError 409 ``name_taken`` when another record of ``kind`` already has ``name`` ignoring case.

    This is the early check that gives the helpful message before anything is staged. The authority is the database:
    the unique ``name_key`` indexes (``workspace.NAME_KEY_DDL``) refuse a name another process took after this read,
    and ``MembershipStore._name_taken`` maps that refusal to the same 409 (task surrealfix, Claude Code · Opus 5.5 ·
    2026-11-16).
    """
    from .membership import MembershipError

    hits = name_collisions(ws, name, kind, exclude)
    if hits:
        raise MembershipError("name_taken", f"The {what} name {name!r} is already used by {hits[0]['kind']} "
                              f"{hits[0]['id']} ({hits[0]['name']!r}); names must differ by more than letter case",
                              409, name=name, taken_by=hits)


# -- template inputs ---------------------------------------------------------------------------------------------
def segment(value: str | None) -> str | None:
    """One template part made file-system safe: ``.`` and every other character outside ``A-Za-z0-9_-`` become ``_``.

    Matt, 10:29: replace ``.`` with ``_``. Runs of ``_`` collapse and edge ``_``/``-`` are trimmed. None for an empty
    result. Pure.
    """
    if not value:
        return None
    out = re.sub(r"_+", "_", _NOT_ALLOWED.sub("_", value.strip())).strip("_-")
    return out or None


def account_identifier(account: str | None) -> str | None:
    """The identifier part for an account: an e-mail's part before ``@``, made safe (``matt.salemnet@gmail.com`` ->
    ``matt_salemnet``); any other account value made safe as it is. Pure."""
    if not account:
        return None
    local = account.split("@", 1)[0] if "@" in account else account
    return segment(local)


def device_identifier(number: str | None) -> str | None:
    """The identifier part for a phone: its digits, without the North American ``1`` country code
    (``+18102689630`` -> ``8102689630``, Matt's C4 example). Pure."""
    digits = re.sub(r"\D", "", number or "")
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits or None


def date_mmddyy(value) -> str | None:
    """The date part, ``MMDDYY``, from an ISO date (``2025-12-20``), an ISO timestamp, or epoch milliseconds (SMS
    Backup & Restore ``backup_date``). Timestamps are read in ``date_timezone`` of the template data. None when the
    value is not a date. Pure."""
    if value in (None, ""):
        return None
    tz = ZoneInfo(templates().get("date_timezone") or "UTC")
    try:
        if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
            number = float(value)
            seconds = number / 1000 if number > 1e11 else number
            moment = datetime.fromtimestamp(seconds, tz=timezone.utc).astimezone(tz)
        elif isinstance(value, str) and len(value) == 10:
            moment = datetime.strptime(value, "%Y-%m-%d")
        else:
            moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if moment.tzinfo is not None:
                moment = moment.astimezone(tz)
    except (ValueError, OverflowError, OSError):
        return None
    return moment.strftime("%m%d%y")


def holder_parts(holder: str | None) -> dict | None:
    """``{first_initial, last, initials}`` from a person's full name (``Katrina Kinzel`` -> ``K``, ``KINZEL``,
    ``KK``); None when the name has fewer than two words. Pure."""
    words = [w for w in re.split(r"\s+", holder or "") if w]
    if len(words) < 2:
        return None
    first, last = segment(words[0]), segment(words[-1])
    if not first or not last:
        return None
    return {"first_initial": first[0].upper(), "last": last.upper(), "initials": (first[0] + last[0]).upper()}


@lru_cache(maxsize=1)
def _people() -> dict:
    """The owner-confirmed people map (``providers/sms_backup/people.json``): numbers and accounts per person."""
    text = resources.files("propria_containerkit.providers.sms_backup").joinpath("people.json").read_text(
        encoding="utf-8")
    return json.loads(text)


def holder_for(*, account: str | None = None, number: str | None = None) -> str | None:
    """Whose account or phone number this is, from the people map; None when the map does not name it. Pure."""
    data = _people()
    if account:
        for person, accounts in (data.get("accounts") or {}).items():
            if account.casefold() in {a.casefold() for a in accounts}:
                return person
    if number:
        wanted = device_identifier(number)
        for person, numbers in (data.get("people") or {}).items():
            if wanted and wanted in {device_identifier(n) for n in numbers}:
                return person
    return None


def source_kind(package: dict, container: dict | None = None) -> str | None:
    """Which naming source a candidate package belongs to: ``ai_chat``, ``sms_backup`` or its container's provider.

    Inputs: the candidate package row (``kind``, ``payload.identity``) and its candidate container row (``provider``).
    Pure.
    """
    payload = package.get("payload") or package
    identity = payload.get("identity") or {}
    if (package.get("kind") or payload.get("kind")) == "ai_conversation":
        return "ai_chat"
    fmt = ((identity.get("fingerprint") or {}).get("format")) or ""
    # Candidates detected before the 2026-11-22 format ID rename carry the retired IDs (the last two).
    if fmt in ("smsbackuprestore_sms_xml", "smsbackuprestore_calls_xml", "smsbackuprestore_xml", "callsbackuprestore_xml"):
        return "sms_backup"
    return (container or {}).get("provider")


def name_inputs(package: dict, container: dict | None = None) -> dict:
    """The template inputs a candidate package's detector metadata gives, each with where it came from.

    Inputs: the candidate package row and its candidate container row. Output: ``{source_kind, platform, holder,
    holder_basis, identifier, identifier_basis, date, date_basis}``; a value the metadata does not give is None.
    Holder: the package's ``identity.holder``, the container's ``metadata.person`` (SMS person sets), or the people
    map entry for the account or the one owner number. Identifier: the account (``identity.account``) or the one
    owner number. Date: ``identity.export_date`` or the backup header's ``backup_date``. Several owner numbers or an
    unknown person stay None (a gap). Pure.
    """
    payload = package.get("payload") or package
    identity = payload.get("identity") or {}
    meta = ((container or {}).get("payload") or {}).get("metadata") or (container or {}).get("metadata") or {}
    kind = source_kind(package, container)
    out = {"source_kind": kind, "platform": identity.get("platform"), "holder": None, "holder_basis": None,
           "identifier": None, "identifier_basis": None, "date": None, "date_basis": None}
    account = identity.get("account")
    numbers = sorted(set(identity.get("owner_numbers") or meta.get("sms_owner_numbers") or []))
    if account:
        out["identifier"], out["identifier_basis"] = account, "identity.account"
    elif len(numbers) == 1:
        out["identifier"], out["identifier_basis"] = numbers[0], "owner_number"
    if identity.get("holder"):
        out["holder"], out["holder_basis"] = identity["holder"], "identity.holder"
    elif meta.get("person") and meta.get("person") != "undetermined":
        out["holder"], out["holder_basis"] = meta["person"], "container.metadata.person"
    else:
        person = holder_for(account=account, number=numbers[0] if len(numbers) == 1 else None)
        if person:
            out["holder"], out["holder_basis"] = person, "people.json"
    header = identity.get("header") or {}
    if identity.get("export_date"):
        out["date"], out["date_basis"] = identity["export_date"], identity.get("export_date_basis") or "identity.export_date"
    elif isinstance(header, dict) and header.get("backup_date"):
        out["date"], out["date_basis"] = header["backup_date"], "header.backup_date"
    return out


def suggest_names(inputs: dict) -> dict:
    """Fill Matt's template from ``name_inputs``; a missing input is a gap and its name stays None (never a guess).

    Input: the ``name_inputs`` result (or the same keys supplied by a caller). Output: ``{container: {value, gaps},
    package: {value, gaps}, template: {container, package}, inputs}``. Each value passes ``check_name`` when it is
    not None. Pure.
    """
    data = templates()
    kind = inputs.get("source_kind")
    source = (data.get("sources") or {}).get(kind or "")
    gaps_c: list[str] = []
    code = None
    if source is None:
        gaps_c.append(f"no naming template for source kind {kind!r}")
    elif source.get("code"):
        code = source["code"]
    elif source.get("code_from") == "platform":
        code = (segment(inputs.get("platform")) or "").upper() or None
        if not code or code == "UNKNOWN":
            code = None
            gaps_c.append("source platform")
    holder = holder_parts(inputs.get("holder"))
    if not holder:
        gaps_c.append("holder (whose device or account; first and last name)")
    gaps_p = list(gaps_c)
    ident_kind = (source or {}).get("identifier")
    identifier = (device_identifier(inputs.get("identifier")) if ident_kind == "device_number"
                  else account_identifier(inputs.get("identifier")))
    if not identifier:
        gaps_p.append("account" if ident_kind == "account" else "device number")
    date = date_mmddyy(inputs.get("date"))
    if not date:
        gaps_p.append("date")
    container = package = None
    if not gaps_c:
        container = data["container"].format(SOURCE=code, HOLDER_FIRST_INITIAL=holder["first_initial"],
                                             HOLDER_LAST=holder["last"])
    if not gaps_p:
        package = data["package"].format(SOURCE=code, HOLDER_INITIALS=holder["initials"], IDENTIFIER=identifier,
                                         DATE_MMDDYY=date)
    for value, gaps in ((container, gaps_c), (package, gaps_p)):
        if value and name_problem(value):
            gaps.append(name_problem(value))
    return {"container": {"value": container if container and not name_problem(container) else None, "gaps": gaps_c},
            "package": {"value": package if package and not name_problem(package) else None, "gaps": gaps_p},
            "template": {"container": data["container"], "package": data["package"]}, "inputs": inputs}


def suggest_for_package(ws, package_id: str) -> dict:
    """``suggest_names`` for one candidate package, reading its row and its candidate container's row (read-only).

    Output: the suggestion, or ``{container: {value: None, gaps: ['unknown package']}, ...}`` when the package is not
    in the workspace.
    """
    row = ws.get_package(package_id)
    if not row:
        missing = {"value": None, "gaps": [f"unknown package {package_id}"]}
        return {"container": missing, "package": missing, "template": {}, "inputs": {}}
    container = ws._read("cs_container", row.get("container_id") or "") if row.get("container_id") else None
    return suggest_names(name_inputs(row, container))
