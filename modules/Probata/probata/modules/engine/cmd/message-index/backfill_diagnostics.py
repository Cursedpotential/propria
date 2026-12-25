"""Safe diagnostics for the one-shot message-index maintenance runner."""

import json
import subprocess
import time

STAGES = {"input", "plan", "index", "finalize", "receipt", "unknown"}
CODES = {
    "invalid_request",
    "receipt_write",
    "unknown",
    "timeout",
    "canceled",
    "dns",
    "tls",
    "network",
    "embedding_http",
    "budget",
    "reservation",
    "usage",
    "embedding_response",
    "invalid_receipt",
    "cli_exit",
}
PLAN_RETRY_CODES = {"timeout", "dns", "network"}


class DiagnosticError(RuntimeError):
    """Carries only closed-vocabulary stage, code, and optional HTTP status."""

    def __init__(self, stage, code, http_status=None):
        if stage not in STAGES:
            stage = "unknown"
        if code not in CODES:
            code = "unknown"
        self.stage = stage
        self.code = code
        self.http_status = (
            http_status if code == "embedding_http" and type(http_status) is int and 100 <= http_status <= 599 else None
        )
        super().__init__(self.safe_reason())

    def safe_reason(self):
        result = f"{self.stage}:{self.code}"
        if self.http_status is not None:
            result += f":HTTP{self.http_status}"
        return result


def safe_diagnostic(stderr, expected_stage):
    """Accept exactly one structured CLI diagnostic, never arbitrary stderr."""
    try:
        if len(stderr) > 512:
            raise ValueError
        data = json.loads(stderr)
        if (
            not isinstance(data, dict)
            or not {"stage", "code"} <= data.keys()
            or not data.keys() <= {"stage", "code", "http_status"}
            or data["stage"] != expected_stage
            or not isinstance(data["code"], str)
            or data["code"] not in CODES
            or (
                "http_status" in data
                and (
                    data["code"] != "embedding_http"
                    or type(data["http_status"]) is not int
                    or not 100 <= data["http_status"] <= 599
                )
            )
        ):
            raise ValueError
        return DiagnosticError(data["stage"], data["code"], data.get("http_status"))
    except (TypeError, ValueError, UnicodeError):
        return DiagnosticError(expected_stage, "cli_exit")


def request_stage(req):
    if req.get("finalize"):
        return "finalize"
    return "plan" if req.get("plan_only") else "index"


def invoke_cli(argv, req, timeout=920):
    stage = request_stage(req)
    try:
        result = subprocess.run(
            argv,
            input=json.dumps(req).encode(),
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise DiagnosticError(stage, "timeout") from None
    except OSError:
        raise DiagnosticError(stage, "network") from None
    if result.returncode:
        raise safe_diagnostic(result.stderr, stage)
    try:
        decoded = json.loads(result.stdout)
        if not isinstance(decoded, dict):
            raise TypeError
        return decoded
    except (TypeError, ValueError, UnicodeError):
        raise DiagnosticError(stage, "invalid_receipt") from None


def run_read_only_plan(invoke, req, still_current, sleep=time.sleep, on_retry=None):
    """Retry only the same proven plan-only request; never rerun inference."""
    if req.get("plan_only") is not True or req.get("finalize") or req.get("retry_reserved_charge"):
        raise ValueError("only the read-only planning request may retry")
    frozen = json.dumps(req, sort_keys=True, separators=(",", ":"))
    for attempt in range(3):
        if not still_current():
            raise DiagnosticError("plan", "canceled")
        if json.dumps(req, sort_keys=True, separators=(",", ":")) != frozen:
            raise DiagnosticError("plan", "canceled")
        try:
            return invoke(json.loads(frozen))
        except DiagnosticError as exc:
            if attempt == 2 or exc.stage != "plan" or exc.code not in PLAN_RETRY_CODES:
                raise
            if on_retry is not None:
                on_retry(exc.safe_reason(), attempt + 1)
            sleep(2**attempt)
    raise AssertionError("bounded plan retry exhausted")
