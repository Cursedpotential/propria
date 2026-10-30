"""Offline preparation checks; no Docker invocation, Linux job, application test or network."""
import copy
import hashlib
import json
import stat
import tarfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from common import allocated_bytes, budget_errors, digest, emergency_journal, verify_owned_identity
from supervisor import create_arguments, mounts, verify_container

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
