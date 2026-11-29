"""Publisher boundaries, using the real source-plan/apply implementation in temp roots."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish_sources as publisher
import source_sync
from scope import REPOSITORY_ROOTS, ROOTS


COMMIT = "a" * 40
RUN = "b" * 32


def attributed():
    return {"cdc_verified": True, "cdc_attribution": {
        "status": "verified", "missing_count": 0, "unexpected_count": 0,
        "hash_mismatch_count": 0}}


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for relative, _ in ROOTS.values():
            (self.root / relative).mkdir(parents=True, exist_ok=True)
        self.registry = {
            "schema": "propria-docstore-source-registry-v1", "layout": "staged",
            "monorepo_root": str(self.root), "projects": [
                {"project_id": project, "source_root": relative, "canonical_prefix": prefix,
                 "registration_status": "active", "required": True,
                 "ingestion_status": "current-full-source" if project == "probata" else "pending-multi-root-cdc",
                 "domains": [project], "included_patterns": ["**/*.md"],
                 "excluded_patterns": ["private/**", "**/to_be_deleted/**"] +
                     ([alias.split("/", 1)[1] + "/**" for key, (alias, _) in ROOTS.items() if key != "propria"] if project == "propria" else [])}
                for project, (relative, prefix) in ROOTS.items()]}
        self.registry_path = self.root / "docs/docstore-source-registry.json"
        self.registry_path.write_text(json.dumps(self.registry))
        self.environment = patch.dict(os.environ, {
            "DOCSTORE_PROJECT_REGISTRY": str(self.registry_path),
            "DOCSTORE_SYNC_LOCK": str(self.root / "state/sync.lock"),
            "DOCSTORE_RUN_STATUS": str(self.root / "state/latest-run.json")})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.receipts = self.root / "state/publications"

    def archive(self, *, body="# Current working draft\r\nWords ☃\r\n", omit=None, commit=COMMIT, extra=None):
        registry = copy.deepcopy(self.registry)
        registry.update(layout="repository", monorepo_root="/committed/source")
        for row in registry["projects"]:
            row["source_root"] = REPOSITORY_ROOTS[row["project_id"]]
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w", format=tarfile.PAX_FORMAT,
                          pax_headers={"comment": commit}) as archive:
            for project, root in REPOSITORY_ROOTS.items():
                if project == omit:
                    continue
                directory = tarfile.TarInfo(root)
                directory.type = tarfile.DIRTYPE
                archive.addfile(directory)
                entries = [("current.md", body + project),
                           ("archive/old.md", "# old historical text"),
                           ("private/hidden.md", "# private")]
                if extra and project == "propria":
                    entries.append(extra)
                for name, text in entries:
                    data = text.encode()
                    member = tarfile.TarInfo(root + "/" + name)
                    member.size = len(data)
                    archive.addfile(member, io.BytesIO(data))
            data = json.dumps(registry).encode()
            member = tarfile.TarInfo("docs/docstore-source-registry.json")
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        stream.seek(0)
        return stream

    def test_exact_commit_complete_roots_and_current_only_selection(self):
        committed, receipt = publisher.read_archive(self.archive(), COMMIT, self.registry_path)
        self.assertEqual(len(committed), 7)
        self.assertEqual({entry["project"] for entry in committed.values()}, set(ROOTS))
        self.assertTrue(all("archive" not in key and "private" not in key for key in committed))
        self.assertIn("\r\n", committed["propria/current.md"]["content"])
        self.assertEqual(receipt["archive_commit"], COMMIT)
        for stream in (self.archive(omit="probata"), self.archive(commit="c" * 40)):
            with self.assertRaises(ValueError):
                publisher.read_archive(stream, COMMIT, self.registry_path)

    def test_real_source_apply_preserves_mirror_only_and_changed_original(self):
        held = self.root / "docs/probata/held.md"
        held.write_bytes(b"# retained mirror only\r\n")
        original = self.root / "docs/current.md"
        original.write_bytes(b"# previous source\r\n")
        original_hash = hashlib.sha256(original.read_bytes()).hexdigest()
        calls = []
        worker = {"sync": "execution_finished", **attributed()}

        def api(path, body=None, **_):
            calls.append((path, body))
            if path.startswith("/sources/"):
                return source_sync.operation(path.rsplit("/", 1)[1], body)
            if path == "/runs/current" or path == "/runs/" + RUN:
                return worker
            if path == "/runs":
                self.assertEqual(body["scope"], "full")
                self.assertFalse(body["full_reprocess"])
                self.assertFalse(body["tracking_rebuild"])
                self.assertEqual(body["retract_paths"], [])
                return {"run_id": RUN, "sync": "queued"}
            if path == "/attribution":
                return attributed()
            self.fail(path)

        with patch.object(publisher, "request", api):
            result = publisher.publish(COMMIT, self.archive(), self.receipts, dry_run=False, timeout=5)
        self.assertEqual(result["state"], "verified")
        self.assertEqual(held.read_bytes(), b"# retained mirror only\r\n")
        self.assertEqual(result["approval_status_changes_requested"], [])
        self.assertEqual(result["source_apply"]["retracted_sources"], [])
        self.assertEqual(result["index_run_id"], RUN)
        preserved = result["source_apply"]["preserved"]
        self.assertTrue(any(original_hash in json.dumps(item) for item in preserved))
        self.assertTrue(any(path == "/runs" for path, _ in calls))

    def test_failed_worker_cannot_become_successful_skip(self):
        def api(path, body=None, **_):
            if path.startswith("/sources/"):
                return source_sync.operation(path.rsplit("/", 1)[1], body)
            if path == "/runs/current":
                return {"sync": "execution_finished", **attributed()}
            if path == "/runs":
                return {"run_id": RUN, "sync": "queued"}
            if path == "/runs/" + RUN:
                return {"sync": "failed", "cdc_verified": False}
            if path == "/attribution":
                return attributed()
            self.fail(path)

        with patch.object(publisher, "request", api):
            with self.assertRaises(RuntimeError):
                publisher.publish(COMMIT, self.archive(), self.receipts, dry_run=False, timeout=5)
            self.assertFalse(publisher.can_skip(COMMIT, self.receipts))
        self.assertEqual(json.loads((self.receipts / "latest.json").read_bytes())["state"], "failed")

    def test_skip_requires_matching_commit_mirror_and_fresh_attribution(self):
        _, existing = source_sync.state()
        publisher.save_receipt(self.receipts, {"publication_id": "test", "state": "verified",
                                               "source_commit": COMMIT, "mirror_digest": publisher.digest(existing),
                                               "index_input_fingerprint": publisher.index_input_fingerprint()})
        with patch.object(publisher, "request", return_value={"sync": "execution_finished", **attributed()}):
            self.assertTrue(publisher.can_skip(COMMIT, self.receipts))
            self.assertFalse(publisher.can_skip("c" * 40, self.receipts))
            with patch.dict(os.environ, {"DOCSTORE_LLM_MODEL": "changed-provider-model"}):
                self.assertFalse(publisher.can_skip(COMMIT, self.receipts))
            (self.root / "state/pending-enrichment.json").write_text('["docs/pending.md"]')
            self.assertFalse(publisher.can_skip(COMMIT, self.receipts))
            (self.root / "state/pending-enrichment.json").write_text('[]')
        with patch.object(publisher, "request", return_value={"sync": "failed", **attributed()}):
            self.assertFalse(publisher.can_skip(COMMIT, self.receipts))
        with patch.object(publisher, "request", return_value={"sync": "execution_finished", **attributed()}):
            (self.root / "docs/new.md").write_text("# new")
            self.assertFalse(publisher.can_skip(COMMIT, self.receipts))
        with patch.object(publisher, "request", return_value={"cdc_verified": False}):
            self.assertFalse(publisher.can_skip(COMMIT, self.receipts))

    def test_source_upload_accepts_large_registered_document_and_keeps_bounds(self):
        def entry(body, name="large.md"):
            return {"project": "propria", "path": name, "content": body,
                    "sha256": hashlib.sha256(body.encode()).hexdigest()}
        registered_size = 1206359
        accepted = entry("a" * registered_size)
        self.assertEqual(source_sync.validated([accepted], list(ROOTS)), [accepted])
        exact = entry("a" * source_sync.MAX_SOURCE_BYTES)
        source_sync.validated([exact], list(ROOTS))
        with self.assertRaises(ValueError):
            source_sync.validated([entry(exact["content"] + "a")], list(ROOTS))
        sixteen = [entry(exact["content"], f"{n}.md") for n in range(16)]
        source_sync.validated(sixteen, list(ROOTS))
        with self.assertRaises(ValueError):
            source_sync.validated([*sixteen, entry("a", "overflow.md")], list(ROOTS))

    def test_blocked_git_summary_retains_authorized_mirror_history(self):
        self.registry["blocked_patterns_scope"] = "repository-publication"
        self.registry["blocked_patterns"] = ["**/COMPACT-SUMMARY-*.md", "COMPACT-SUMMARY-*.md"]
        self.registry_path.write_text(json.dumps(self.registry))
        held = self.root / "docs/COMPACT-SUMMARY-2026-09-24.md"
        held.write_bytes(b"# Authorized private historical source\r\n")
        committed, _ = publisher.read_archive(self.archive(extra=(held.name, "# Git copy must not overwrite")),
                                               COMMIT, self.registry_path)
        self.assertNotIn("propria/" + held.name, committed)
        _, before = source_sync.state()
        payload, retained = publisher.complete_payload(committed, before)
        self.assertIn("propria/" + held.name, retained)
        plan = source_sync.operation("plan", payload)
        self.assertEqual(plan["retracted_sources"], [])
        source_sync.operation("apply", {**payload, "plan_id": plan["plan_id"], "retract": []})
        self.assertEqual(held.read_bytes(), b"# Authorized private historical source\r\n")
        sources, _ = publisher.load_sources(self.registry_path, self.root / "docs", multi_root_enabled=True)
        own = next(source for source in sources if source.project_id == "propria")
        self.assertTrue(publisher._matches(held.name, own))


if __name__ == "__main__":
    unittest.main()
