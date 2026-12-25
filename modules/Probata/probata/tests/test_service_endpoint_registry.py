"""Static allocation validation, observed snapshot merge and API contract."""

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
REGISTRY = ROOT / "modules/Probata/probata/deploy/service-port-registry.json"
sys.path.insert(0, str(ROOT / "scripts"))
from refresh_service_port_registry import merge  # noqa: E402
from validate_service_ports import RegistryError, validate  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "registry_view", ROOT / "modules/Probata/probata/modules/workbench/api/app/runtime/service_port_registry.py"
)
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)

AS_OF = "2026-01-01T00:00:00Z"


def snapshot(items):
    return {"as_of": AS_OF, "status": "complete", "items": items}


class EndpointRegistryTest(unittest.TestCase):
    def test_allocations_preserve_reservations_and_enforce_declared_dns(self):
        result = validate(REGISTRY)
        self.assertEqual(result["endpoints"], 9)
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        entries = [e for p in registry["products"].values() for e in p["endpoints"]]
        self.assertEqual(sum(e.get("allocation_status") == "reserved" for e in entries), 4)
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "fixture.json"
            registry["products"]["probata"]["endpoints"][0]["client_endpoint"] = "http://192.0.2.1:8471"
            fixture.write_text(json.dumps(registry))
            with self.assertRaises(RegistryError):
                validate(fixture)

    def test_exact_observations_do_not_invent_ports_or_expose_credentials(self):
        base = json.loads(REGISTRY.read_text(encoding="utf-8"))
        fixture = {
            "as_of": AS_OF,
            "sources": {
                "tailscale": snapshot(
                    [
                        {
                            "id": "fixture1",
                            "name": "svc:fixture",
                            "ports": ["tcp:443", "tcp:8000"],
                            "https_ports": [443],
                            "hosts": [
                                {
                                    "host": "fixture-host",
                                    "approval": "approved:auto",
                                    "configured": "ready",
                                    "online": True,
                                }
                            ],
                        },
                        {"id": "fixture2", "name": "svc:unhosted", "ports": ["tcp:443"], "hosts": []},
                    ]
                ),
                "coolify": snapshot(
                    [
                        {
                            "uuid": "fixture-app",
                            "name": "Fixture",
                            "status": "running:healthy",
                            "fqdn": "https://fixture.example/path?token=secret,https://fixture.example/path",
                            "env": "password",
                        },
                        {"uuid": "no-ingress", "name": "Private job", "status": "running:unknown"},
                    ]
                ),
                "contextforge": snapshot(
                    [
                        {
                            "id": "fixture-connector",
                            "name": "Fixture connector",
                            "enabled": False,
                            "visibility": "team",
                            "reachable": False,
                            "transport": "SSE",
                            "secret": "credential",
                        },
                    ]
                ),
                "listeners": snapshot(
                    [
                        {
                            "id": "fixture-bind",
                            "host": "fixture-host",
                            "name": "Listener",
                            "bind": "127.0.0.1",
                            "port": 8080,
                        },
                    ]
                ),
            },
        }
        merged = merge(base, fixture)
        self.assertEqual(merged["products"], base["products"])
        view = api.registry_view(merged)
        rows = view["observed"]["endpoints"]
        self.assertEqual(len(rows), 7)
        state = {r["id"]: r for r in rows}
        self.assertEqual(state["tailscale:fixture1:443"]["visibility"], "private")
        self.assertEqual(state["tailscale:fixture1:443"]["status"], "configured")
        self.assertEqual(state["tailscale:fixture2:443"]["status"], "unhosted")
        self.assertTrue(state["tailscale:fixture2:443"]["address"].startswith("tcp://"))
        self.assertEqual(state["coolify:no-ingress"]["address"], None)
        self.assertEqual(state["contextforge:fixture-connector"]["status"], "disabled")
        self.assertEqual(state["contextforge:fixture-connector"]["address"], None)
        self.assertTrue(all(r["health"] == "not_checked" for r in rows))
        self.assertTrue(all(r["as_of"] == AS_OF for r in rows))
        self.assertNotIn("token=secret", json.dumps(view))
        self.assertNotIn("password", json.dumps(view))
        self.assertNotIn("credential", json.dumps(view))
        self.assertEqual(
            next(s for s in view["observed"]["sources"] if s["source"] == "proxy")["status"], "unavailable"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            path.write_text(json.dumps(merged))
            with patch.dict("os.environ", {"SERVICE_PORT_REGISTRY_FILE": str(path)}):
                self.assertEqual(api.service_port_registry(), view)
            with patch.dict("os.environ", {"SERVICE_PORT_REGISTRY_FILE": "relative.json"}):
                with self.assertRaises(api.HTTPException) as failure:
                    api.service_port_registry()
                self.assertEqual(failure.exception.status_code, 503)

    def test_missing_observations_not_reported_as_current(self):
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        self.assertNotIn("observed", api.registry_view(registry))
        with self.assertRaises(ValueError):
            merge(
                registry,
                {"as_of": AS_OF, "sources": {"tailscale": {"status": "unavailable", "as_of": AS_OF, "items": [{}]}}},
            )


if __name__ == "__main__":
    unittest.main()
