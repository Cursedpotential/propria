"""Synthetic contract tests for the owner-private relay."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from starlette.applications import Starlette
from starlette.routing import Route
from starlette.testclient import TestClient

import direct_relay as relay


class Routes:
    def __init__(self):
        self.routes = []

    def custom_route(self, path, methods):
        def register(handler):
            self.routes.append(Route(path, handler, methods=methods))
            return handler
        return register


class DirectRelayTest(unittest.TestCase):
    def test_command_validation_and_fixed_target(self):
        command = "printf '%s' \"hello\"; id"
        self.assertEqual(relay.parse_command({"command": command, "timeout_seconds": 3}), (command, 3))
        for bad in ({"command": command, "target": "host"}, {"command": command, "timeout_seconds": True},
                    {"command": command, "timeout_seconds": 31}, {"command": " "}, {"command": "x\x00"}):
            with self.assertRaises(ValueError):
                relay.parse_command(bad)
        with self.assertRaises(ValueError):
            relay.ssh_arguments(Path("/test-state"), "192.0.2.1", command, 3)
        ip = MagicMock(version=4, is_global=False, is_private=False, is_multicast=False, is_reserved=False)
        ip.__str__.return_value = "fixture-tailnet"
        with patch.object(relay.ipaddress, "ip_address", return_value=ip):
            args = relay.ssh_arguments(Path("/test-state"), "fixture", command, 3)
        self.assertIn("dot-devbox@fixture-tailnet", args)
        self.assertIn("StrictHostKeyChecking=yes", args)
        self.assertIn("ClearAllForwardings=yes", args)
        self.assertEqual(args[-1], relay.shlex.join(["/usr/bin/timeout", "--signal=TERM",
                         "--kill-after=2s", "3s", "/bin/bash", "--noprofile", "--norc", "-c", command]))

    def test_output_cap(self):
        async def example():
            reader = asyncio.StreamReader()
            reader.feed_data(b"x" * (relay.MAX_OUTPUT + 21))
            reader.feed_eof()
            return await relay.collect(reader)
        data, truncated = asyncio.run(example())
        self.assertEqual(len(data), relay.MAX_OUTPUT)
        self.assertTrue(truncated)

    def test_route_denies_missing_wrong_and_unknown_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            routes = Routes()
            relay.install_direct_relay(routes, state)
            client = TestClient(Starlette(routes=routes.routes))
            url = "/devbox/direct/exec"
            result = {"exit_code": 0, "stdout": "1000", "stderr": "", "truncated": False}
            with patch.object(relay, "run_command", new=AsyncMock(return_value=result)) as run:
                self.assertEqual(client.post(url, json={"command": "id"}).status_code, 401)
                (state / "dot-relay-bearer").write_text("fixture-token")
                self.assertEqual(client.post(url, headers={"Authorization": "Bearer wrong"}, json={"command": "id"}).status_code, 401)
                self.assertEqual(client.post(url, headers={"Authorization": "Bearer fixture-token"}, json={"command": "id", "target": "host"}).status_code, 422)
                run.assert_not_awaited()
                response = client.post(url, headers={"Authorization": "Bearer fixture-token"}, json={"command": "id -u", "timeout_seconds": 4})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), result)
                run.assert_awaited_once_with(state, "id -u", 4)


if __name__ == "__main__":
    unittest.main()
