"""The one versioned pack-predicate mapping S5 publishes by (TASK-22).

Byline: Claude Code · Opus 5.5 · 2026-11-29 (moved out of the deleted Brain fork 2026-12-02). The mapping is
``registry/pack-mapping.json``; the worker image copies it and names it in
``PACK_MAPPING_FILE``. Nothing here restates a predicate, record type or table: every rule is read from that file.

A candidate's predicate is namespaced by the domain pack that defines it (``ai_personal_history__asserts``). The run
that produced the candidate may be another pack (the Brain's ``_general`` indexer also emits domain predicates), so
the lookup key is the namespaced predicate itself; the run's pack ID and version stay as extraction provenance. An
unnamespaced predicate is namespaced by its run's pack. A predicate absent from the file is held, never guessed.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from temporalio.exceptions import ApplicationError

MAPPING_ENV = "PACK_MAPPING_FILE"


@dataclass(frozen=True)
class PredicateRule:
    """One mapped predicate: its handoff record type, destination ``namespace/database.table`` and field rules."""

    predicate: str
    record_type: str
    table: str
    fields: Mapping[str, str]

    def field(self, name: str, proposition: Mapping[str, Any]) -> Any:
        """A field's value: a quoted literal (``'denial'``) as written, else the named proposition key, else None."""
        spec = self.fields.get(name)
        if not isinstance(spec, str):
            return None
        if len(spec) >= 2 and spec[0] == spec[-1] == "'":
            return spec[1:-1]
        return proposition.get(spec)


@dataclass(frozen=True)
class PackMapping:
    """The loaded file, pinned by schema version and content digest."""

    version: str
    rules: Mapping[str, PredicateRule]

    def predicate_of(self, candidate: Mapping[str, Any], pack_id: str | None) -> str | None:
        """The candidate's namespaced predicate (fact ``predicate``, relation ``kind``), or None for an entity."""
        payload = candidate.get("payload") or {}
        field = {"fact": "predicate", "relation": "kind"}.get(str(candidate.get("kind")))
        raw = payload.get(field) if field else None
        if not isinstance(raw, str) or not raw:
            return None
        return raw if "__" in raw or not pack_id else f"{pack_id}__{raw}"

    def rule(self, predicate: str | None) -> PredicateRule | None:
        return self.rules.get(predicate) if predicate else None


def load_mapping(env: Mapping[str, str]) -> PackMapping:
    """Read and pin the mapping file ``PACK_MAPPING_FILE`` names; refuse S5 when it is missing or malformed."""
    name = env.get(MAPPING_ENV, "").strip()
    if not name:
        raise ApplicationError(f"S5 requires {MAPPING_ENV}", type="AnalysisPublishInvalid", non_retryable=True)
    try:
        raw = Path(name).read_bytes()
        document = json.loads(raw)
    except (OSError, ValueError):
        raise ApplicationError(f"{MAPPING_ENV} is not a readable JSON file", type="AnalysisPublishInvalid",
                               non_retryable=True) from None
    predicates = document.get("predicates") if isinstance(document, dict) else None
    if not isinstance(predicates, dict) or not predicates:
        raise ApplicationError("The pack mapping has no predicates", type="AnalysisPublishInvalid", non_retryable=True)
    rules = {}
    for predicate, rule in predicates.items():
        if (not isinstance(rule, dict) or not isinstance(rule.get("record_type"), str)
                or not isinstance(rule.get("table"), str) or not isinstance(rule.get("fields", {}), dict)):
            raise ApplicationError(f"The pack mapping rule for {predicate} is malformed", type="AnalysisPublishInvalid",
                                   non_retryable=True)
        rules[predicate] = PredicateRule(predicate, rule["record_type"], rule["table"], dict(rule.get("fields") or {}))
    version = f"{document.get('schemaVersion')}:{hashlib.sha256(raw).hexdigest()[:16]}"
    return PackMapping(version, rules)
