"""Verify alias discovery identity without changing authentication or token scope.

Run only in the VPS devbox from this directory: python3 -m unittest -v
test_resource_identity.py. Uses real source files and concurrent helper calls;
the release receipt must additionally include the live HTTP/client-SDK matrix.
"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import re
import unittest
from urllib.parse import urlsplit

from patch_resource_header import CHALLENGE_NEW, CHALLENGE_OLD, NEW, OLD, TEAM_METADATA_NEW, TEAM_METADATA_OLD, replace_once
from resource_identity import RESOURCE_ALIASES, metadata_visibility_allowed, public_resource_metadata_url, public_resource_url


class ResourceIdentityTests(unittest.TestCase):
    def test_allowlist_matches_canonical_ingress(self):
        """Every declared proxy alias has one matching server-bound allowlist entry."""
        composition = Path(__file__).parents[2] / "contextforge.yaml"
        text = composition.read_text(encoding="utf-8")
        urls = dict(re.findall(r"middlewares\.(.+)-hdr\.headers\.customrequestheaders\.X-MCP-Resource=(\S+)", text))
        ids = dict(re.findall(r"middlewares\.(.+)-mcp\.replacepathregex\.replacement=/servers/([a-f0-9]+)/mcp", text))
        self.assertGreater(len(urls), 20)
        declared = {url: ids[key] for key, url in urls.items()}
        extra = json.loads((composition.parent / "devbox/remote-worker/gateway/propria-agent-workers.yaml").read_text(encoding="utf-8"))
        middleware = extra["http"]["middlewares"]
        worker_id = middleware["mcp-path-agent-workers-rewrite"]["replacePathRegex"]["replacement"].split("/")[2]
        worker_url = middleware["mcp-path-agent-workers-resource"]["headers"]["customRequestHeaders"]["X-MCP-Resource"]
        expected_metadata = "/.well-known/oauth-protected-resource/servers/" + worker_id + "/mcp"
        self.assertEqual(middleware["mcp-path-agent-workers-metadata"]["replacePathRegex"]["replacement"], expected_metadata)
        self.assertEqual(middleware["mcp-path-agent-workers-canonical-discovery-rewrite"]["replacePath"]["path"], expected_metadata)
        self.assertEqual(middleware["mcp-path-agent-workers-canonical-discovery-resource"]["headers"]["customRequestHeaders"]["X-MCP-Resource"], "")
        declared[worker_url] = worker_id
        self.assertEqual(dict(RESOURCE_ALIASES), declared)

    def test_all_aliases_use_the_same_public_identity_in_metadata_and_challenge(self):
        """Path and subdomain aliases produce their own RFC 9728 discovery paths."""
        for alias, server_id in RESOURCE_ALIASES.items():
            with self.subTest(alias=alias):
                u = urlsplit(alias)
                base = f"{u.scheme}://{u.netloc}"
                resource = public_resource_url(alias, base, "fallback", server_id)
                self.assertEqual(resource, alias)
                self.assertEqual(public_resource_metadata_url(resource), base + "/.well-known/oauth-protected-resource" + u.path)

    def test_absent_header_preserves_root_and_canonical_behavior(self):
        """Direct paths retain existing discovery behavior rather than inventing aliases."""
        server_id = "0b1f3fa3a6604cc39189b852e6ef313f"
        for fallback in ["https://mcp.mitechconsult.com/mcp", "https://mcp.mitechconsult.com", f"https://mcp.mitechconsult.com/servers/{server_id}/mcp"]:
            self.assertEqual(public_resource_url("", "https://mcp.mitechconsult.com", fallback, server_id), fallback)

    def test_forged_foreign_unknown_mismatched_or_malformed_headers_fall_back(self):
        """A request header cannot choose a foreign origin, unknown path, or other server."""
        base = "https://mcp.mitechconsult.com"
        server_id = "0b1f3fa3a6604cc39189b852e6ef313f"
        alias = base + "/think/mcp"
        invalid = [
            "https://attacker.invalid/think/mcp", base + "/unknown/mcp",
            base + "/surrealdb/mcp", "http://mcp.mitechconsult.com/think/mcp",
            "https://user:password@mcp.mitechconsult.com/think/mcp",
            alias + "?x=1", alias + "#fragment", " " + alias, alias + " ",
            alias + "\r\nLocation: https://attacker.invalid", alias + "\x00",
            base + "/think/../mcp", base + "/think/%2e%2e/mcp", base + "//think/mcp",
            "https://superindex.mcp.mitechconsult.com/mcp",
        ]
        for value in invalid:
            with self.subTest(value=value):
                self.assertEqual(public_resource_url(value, base, "canonical", server_id), "canonical")
        self.assertEqual(public_resource_url(alias, "https://other.invalid", "canonical", server_id), "canonical")

    def test_interleaved_aliases_do_not_share_request_state(self):
        """Concurrent clients never inherit a previous request's public resource URL."""
        cases = list(RESOURCE_ALIASES.items()) * 30

        def resolve(case):
            alias, server_id = case
            u = urlsplit(alias)
            resource = public_resource_url(alias, f"{u.scheme}://{u.netloc}", "fallback", server_id)
            return resource, public_resource_metadata_url(resource)

        with ThreadPoolExecutor(max_workers=16) as executor:
            results = list(executor.map(resolve, cases))
        for (alias, _), (resource, metadata) in zip(cases, results):
            self.assertEqual(resource, alias)
            self.assertEqual(urlsplit(metadata).path, "/.well-known/oauth-protected-resource" + urlsplit(alias).path)
        with self.assertRaises(TypeError):
            RESOURCE_ALIASES["https://attacker.invalid/mcp"] = "untrusted"

    def test_source_anchor_patches_are_idempotent_and_fail_closed_on_drift(self):
        """The build cannot silently patch the wrong installed function or double-inject."""
        for before, after in [(OLD, NEW), (CHALLENGE_OLD, CHALLENGE_NEW), (TEAM_METADATA_OLD, TEAM_METADATA_NEW)]:
            self.assertEqual(replace_once(before, before, after, "test"), after)
            self.assertEqual(replace_once(after, before, after, "test"), after)
            with self.assertRaises(SystemExit):
                replace_once("unexpected upstream source", before, after, "test")
            with self.assertRaises(SystemExit):
                replace_once(before + before, before, after, "test")

    def test_team_metadata_opt_in_is_not_a_general_private_visibility_bypass(self):
        """Only the explicitly approved TEAM endpoints get login discovery, never private data."""
        for name in ("agent-workers", "storage-read", "storage-write", "surreal-cloud-db", "surreal-agent-memory"):
            approved = RESOURCE_ALIASES[f"https://mcp.mitechconsult.com/{name}/mcp"]
            with self.subTest(name=name):
                self.assertTrue(metadata_visibility_allowed(approved, "team"))
                self.assertFalse(metadata_visibility_allowed(approved, "private"))
        self.assertFalse(metadata_visibility_allowed("unlisted", "team"))
        self.assertFalse(metadata_visibility_allowed("unlisted", "private"))
        self.assertTrue(metadata_visibility_allowed("ordinary-public", "public"))

    def test_think_is_the_only_private_metadata_opt_in(self):
        think_id = RESOURCE_ALIASES["https://mcp.mitechconsult.com/think/mcp"]
        for server_id in set(RESOURCE_ALIASES.values()):
            with self.subTest(server_id=server_id):
                self.assertEqual(metadata_visibility_allowed(server_id, "private"), server_id == think_id)
        self.assertFalse(metadata_visibility_allowed(think_id, "team"))


if __name__ == "__main__":
    unittest.main()
