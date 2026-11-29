"""Authenticated single-attempt client for the Holdings producer journal."""

from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
import hashlib
from http.client import HTTPException
from ipaddress import ip_address
import json
import re
import ssl
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener


_BASE = "/holdings/operations"
_CONTRACT_VERSION = "holdings-operation-v1"
_MAX_REQUEST_BYTES = 4 << 20
_MAX_RESPONSE_BYTES = 16 << 20
_MAX_ERROR_BYTES = 1024
_MAX_EVENTS = 256
_MAX_INT64 = (1 << 63) - 1
_TOKEN = re.compile(r"[A-Za-z0-9._~+/\-]{32,}=*")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_NIL_UUID = "00000000-0000-0000-0000-000000000000"
_SHA256 = re.compile(r"[0-9a-f]{64}")
_STEP = re.compile(r"[a-z][a-z0-9_]{0,79}")
_OBSERVED_AT = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]+))?(Z|[+-][0-9]{2}:[0-9]{2})",
)
_COMPLETION_STATES = {
    "applied": "provider_succeeded", "rejected": "rejected", "uncertain": "uncertain",
}
_GO_JSON_ESCAPES = str.maketrans({
    "<": r"\u003c", ">": r"\u003e", "&": r"\u0026", "\u2028": r"\u2028", "\u2029": r"\u2029",
})
_ERROR_CODES = {
    401: "auth_required", 403: "forbidden", 404: "not_found",
    409: "conflict", 422: "invalid_request", 501: "unsupported_capability",
    503: "unavailable",
}


class HoldingsOperationError(Exception):
    """An input, transport, or journal error with a redacted public code."""

    def __init__(self, code: str, status: int | None = None):
        super().__init__(code)
        self.code = code
        self.status = status


class HoldingsOperationUncertain(HoldingsOperationError):
    """A POST may have committed. Reconcile with the named read and its UUID."""

    def __init__(self, recovery: str, recovery_id: str, status: int | None = None):
        super().__init__("unavailable", status)
        self.recovery = recovery
        self.recovery_id = recovery_id
        self.pending_checkpoint: PendingCheckpoint | None = None


@dataclass(frozen=True, slots=True)
class PendingCheckpoint:
    """A journal reply awaiting comparison with the persisted event evidence."""

    operation: dict | None = field(repr=False)
    operation_id: str
    fingerprint: str
    attempt_id: str
    step_id: str
    expected_revision: int
    _intent: bytes = field(repr=False)
    _events: bytes = field(repr=False)
    _coverage: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class CompletionReceipt:
    """The recorded completion and the operation state returned at readback."""

    operation: dict = field(repr=False)
    recorded_outcome: str
    recorded_revision: int
    historical: bool


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _invalid() -> None:
    raise HoldingsOperationError("invalid_request") from None


def _unavailable(recovery=None, status=None) -> None:
    if recovery is not None:
        raise HoldingsOperationUncertain(*recovery, status=status) from None
    raise HoldingsOperationError("unavailable", status) from None


def _matches(pattern, value) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _uuid(value) -> bool:
    return _matches(_UUID, value) and value != _NIL_UUID


def _integer(value, minimum=0) -> bool:
    return type(value) is int and minimum <= value <= _MAX_INT64


def _literal_loopback(hostname):
    try:
        return "%" not in hostname and ip_address(hostname).is_loopback
    except ValueError:
        return False


def _string_budget(value, budget, go_escapes):
    # One byte per character is a lower bound; reject oversized scalars before escaping.
    if len(value) + 2 > budget:
        _invalid()
    budget -= 2
    for character in value:
        code = ord(character)
        if character in '\"\\\b\f\n\r\t':
            budget -= 2
        elif code < 32 or (go_escapes and code in _GO_JSON_ESCAPES):
            budget -= 6
        elif 0xD800 <= code <= 0xDFFF:
            _invalid()
        elif code < 0x80:
            budget -= 1
        elif code < 0x800:
            budget -= 2
        else:
            budget -= 3 if code < 0x10000 else 4
        if budget < 0:
            _invalid()
    return budget


def _json_budget(value, budget, go_escapes, depth=0):
    if budget < 0 or depth > 32:
        _invalid()
    if isinstance(value, str):
        return _string_budget(value, budget, go_escapes)
    if isinstance(value, dict):
        budget -= 2 + len(value) + max(len(value) - 1, 0)
        for key, item in value.items():
            if not isinstance(key, str) or not key.isascii():
                _invalid()
            budget = _string_budget(key, budget, go_escapes)
            budget = _json_budget(item, budget, go_escapes, depth + 1)
    elif isinstance(value, (list, tuple)):
        budget -= 2 + max(len(value) - 1, 0)
        for item in value:
            budget = _json_budget(item, budget, go_escapes, depth + 1)
    elif type(value) is int and -(1 << 63) <= value < 1 << 64:
        budget -= len(str(value))
    elif value is None or type(value) is bool:
        budget -= 5 if value is False else 4
    else:
        _invalid()
    if budget < 0:
        _invalid()
    return budget


def _encode_json(payload, *, go_escapes=False):
    _json_budget(payload, _MAX_REQUEST_BYTES, go_escapes)
    encoder = json.JSONEncoder(allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    body = bytearray()
    try:
        for part in encoder.iterencode(payload):
            if go_escapes:
                part = part.translate(_GO_JSON_ESCAPES)
            encoded = part.encode("utf-8")
            if len(body) + len(encoded) > _MAX_REQUEST_BYTES:
                _invalid()
            body.extend(encoded)
    except (TypeError, ValueError, RecursionError):
        _invalid()
    return bytes(body)


def _same_json(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same_json(value, right[key]) for key, value in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(_same_json(a, b) for a, b in zip(left, right))
    return left == right


def _json_object(pairs):
    obj = {}
    keys = set()
    for key, value in pairs:
        normalized = key.lower()
        if not key.isascii() or normalized in keys:
            raise ValueError("invalid response key")
        keys.add(normalized)
        obj[key] = value
    return obj


def _invalid_number(value):
    raise ValueError("invalid response number")


def _omit_nulls(obj, keys):
    for key in keys:
        if obj.get(key) is None:
            obj.pop(key, None)


def _snapshot(payload):
    try:
        return json.loads(_encode_json(payload), object_pairs_hook=_json_object)
    except (ValueError, RecursionError):
        _invalid()


def _normalize_pin(pin):
    if not isinstance(pin, dict):
        _invalid()
    _omit_nulls(pin, ("can_download", "size", "digests", "recorded_ref"))
    if pin.get("digests") == []:
        del pin["digests"]


def _frozen_intent(intent):
    """Snapshot the caller's intent for comparison with the Go wire form."""
    frozen = _snapshot(intent)
    if (
        not isinstance(frozen, dict) or frozen.get("contract_version") != _CONTRACT_VERSION
        or not _uuid(frozen.get("client_operation_id"))
        or frozen.get("action") not in ("put", "mkdir", "copy", "move", "delete")
    ):
        _invalid()
    # Match the Go Intent and embedded structs' documented default/omitempty fields.
    _omit_nulls(frozen, ("source", "destination", "payload", "recursive"))
    frozen.setdefault("recursive", False)
    if "source" in frozen:
        _normalize_pin(frozen["source"])
    if "destination" in frozen:
        destination = frozen["destination"]
        if not isinstance(destination, dict) or not isinstance(destination.get("expected"), dict):
            _invalid()
        expected = destination["expected"]
        _omit_nulls(expected, ("object",))
        if "object" in expected:
            _normalize_pin(expected["object"])
    if "payload" in frozen:
        payload = frozen["payload"]
        if (
            not isinstance(payload, dict) or not _matches(_SHA256, payload.get("sha256"))
            or type(payload.get("size")) is not int or not 0 <= payload["size"] < 1 << 64
        ):
            _invalid()
    steps = frozen.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 32:
        _invalid()
    seen = set()
    for step in steps:
        if not isinstance(step, dict) or not _matches(_STEP, step.get("step_id")) or step["step_id"] in seen:
            _invalid()
        seen.add(step["step_id"])
        for key in ("required_source_input_basis", "manifest_digest"):
            if step.get(key) in (None, ""):
                step.pop(key, None)
    return frozen


def _intended_step(intent, step_id):
    for step in intent["steps"]:
        if step["step_id"] == step_id:
            return step
    _invalid()


def _event_utc(value):
    match = _OBSERVED_AT.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        _invalid()
    date, fraction, offset = match.groups()
    try:
        whole = datetime.fromisoformat(date + ("+00:00" if offset == "Z" else offset)).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        _invalid()
    fraction = (fraction or "")[:9].rstrip("0")
    return whole.isoformat(timespec="seconds")[:-6] + (f".{fraction}" if fraction else "") + "Z"


def _normalize_event(event):
    # Checkpoint normalizes observed_at to UTC before saving the Go Event.
    event["observed_at"] = _event_utc(event.get("observed_at"))
    _omit_nulls(event, ("before", "after", "transfer_proof"))
    for field_name in ("before", "after"):
        if field_name in event:
            _normalize_pin(event[field_name])
    if event.get("relation") in (None, ""):
        event.pop("relation", None)
    verification = event.get("verification")
    if not isinstance(verification, dict):
        _invalid()
    for key in ("removal", "member_ref", "manifest_digest"):
        if verification.get(key) in (None, ""):
            verification.pop(key, None)


def _json_response(response, limit):
    if response.headers.get_content_type() != "application/json":
        raise ValueError("invalid response content type")
    declared = response.headers.get_all("Content-Length", [])
    length = None
    if declared:
        if len(declared) != 1 or re.fullmatch(r"[0-9]+", declared[0]) is None:
            raise ValueError("invalid response length")
        length = int(declared[0])
        if length > limit:
            raise ValueError("oversized response")
    raw = response.read(limit + 1)
    if len(raw) > limit or (length is not None and len(raw) != length):
        raise ValueError("invalid response length")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_json_object, parse_constant=_invalid_number)


def _http_error(error):
    """Read bounded typed errors, including the inherited gate's untyped 401."""
    status = error.code
    expected = _ERROR_CODES.get(status)
    try:
        with error:
            if status == 401:
                return expected
            if expected is not None and _json_response(error, _MAX_ERROR_BYTES) == {"code": expected}:
                return expected
    except (HTTPException, OSError, ValueError, RecursionError):
        pass
    return "unavailable"


def _operation(
    reply, *, recovery=None, operation_id=None, client_id=None, fingerprint=None,
    attempt_id=None, expected_intent=None,
):
    if not isinstance(reply, dict):
        _unavailable(recovery, 200)
    intent = reply.get("intent")
    attempt = reply.get("attempt_id")
    scope = reply.get("scope")
    if (
        not _uuid(reply.get("operation_id"))
        or (operation_id is not None and reply["operation_id"] != operation_id)
        or not _matches(_SHA256, reply.get("fingerprint"))
        or (fingerprint is not None and reply["fingerprint"] != fingerprint)
        or not _integer(reply.get("revision"), 1)
        or not _integer(reply.get("last_event_sequence"))
        or ("attempt_id" in reply and not _uuid(attempt))
        or (attempt_id is not None and attempt != attempt_id)
        or not isinstance(scope, dict)
        or any(not isinstance(scope.get(key), str) or not scope[key] for key in ("owner", "producer"))
        or reply.get("effect_state") not in ("reserved", "in_flight", "provider_succeeded", "rejected", "uncertain")
        or not isinstance(intent, dict)
        or intent.get("contract_version") != _CONTRACT_VERSION
        or not _uuid(intent.get("client_operation_id"))
        or (client_id is not None and intent["client_operation_id"] != client_id)
        or (expected_intent is not None and not _same_json(intent, expected_intent))
    ):
        _unavailable(recovery, 200)
    return reply


def _active_progress(operation, step_id, recovery):
    index, steps, frozen = operation.get("active_step"), operation.get("steps"), operation["intent"].get("steps")
    if (
        not _integer(index) or not isinstance(steps, list) or not isinstance(frozen, list)
        or len(steps) != len(frozen) or index >= len(steps)
        or not isinstance(steps[index], dict) or steps[index].get("step_id") != step_id
        or steps[index].get("claimed") is not True
        or not isinstance(frozen[index], dict) or frozen[index].get("step_id") != step_id
    ):
        _unavailable(recovery, 200)
    return steps[index]


def _all_steps_verified(operation):
    for step, progress in zip(operation["intent"]["steps"], operation["steps"], strict=True):
        coverage = progress.get("coverage") if isinstance(progress, dict) else None
        count = step.get("expected_members")
        if (
            not isinstance(coverage, dict) or progress.get("step_id") != step["step_id"]
            or progress.get("complete") is not True or coverage.get("complete") is not True
            or coverage.get("scope") != step.get("coverage_scope")
            or not _integer(count, 1)
            or not _same_json(progress.get("verified_result_count"), count)
            or not _same_json(coverage.get("verified_members"), count)
            or not _same_json(coverage.get("expected_members"), count)
        ):
            return False
    return True


def _checkpoint_progress(operation, pending, coverage, last_sequence, recovery):
    progress = _active_progress(operation, pending.step_id, recovery)
    # A new checkpoint advances the revision. An exact latest replay preserves it.
    if (
        operation.get("attempt_id") != pending.attempt_id
        or operation["revision"] < pending.expected_revision
        or operation["last_event_sequence"] != last_sequence
        or operation["effect_state"] not in ("in_flight", "uncertain", "provider_succeeded")
        or not _matches(_SHA256, progress.get("last_checkpoint_digest"))
        or not _same_json(progress.get("coverage"), coverage)
        or progress.get("complete") is not coverage["complete"]
        or not _same_json(progress.get("verified_result_count"), coverage["verified_members"])
    ):
        _unavailable(recovery, 200)


def _completion_digest(payload):
    # Match the ordered anonymous struct in holdingsops.Service.Complete.
    wire = {
        "Attempt": payload["attempt_id"],
        "Step": payload["step_id"],
        "Revision": payload["expected_revision"],
        "Outcome": payload["outcome"],
        "Error": payload.get("error_code", ""),
        "Evidence": payload.get("evidence_ref", ""),
        "VerifiedNoEffect": payload.get("verified_no_effect", False),
    }
    return hashlib.sha256(_encode_json(wire, go_escapes=True)).hexdigest()


def _step_request(operation_id, fingerprint, expected_revision, step_id):
    if (
        not _uuid(operation_id) or not _matches(_SHA256, fingerprint)
        or not _integer(expected_revision, 1) or not _matches(_STEP, step_id)
    ):
        _invalid()
    return {"fingerprint": fingerprint, "expected_revision": expected_revision, "step_id": step_id}


class HoldingsOperationClient:
    """Call a trusted, dedicated producer origin with its own bearer.

    The server binds owner, producer and grants. Roots in the intent describe
    the proposed effect. Every wire request is attempted once, with a socket
    timeout and no redirects or environment proxy.

    Use certificate-verified HTTPS. Cleartext requires an explicit opt-in and
    a literal loopback IP after the deployment's same-namespace path and peer
    admission have been verified.

    Persist the submitted intent before reserve. Later mutation methods require
    that intent as local comparison data and use the server's fingerprint.
    Persist the verification events before checkpoint. A checkpoint reply is
    pending until confirm_checkpoint matches its persisted event evidence.
    """

    __slots__ = ("_origin", "_bearer", "_timeout", "_opener")

    def __init__(self, origin: str, token: str, *, timeout: float = 12, allow_loopback_http: bool = False):
        if not isinstance(origin, str) or any(ord(char) <= 32 or ord(char) == 127 for char in origin):
            _invalid()
        try:
            url = urlsplit(origin)
            if (
                url.scheme not in ("http", "https") or not url.hostname or url.port == 0
                or url.username is not None or url.password is not None
                or url.path not in ("", "/") or "?" in origin or "#" in origin
            ):
                _invalid()
        except ValueError:
            _invalid()
        if url.scheme == "http" and (allow_loopback_http is not True or not _literal_loopback(url.hostname)):
            _invalid()
        if not isinstance(token, str) or not 32 <= len(token) <= 4096 or not _matches(_TOKEN, token):
            _invalid()
        if type(timeout) not in (int, float) or not 0 < timeout < float("inf"):
            _invalid()
        self._origin = f"{url.scheme}://{url.netloc}"
        self._bearer = f"Bearer {token}"
        self._timeout = timeout
        self._opener = build_opener(ProxyHandler({}), _NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))

    def _request(self, path, *, payload=None, recovery=None):
        headers = {"Authorization": self._bearer, "Accept": "application/json", "Accept-Encoding": "identity"}
        body = None
        if payload is not None:
            body = _encode_json(payload)
            headers["Content-Type"] = "application/json"
        request = Request(self._origin + path, data=body, headers=headers, method="GET" if body is None else "POST")
        status = None
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                status = response.status
                if status != 200:
                    _unavailable(recovery, status)
                reply = _json_response(response, _MAX_RESPONSE_BYTES)
        except HTTPError as error:
            code = _http_error(error)
            if code == "unavailable":
                _unavailable(recovery, error.code)
            raise HoldingsOperationError(code, error.code) from None
        except (HTTPException, OSError, ValueError, OverflowError, RecursionError):
            _unavailable(recovery, status)
        if not isinstance(reply, dict):
            _unavailable(recovery, status)
        return reply

    def reserve(self, intent: dict) -> dict:
        """Reserve the frozen intent. Recover a lost reply with by_client."""
        frozen = _frozen_intent(intent)
        client_id = frozen["client_operation_id"]
        recovery = ("by_client", client_id)
        reply = self._request(_BASE, payload=frozen, recovery=recovery)
        return _operation(reply, recovery=recovery, client_id=client_id, expected_intent=frozen)

    def by_client(self, client_operation_id: str, *, expected_intent: dict | None = None) -> dict:
        """Read the original reservation and optionally match the persisted intent."""
        if not _uuid(client_operation_id):
            _invalid()
        frozen = _frozen_intent(expected_intent) if expected_intent is not None else None
        if frozen is not None and frozen["client_operation_id"] != client_operation_id:
            _invalid()
        reply = self._request(f"{_BASE}/by-client/{client_operation_id}")
        return _operation(reply, client_id=client_operation_id, expected_intent=frozen)

    def claim(
        self, operation_id: str, *, fingerprint: str, expected_revision: int, step_id: str,
        expected_intent: dict,
    ) -> dict:
        """Only a validated true dispatch_allowed on this fresh reply grants dispatch."""
        payload = _step_request(operation_id, fingerprint, expected_revision, step_id)
        frozen = _frozen_intent(expected_intent)
        _intended_step(frozen, step_id)
        recovery = ("status", operation_id)
        reply = self._request(f"{_BASE}/{operation_id}/claim", payload=payload, recovery=recovery)
        op = _operation(reply.get("operation"), recovery=recovery, operation_id=operation_id,
                        fingerprint=fingerprint, expected_intent=frozen)
        allowed = reply.get("dispatch_allowed")
        if type(allowed) is not bool:
            _unavailable(recovery, 200)
        if allowed:
            _active_progress(op, step_id, recovery)
            if op["effect_state"] != "in_flight" or not _uuid(op.get("attempt_id")) or op["revision"] != expected_revision + 1:
                _unavailable(recovery, 200)
        return reply

    def checkpoint(
        self, operation_id: str, *, fingerprint: str, attempt_id: str,
        expected_revision: int, step_id: str, events: list[dict], coverage: dict,
        expected_intent: dict,
    ) -> PendingCheckpoint:
        """Submit verified evidence and return a pending checkpoint receipt."""
        payload = _step_request(operation_id, fingerprint, expected_revision, step_id)
        if not _uuid(attempt_id) or not isinstance(events, list) or not 1 <= len(events) <= _MAX_EVENTS:
            _invalid()
        if not isinstance(coverage, dict) or any(not isinstance(event, dict) for event in events):
            _invalid()
        frozen = _frozen_intent(expected_intent)
        step = _intended_step(frozen, step_id)
        payload.update(attempt_id=attempt_id, events=events, coverage=coverage)
        payload = _snapshot(payload)
        coverage = payload["coverage"]
        if coverage.get("manifest_digest") in (None, ""):
            coverage.pop("manifest_digest", None)
        count, expected = coverage.get("verified_members"), coverage.get("expected_members")
        if (
            coverage.get("scope") != step.get("coverage_scope")
            or coverage.get("manifest_digest") != step.get("manifest_digest")
            or not _integer(expected, 1) or not _same_json(expected, step.get("expected_members"))
            or not _integer(count) or count > expected
            or type(coverage.get("complete")) is not bool or (coverage["complete"] and count != expected)
        ):
            _invalid()
        sequence = None
        for event in payload["events"]:
            current = event.get("sequence")
            if (
                not _integer(current, 1) or (sequence is not None and current != sequence + 1)
                or event.get("step_id") != step_id or event.get("effect_mode") != step.get("effect_mode")
            ):
                _invalid()
            sequence = current
            _normalize_event(event)
        recovery = ("status", operation_id)
        pending = PendingCheckpoint(None, operation_id, fingerprint, attempt_id, step_id, expected_revision,
                                    _encode_json(frozen), _encode_json(payload["events"]), _encode_json(coverage))
        try:
            reply = self._request(f"{_BASE}/{operation_id}/checkpoint", payload=payload, recovery=recovery)
            op = _operation(reply, recovery=recovery, operation_id=operation_id, fingerprint=fingerprint,
                            attempt_id=attempt_id, expected_intent=frozen)
            _checkpoint_progress(op, pending, coverage, sequence, recovery)
        except HoldingsOperationUncertain as error:
            error.pending_checkpoint = pending
            raise
        return replace(pending, operation=op)

    def confirm_checkpoint(self, pending: PendingCheckpoint) -> dict:
        """Compare every submitted event with immutable journal status evidence.

        The returned operation is the latest readback and can have advanced.
        An empty, incomplete, or mismatching page leaves the checkpoint
        unconfirmed. For a lost POST, use the pending receipt attached to
        HoldingsOperationUncertain. That path also verifies that the returned
        step still exposes the submitted coverage and final event sequence.

        If later progress changes that coverage, sequence, or active step
        before confirmation, status exposes only the current coverage.
        Matching historical events alone leave the original coverage
        unconfirmed. Escalate for reconciliation of the current operation and
        event history. Avoid repeating the same historical confirmation or
        repeating a physical effect.
        """
        if not isinstance(pending, PendingCheckpoint):
            _invalid()
        intent = json.loads(pending._intent)
        submitted = json.loads(pending._events)
        cursor = submitted[0]["sequence"] - 1
        matched = 0
        recovery = ("status", pending.operation_id)
        while matched < len(submitted):
            try:
                page = self.status(pending.operation_id, after_sequence=cursor, limit=len(submitted) - matched)
            except HoldingsOperationError as error:
                _unavailable(recovery, error.status)
            op = page["operation"]
            if (
                not page["events"] or op["fingerprint"] != pending.fingerprint
                or not _same_json(op["intent"], intent)
            ):
                _unavailable(recovery, 200)
            for wrapper in page["events"]:
                event = wrapper["event"]
                if not _same_json(event, submitted[matched]):
                    _unavailable(recovery, 200)
                matched += 1
                cursor = event["sequence"]
            if matched < len(submitted) and page["next_after_sequence"] != cursor:
                _unavailable(recovery, 200)
        if pending.operation is None:
            _checkpoint_progress(op, pending, json.loads(pending._coverage), cursor, recovery)
        return op

    def complete(
        self, operation_id: str, *, fingerprint: str, attempt_id: str, expected_revision: int,
        step_id: str, outcome: str, expected_intent: dict, verified_no_effect: bool | None = None,
        error_code: str | None = None, evidence_ref: str | None = None,
    ) -> CompletionReceipt:
        """Record the supplied outcome or identify its exact historical replay."""
        payload = _step_request(operation_id, fingerprint, expected_revision, step_id)
        if not _uuid(attempt_id) or not isinstance(outcome, str) or outcome not in _COMPLETION_STATES:
            _invalid()
        if verified_no_effect is not None and type(verified_no_effect) is not bool:
            _invalid()
        if error_code is not None and not _matches(_STEP, error_code):
            _invalid()
        if evidence_ref is not None and not isinstance(evidence_ref, str):
            _invalid()
        if (
            (outcome == "applied" and (verified_no_effect is True or error_code is not None))
            or (outcome == "rejected" and (verified_no_effect is not True or not error_code or not evidence_ref))
            or (outcome == "uncertain" and (verified_no_effect is True or not error_code))
        ):
            _invalid()
        frozen = _frozen_intent(expected_intent)
        _intended_step(frozen, step_id)
        payload.update(attempt_id=attempt_id, outcome=outcome)
        for key, value in (
            ("verified_no_effect", verified_no_effect), ("error_code", error_code), ("evidence_ref", evidence_ref),
        ):
            if value is not None:
                payload[key] = value
        digest = _completion_digest(payload)
        recovery = ("status", operation_id)
        reply = self._request(f"{_BASE}/{operation_id}/complete", payload=payload, recovery=recovery)
        op = _operation(reply, recovery=recovery, operation_id=operation_id, fingerprint=fingerprint,
                        attempt_id=attempt_id, expected_intent=frozen)
        progress = _active_progress(op, step_id, recovery)
        recorded_revision = expected_revision + 1
        historical = op["revision"] > recorded_revision
        # A subsequent complete checkpoint can advance an uncertain operation
        # back to in_flight without replacing its stored completion digest.
        advanced_uncertain = historical and outcome == "uncertain" and op["effect_state"] == "in_flight"
        if (
            op["revision"] < recorded_revision
            or (op["effect_state"] != _COMPLETION_STATES[outcome] and not advanced_uncertain)
            or op.get("completion_digest") != digest
            or op.get("error_code", "") != ("" if advanced_uncertain else (error_code or ""))
            or op.get("outcome_evidence_ref", "") != (evidence_ref or "")
            or (advanced_uncertain and (
                progress.get("complete") is not True
                or not _matches(_SHA256, progress.get("last_checkpoint_digest"))
            ))
            or (outcome == "rejected" and op["last_event_sequence"] != 0)
            or (outcome == "applied" and (op["active_step"] != len(op["steps"]) - 1 or not _all_steps_verified(op)))
        ):
            _unavailable(recovery, 200)
        return CompletionReceipt(op, outcome, recorded_revision, historical)

    def status(
        self, operation_id: str, *, after_sequence: int = 0, limit: int = 50,
        expected_intent: dict | None = None,
    ) -> dict:
        """Read one live page with its next cursor. A concurrent append can leave an empty page at the same cursor."""
        if not _uuid(operation_id) or not _integer(after_sequence) or not _integer(limit, 1) or limit > _MAX_EVENTS:
            _invalid()
        frozen = _frozen_intent(expected_intent) if expected_intent is not None else None
        query = urlencode({"after_sequence": after_sequence, "limit": limit})
        reply = self._request(f"{_BASE}/{operation_id}?{query}")
        op = _operation(reply.get("operation"), operation_id=operation_id, expected_intent=frozen)
        events, cursor = reply.get("events"), after_sequence
        if not isinstance(events, list) or len(events) > limit or "next_after_sequence" not in reply:
            _unavailable(status=200)
        for wrapper in events:
            if (
                not isinstance(wrapper, dict) or wrapper.get("operation_id") != operation_id
                or wrapper.get("fingerprint") != op["fingerprint"]
                or not _matches(_SHA256, wrapper.get("event_digest"))
                or not isinstance(wrapper.get("publication"), dict)
                or not isinstance(wrapper.get("event"), dict)
            ):
                _unavailable(status=200)
            sequence = wrapper["event"].get("sequence")
            if not _integer(sequence) or sequence != cursor + 1 or sequence > op["last_event_sequence"]:
                _unavailable(status=200)
            cursor = sequence
        next_cursor = reply["next_after_sequence"]
        expected_cursor = cursor if op["last_event_sequence"] > cursor else None
        if (next_cursor is not None and not _integer(next_cursor)) or next_cursor != expected_cursor:
            _unavailable(status=200)
        return reply
