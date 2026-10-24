"""Retain exclusive provider intents and outcomes for one document generation.

Inputs: generation-owned file ports and bounded provider requests. Outputs:
validated cached values or a single new operation. Effects: immutable intent,
budget and outcome files plus the supplied provider call. Use instead of retrying
unknown model outcomes; no clock expiry grants another paid request.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from uuid import uuid4

from server.analysis.ai_context import ContextInvalid


class ProviderOutcomeUnknown(ContextInvalid):
    """Preserve an observed unknown lease outcome even if its owner finishes later.

    Inputs: journal failure message. Output: typed terminal observation. Effects:
    none. Callers must propagate it without publishing fallback stage metadata.
    """


class DocumentProviderJournal:
    """Bind provider calls to one exact retained document generation.

    Inputs: stable source/request, path/write ports and source-wide call ceiling.
    Outputs: journal instance. Effects: none until execute. The caller owns the
    authorized generation root; this class introduces no database or credential.
    """

    def __init__(
        self,
        source: dict,
        request_id: str,
        path: Callable,
        write: Callable,
        maximum: int,
    ):
        self.binding = {"source": source, "request_id": request_id}
        self.path = path
        self.write = write
        self.maximum = maximum

    def _read(self, path) -> dict:
        """Read one bounded immutable journal record and verify its source binding.

        Inputs: generation-owned path. Output: record. Effects: file read only;
        malformed or foreign checkpoints never authorize a provider request.
        """
        if (
            path.is_symlink()
            or not path.is_file()
            or path.stat().st_size > 32 * 1024 * 1024
        ):
            raise ContextInvalid("document provider checkpoint is unavailable")
        value = json.loads(path.read_bytes())
        if not isinstance(value, dict) or any(
            value.get(k) != v for k, v in self.binding.items()
        ):
            raise ContextInvalid("document provider checkpoint source differs")
        return value

    def _save(self, path, fields: dict, *, exclusive=False):
        """Persist a source-bound intent/outcome using the owning atomic writer.

        Inputs: generation path, safe JSON fields and exclusivity. Output: ref.
        Effects: durable additive write; no existing record is replaced or removed.
        """
        value = {**self.binding, **fields}
        return self.write(
            path,
            json.dumps(
                value, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode(),
            require_new=exclusive,
        )

    def execute(
        self, kind: str, request: dict, operation: Callable, validate: Callable
    ):
        """Reuse a completed request or exclusively reserve one bounded provider call.

        Inputs: scan/tag or embedding request, operation and output validator.
        Output: validated value. Effects: durable lease/budget before I/O and
        durable outcome afterward. A missing or unknown response blocks replay;
        even a failed response requires reconciliation instead of automatic spend.
        """
        if kind not in {"scan-tag", "embedding"}:
            raise ContextInvalid("unknown document provider operation")
        key = hashlib.sha256(
            json.dumps(
                request, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode()
        ).hexdigest()
        intent_path = self.path(f"provider-{kind}-{key}.intent.json")
        outcome_path = self.path(f"provider-{kind}-{key}.outcome.json")
        if intent_path.exists():
            intent = self._read(intent_path)
            if intent.get("request") != request or intent.get("kind") != kind:
                raise ContextInvalid("document provider intent differs")
            if not outcome_path.exists():
                raise ProviderOutcomeUnknown(
                    "document provider outcome is unknown; reconcile before another model call"
                )
            outcome = self._read(outcome_path)
            if outcome.get("intent_ref") != intent_path.as_uri() or outcome.get(
                "owner"
            ) != intent.get("owner"):
                raise ContextInvalid("document provider outcome lease differs")
            if outcome.get("status") == "unknown":
                raise ProviderOutcomeUnknown(
                    "document provider outcome is failed or unknown; reconciliation is required"
                )
            if outcome.get("status") != "complete":
                raise ContextInvalid(
                    "document provider outcome is failed or unknown; reconciliation is required"
                )
            if outcome.get("budget_name") not in {
                f"provider-budget-{slot}.json" for slot in range(1, self.maximum + 1)
            }:
                raise ContextInvalid("document provider budget reference is invalid")
            budget = self._read(self.path(outcome["budget_name"]))
            if (
                budget.get("intent_ref") != intent_path.as_uri()
                or budget.get("owner") != intent["owner"]
            ):
                raise ContextInvalid("document provider budget differs")
            value = outcome["value"]
            validate(value)
            return value
        owner = str(uuid4())
        try:
            self._save(
                intent_path,
                {"kind": kind, "request": request, "owner": owner},
                exclusive=True,
            )
        except FileExistsError:
            raise ProviderOutcomeUnknown(
                "another document provider lease exists; read its outcome before retry"
            ) from None
        budget_name = None
        for slot in range(1, self.maximum + 1):
            name = f"provider-budget-{slot}.json"
            try:
                self._save(
                    self.path(name),
                    {"intent_ref": intent_path.as_uri(), "owner": owner, "slot": slot},
                    exclusive=True,
                )
                budget_name = name
                break
            except FileExistsError:
                continue
        if budget_name is None:
            raise ContextInvalid(
                "document durable provider budget is exhausted; no request was sent"
            )
        common = {
            "intent_ref": intent_path.as_uri(),
            "owner": owner,
            "budget_name": budget_name,
        }
        try:
            value = operation()
        except Exception as error:
            self._save(
                outcome_path,
                {**common, "status": "unknown", "error_type": type(error).__name__},
            )
            raise
        try:
            validate(value)
        except Exception as error:
            self._save(
                outcome_path,
                {**common, "status": "failed", "error_type": type(error).__name__},
            )
            raise
        self._save(outcome_path, {**common, "status": "complete", "value": value})
        return value

    def consumed(self) -> int:
        """Count source-bound reserved provider slots, including unknown outcomes.

        Inputs: this generation's journal. Output: conservative call count.
        Effects: bounded file reads; never equate a missing response with no spend.
        """
        return sum(
            self.path(f"provider-budget-{slot}.json").exists()
            for slot in range(1, self.maximum + 1)
        )

    def completed(self, kind: str, request: dict, validate: Callable):
        """Read a completed batch without reserving a call when a checkpoint is missing.

        Inputs: exact request and validator. Output: proven retained value.
        Effects: journal reads only. Use when verifying an aggregate embedding
        checkpoint so a malformed cache can never start paid inference.
        """
        key = hashlib.sha256(
            json.dumps(
                request, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode()
        ).hexdigest()
        if (
            not self.path(f"provider-{kind}-{key}.intent.json").exists()
            or not self.path(f"provider-{kind}-{key}.outcome.json").exists()
        ):
            raise ContextInvalid(
                "completed document provider batch has no durable intent/outcome"
            )
        return self.execute(
            kind,
            request,
            lambda: (_ for _ in ()).throw(
                ContextInvalid(
                    "provider execution is forbidden while reading a checkpoint"
                )
            ),
            validate,
        )

    def pending(self, kind: str, request: dict) -> bool:
        """Identify an in-flight or unknown provider outcome without acquiring its lease.

        Inputs: exact source-bound request. Output: whether completion is unknown.
        Effects: bounded journal reads only. Use before publishing optional
        unavailable labels so a concurrent confirmed response cannot be displaced.
        """
        key = hashlib.sha256(
            json.dumps(
                request, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode()
        ).hexdigest()
        intent_path = self.path(f"provider-{kind}-{key}.intent.json")
        outcome_path = self.path(f"provider-{kind}-{key}.outcome.json")
        if not intent_path.exists():
            return False
        intent = self._read(intent_path)
        if intent.get("request") != request or intent.get("kind") != kind:
            raise ContextInvalid("document provider pending request differs")
        if not outcome_path.exists():
            return True
        outcome = self._read(outcome_path)
        if outcome.get("intent_ref") != intent_path.as_uri() or outcome.get(
            "owner"
        ) != intent.get("owner"):
            raise ContextInvalid("document provider pending lease differs")
        return outcome.get("status") == "unknown"
