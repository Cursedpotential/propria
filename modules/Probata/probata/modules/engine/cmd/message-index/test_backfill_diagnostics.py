"""Synthetic tests: no network, real database or embedding invocation."""

import unittest

from backfill_diagnostics import DiagnosticError, run_read_only_plan, safe_diagnostic


class DiagnosticTests(unittest.TestCase):
    def test_allowlisted_structured_diagnostic(self):
        e = safe_diagnostic(b'{"stage":"index","code":"embedding_http","http_status":429}', "index")
        self.assertEqual(e.safe_reason(), "index:embedding_http:HTTP429")

    def test_unsafe_output_is_discarded(self):
        for raw in [
            b"private text or token",
            b'{"stage":"index","code":"private-token"}',
            b'{"stage":"index","code":"network","private":"raw-text"}',
            b'{"stage":"index","code":"network","http_status":987}',
            b'{"stage":"plan","code":"network"}',
        ]:
            self.assertEqual(safe_diagnostic(raw, "index").safe_reason(), "index:cli_exit")

    def test_plan_retry_same_frozen_request(self):
        requests = []

        def run(req):
            requests.append(req)
            if len(requests) < 3:
                raise DiagnosticError("plan", "dns")
            return {"created": 0, "model_requests": 0}

        req = {"plan_only": True, "thread": "fixture", "after_id": "fixture-cursor"}
        self.assertEqual(
            run_read_only_plan(run, req, lambda: True, sleep=lambda _: None),
            {"created": 0, "model_requests": 0},
        )
        self.assertEqual(requests, [req] * 3)

    def test_never_retries_inference_or_changed_scope(self):
        calls = []

        def run(req):
            calls.append(req)
            raise DiagnosticError("plan", "network")

        with self.assertRaises(ValueError):
            run_read_only_plan(run, {"plan_only": False}, lambda: True)
        self.assertEqual(calls, [])
        current = iter([True, False])
        with self.assertRaises(DiagnosticError):
            run_read_only_plan(run, {"plan_only": True}, lambda: next(current), sleep=lambda _: None)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
