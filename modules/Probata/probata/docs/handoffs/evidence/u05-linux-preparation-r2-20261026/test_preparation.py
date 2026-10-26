"""Offline preparation checks; no Docker invocation, Linux job, application test or network."""
import copy
import hashlib
import json
import stat
import tarfile
import unittest
from pathlib import Path, PurePosixPath, PureWindowsPath
from types import SimpleNamespace
from unittest.mock import Mock, patch
from common import allocated_bytes, budget_errors, digest, emergency_journal, verify_owned_identity
from supervisor import create_arguments, create_preview, create_reviewed_container, mounts, start_with_live_watchdog, verify_container

BASE = Path(__file__).parent
SPEC = json.loads((BASE / "spec.json").read_text())


def prepared_config():
    """Build a synthetic inspect-shaped object solely for configuration guard tests."""
    image = {"Config": {"Volumes": None, "Env": ["VNC_PW=do-not-inherit", "PATH=old"]}}
    argv, env, labels, args = create_arguments(SPEC, image, "seal")
    actual = dict(Id="a" * 64, Image=SPEC["image"], Name="/" + SPEC["container_name"],
        Config=dict(User="1000:1000", Entrypoint=["/usr/bin/env"], Cmd=args,
                    WorkingDir="/job/source/modules/Probata/probata/modules/workbench/web",
                    Env=[k + "=" + v for k, v in env.items()], Labels=labels, Healthcheck={"Test": ["NONE"]}),
        HostConfig=dict(ReadonlyRootfs=True, NetworkMode="none", IpcMode="none", CgroupnsMode="private",
                        Memory=SPEC["memory_bytes"], MemorySwap=SPEC["memory_bytes"], NanoCpus=2000000000,
                        PidsLimit=384, Privileged=False, PublishAllPorts=False, LogConfig={"Type": "none"},
                        PortBindings={}, Binds=None, CapDrop=["ALL"], CapAdd=None,
                        SecurityOpt=["no-new-privileges:true"]),
        Mounts=[dict(Source=r["source"], Destination=r["target"], RW=r["writable"], Type="bind", Propagation="rprivate") for r in mounts(SPEC)])
    return argv, env, labels, args, actual


class PreparationChecks(unittest.TestCase):
    """Check immutable packaging and fail-closed configuration/resource decisions offline."""
    def test_raw_git_archive_members_bytes_and_modes(self):
        manifest = json.loads((BASE / "payload/source-manifest.json").read_text())
        self.assertEqual(digest(BASE / "payload/source.tar"), manifest["archive_sha256"])
        self.assertEqual(manifest["commit"], SPEC["source_commit"])
        self.assertEqual(len(manifest["files"]), 654)
        self.assertEqual(sum(e["size"] for e in manifest["files"]), 17787788)
        with tarfile.open(BASE / "payload/source.tar") as archive:
            self.assertEqual(len(archive.getmembers()), 654)
            for entry in manifest["files"]:
                member = archive.getmember(entry["path"])
                data = member.linkname.encode() if member.issym() else archive.extractfile(member).read()
                self.assertEqual(len(data), entry["size"])
                self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
                self.assertEqual(member.mode, 0o755 if entry["mode"] == "100755" else 0o644)

    def test_clean_configuration(self):
        argv, env, labels, args, actual = prepared_config()
        verify_container(actual, SPEC, env, labels, args)
        self.assertEqual(env["VNC_PW"], "")
        self.assertNotIn("do-not-inherit", " ".join(argv))
        for forbidden in ("--rm", "--privileged", "--network=host", "--publish"):
            self.assertNotIn(forbidden, argv)
        self.assertTrue(all(not r["writable"] for r in mounts(SPEC) if r["target"].startswith("/deps/")))

    def test_unexpected_image_volume_refused(self):
        with self.assertRaisesRegex(ValueError, "volumes"):
            create_arguments(SPEC, {"Config": {"Volumes": {"/anonymous": {}}, "Env": []}}, "seal")

    def test_unsafe_config_variants_refused(self):
        mutations = [
            lambda a: a["HostConfig"].update(NetworkMode="host"),
            lambda a: a["HostConfig"].update(MemorySwap=2 * SPEC["memory_bytes"]),
            lambda a: a["HostConfig"].update(NanoCpus=4000000000),
            lambda a: a["HostConfig"].update(PidsLimit=0),
            lambda a: a["HostConfig"].update(ReadonlyRootfs=False),
            lambda a: a["Config"].update(User="0:0"),
            lambda a: a["Config"].update(Entrypoint=["/dockerstartup/vnc_startup.sh"]),
            lambda a: a["Config"].update(Env=a["Config"]["Env"] + ["WB_U05_PASSWORD_FILE=secret"]),
            lambda a: a["Mounts"][-1].update(RW=True),
            lambda a: a["Mounts"].append(dict(Source="/data/volume", Destination="/unexpected", RW=True, Type="volume")),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutations.index(mutate)):
                _, env, labels, args, actual = prepared_config()
                mutate(actual)
                with self.assertRaises(ValueError):
                    verify_container(actual, SPEC, env, labels, args)

    def test_wrong_stop_identity_refused(self):
        _, _, labels, _, actual = prepared_config()
        verify_owned_identity(actual, "a" * 64, SPEC, labels)
        for field in ("Id", "Name", "Image"):
            changed = copy.deepcopy(actual)
            changed[field] = "unrelated"
            with self.assertRaises(RuntimeError):
                verify_owned_identity(changed, "a" * 64, SPEC, labels)
        actual["Config"]["Labels"] = {"propria.owner": "U11"}
        with self.assertRaises(RuntimeError):
            verify_owned_identity(actual, "a" * 64, SPEC, labels)

    def test_resource_boundaries(self):
        row = dict(root_free=SPEC["root_reserve_bytes"], data_free=SPEC["data_reserve_bytes"],
                   memory_available=SPEC["minimum_memory_bytes"], workload_bytes=SPEC["workload_stop_bytes"],
                   data_growth_bytes=SPEC["data_growth_limit_bytes"], elapsed_seconds=SPEC["total_timeout_seconds"])
        self.assertEqual(budget_errors(SPEC, row), [])
        self.assertTrue(budget_errors(SPEC, row, start=True))
        for key, delta in (("root_free", -1), ("data_free", -1), ("memory_available", -1),
                           ("workload_bytes", 1), ("data_growth_bytes", 1), ("elapsed_seconds", 1)):
            changed = dict(row)
            changed[key] += delta
            self.assertTrue(budget_errors(SPEC, changed), key)

    def test_disappearing_file_is_not_a_monitor_crash(self):
        root = SimpleNamespace(st_dev=1, st_ino=1, st_blocks=8, st_mode=stat.S_IFDIR | 0o755)
        entry = SimpleNamespace(path="owned/vanished.tmp")
        context = unittest.mock.MagicMock()
        context.__enter__.return_value = iter([entry])
        with patch.object(Path, "lstat", side_effect=[root, FileNotFoundError()]), patch("os.scandir", return_value=context):
            self.assertEqual(allocated_bytes("owned"), (4096, 1))

    def test_other_inventory_errors_fail_closed(self):
        with patch.object(Path, "lstat", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                allocated_bytes("owned")

    def test_stop_receipt_failure_does_not_block_stop_path(self):
        with patch("common.journal", side_effect=OSError("full")), patch("os.write", side_effect=OSError("closed")):
            emergency_journal("owned", "stop_requested", container_id="a" * 64)

    def test_mount_sources_are_literal_posix_on_both_preparation_platforms(self):
        expected = [
            "/srv/wb-u05-verify-834584c-20261026-r1/source",
            "/srv/wb-u05-verify-834584c-20261026-r1/control",
            "/srv/wb-u05-verify-834584c-20261026-r1/proof",
            "/srv/wb-u05-verify-834584c-20261026-r1/home",
            "/srv/wb-u05-verify-834584c-20261026-r1/tmp",
            "/srv/wb-u05-verify-834584c-20261026-r1/shm",
            "/srv/wb-u05-verify-834584c-20261026-r1/cache",
            "/srv/wb-u05-verify-834584c-20261026-r1/cache/node_modules",
            "/srv/wb-u05-verify-834584c-20261026-r1/out/dist",
            "/srv/wb-u05-verify-834584c-20261026-r1/out/storybook-static",
            "/data/probata/volumes/devbox/home/wb-u19-9e13fe389-r2/modules/Probata/probata/modules/workbench/web/node_modules",
            "/data/probata/volumes/devbox/home/.cache/uv/archive-v0/gwduCoPUCHTLLdCw",
        ]
        for native_path in (PureWindowsPath, PurePosixPath):
            with self.subTest(platform=native_path.__name__), patch("supervisor.Path", native_path):
                self.assertEqual([row["source"] for row in mounts(SPEC)], expected)
        invalid = dict(SPEC, stage="\\srv\\wb-u05-verify-834584c-20261026-r1")
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            mounts(invalid)

    def test_preview_mismatch_prevents_create_dispatch(self):
        image = {"Config": {"Volumes": None, "Env": ["VNC_PW=do-not-inherit", "PATH=old"]}}
        original = create_preview(SPEC, image)
        changes = [
            lambda p: p["create_argv"].append("unreviewed"),
            lambda p: p["mounts"][0].update(source="\\srv\\wrong"),
            lambda p: p["expected_env"].update(CI="0"),
            lambda p: p["labels"].update({"propria.owner": "U11"}),
            lambda p: p["runner_argv"].append("unreviewed"),
        ]
        for change in changes:
            preview = copy.deepcopy(original)
            change(preview)
            executor = Mock()
            with self.assertRaisesRegex(ValueError, "differs"):
                create_reviewed_container(SPEC, image, "f" * 64, preview, executor=executor)
            executor.assert_not_called()
        executor = Mock()
        with self.assertRaisesRegex(ValueError, "differs"):
            create_reviewed_container(dict(SPEC, cpus=3), image, "f" * 64, original, executor=executor)
        executor.assert_not_called()

    def test_precreate_dispatch_needs_exact_preview_but_no_watchdog(self):
        image = {"Config": {"Volumes": None, "Env": ["VNC_PW=do-not-inherit", "PATH=old"]}}
        preview = create_preview(SPEC, image)
        unchanged = copy.deepcopy(preview)
        executor = Mock(return_value="a" * 64 + "\n")
        result = create_reviewed_container(SPEC, image, "f" * 64, preview, executor=executor)
        self.assertEqual(result, "a" * 64)
        executor.assert_called_once()
        self.assertEqual(executor.call_args.args[0], create_arguments(SPEC, image, "f" * 64)[0])
        self.assertEqual(preview, unchanged)

    def test_dead_watchdog_with_created_container_never_dispatches_start(self):
        watchdog = Mock(pid=123)
        watchdog.poll.return_value = 0
        ready = Mock()
        ready.read_text.return_value = json.dumps(dict(container_id="a" * 64, pid=123))
        failed = Mock()
        failed.exists.return_value = False
        executor = Mock()
        with self.assertRaisesRegex(RuntimeError, "live watchdog"):
            start_with_live_watchdog("a" * 64, {"Status": "created", "Running": False},
                                    watchdog, ready, failed, executor=executor)
        executor.assert_not_called()

    def test_watchdog_loss_after_ready_check_never_dispatches_start(self):
        watchdog = Mock(pid=123)
        watchdog.poll.side_effect = [None, 1]
        ready = Mock()
        ready.read_text.return_value = json.dumps(dict(container_id="a" * 64, pid=123))
        failed = Mock()
        failed.exists.return_value = False
        executor = Mock()
        with self.assertRaisesRegex(RuntimeError, "lost or failed"):
            start_with_live_watchdog("a" * 64, {"Status": "created", "Running": False},
                                    watchdog, ready, failed, executor=executor)
        executor.assert_not_called()

    def test_live_matching_watchdog_dispatches_one_start(self):
        watchdog = Mock(pid=123)
        watchdog.poll.return_value = None
        ready = Mock()
        ready.read_text.return_value = json.dumps(dict(container_id="a" * 64, pid=123))
        failed = Mock()
        failed.exists.return_value = False
        executor = Mock(return_value="a" * 64)
        self.assertEqual(start_with_live_watchdog("a" * 64, {"Status": "created", "Running": False},
                         watchdog, ready, failed, executor=executor), "a" * 64)
        executor.assert_called_once_with(["docker", "start", "a" * 64], timeout=30)

    def test_wrong_ready_or_failure_receipt_prevents_start(self):
        for receipt, failure in [(dict(container_id="b" * 64, pid=123), False),
                                 (dict(container_id="a" * 64, pid=999), False),
                                 (dict(container_id="a" * 64, pid=123), True)]:
            watchdog = Mock(pid=123)
            watchdog.poll.return_value = None
            ready, failed, executor = Mock(), Mock(), Mock()
            ready.read_text.return_value = json.dumps(receipt)
            failed.exists.return_value = failure
            with self.assertRaises(RuntimeError):
                start_with_live_watchdog("a" * 64, {"Status": "created", "Running": False},
                                        watchdog, ready, failed, executor=executor)
            executor.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
