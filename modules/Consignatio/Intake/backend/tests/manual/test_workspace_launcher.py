"""Check fixture cleanup ownership without launching Docker, workers or listeners."""

import importlib.util
import hashlib
import json
import signal
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location(
    "workspace_launcher", Path(__file__).with_name("workspace_launcher.py")
)
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


@pytest.fixture(autouse=True)
def isolated_state(monkeypatch, tmp_path):
    """Keep each ownership probe independent of retained source/runtime artifacts."""
    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    monkeypatch.setattr(launcher, "RUN_ROOT", tmp_path)
    monkeypatch.setattr(launcher, "owned_container", None)
    monkeypatch.setattr(launcher, "children", [])
    monkeypatch.setattr(launcher, "logs", [])
    monkeypatch.setattr(launcher, "events", [])


def test_retained_cidfile_confers_no_container_stop_authority(monkeypatch, tmp_path):
    """Cleanup after rejected preflight must never inspect or stop an earlier container."""
    (tmp_path / "bff.cid").write_text("existing-retained-cid")

    def forbidden(*args, **kwargs):
        raise AssertionError("a prior receipt is not this run's creation authority")

    monkeypatch.setattr(launcher, "command", forbidden)
    launcher.stop_owned()
    assert (tmp_path / "bff.cid").read_text() == "existing-retained-cid"
    assert launcher.events == []


def test_changed_container_identity_is_not_stopped_and_other_children_are_checked(monkeypatch):
    """Same name/image cannot authorize stopping a container with a different creation identity."""
    launcher.owned_container = {"id": "new-cid", "created": "creation-a", "nonce": "this-run"}
    calls = []

    def command(args, **kwargs):
        calls.append(args)
        assert args[1] == "inspect"
        return SimpleNamespace(
            stdout=json.dumps(
                [
                    {
                        "Name": "/" + launcher.NAME,
                        "Image": launcher.IMAGE,
                        "Created": "creation-b",
                        "Config": {"Labels": {"propria.fixture.owner": "this-run"}},
                    }
                ]
            ).encode()
        )

    monkeypatch.setattr(launcher, "command", command)
    child = SimpleNamespace(pid=51, returncode=0, poll=lambda: 0)
    launcher.children = [child]

    def absent(pid, sig):
        raise ProcessLookupError

    monkeypatch.setattr(launcher.os, "killpg", absent)
    with pytest.raises(RuntimeError, match="closure"):
        launcher.stop_owned()
    assert len(calls) == 1
    assert any(
        event.get("stop_pid") == 51 and event.get("group_absent") is True
        for event in launcher.events
    )


def test_one_child_signal_failure_does_not_skip_remaining_owned_children(monkeypatch):
    """An inaccessible child produces failed closure but does not abort cleanup of siblings."""
    closed = SimpleNamespace(pid=61, returncode=0, poll=lambda: 0)
    denied = SimpleNamespace(pid=62, returncode=None, poll=lambda: None)
    launcher.children = [closed, denied]

    def signal_group(pid, sig):
        if pid == 62:
            raise PermissionError
        raise ProcessLookupError

    monkeypatch.setattr(launcher.os, "killpg", signal_group)
    with pytest.raises(RuntimeError, match="closure"):
        launcher.stop_owned()
    assert {event["stop_pid"] for event in launcher.events} == {61, 62}
    assert any(event.get("failure_type") == "PermissionError" for event in launcher.events)


def test_repeated_stop_signals_are_deferred_before_cleanup(monkeypatch):
    """A repeated TERM/INT cannot bypass the remaining finally cleanup calls."""
    actions = []
    monkeypatch.setattr(
        launcher.signal, "signal", lambda sig, handler: actions.append((sig, handler))
    )
    monkeypatch.setattr(launcher, "stop_owned", lambda: actions.append("cleanup"))
    launcher.finish_owned()
    assert actions == [(signal.SIGTERM, signal.SIG_IGN), (signal.SIGINT, signal.SIG_IGN), "cleanup"]


def retained_case(monkeypatch, tmp_path):
    """Create a wholly local retained fixture for read-only recovery validation checks."""
    private = tmp_path / "private"
    private.mkdir()
    monkeypatch.setattr(launcher, "PRIVATE", private)
    receipt = tmp_path / "launcher-receipt.json"
    receipt.write_text(json.dumps({"status": "failed", "events": [{"start": "bff"}]}))
    digests = [hashlib.sha256(value).hexdigest() for value in (b"original-a", b"original-b")]
    registration = tmp_path / "registration.json"
    registration.write_text(json.dumps({"members": [{"sha256": digest} for digest in digests]}))
    paths = [registration, private / "fixture-placement-token", private / "fixture-acquisition-key"]
    paths += [tmp_path / "bff-secrets" / name for name in ("placement-token", "workspace-token", "b2.json")]
    paths += [tmp_path / "uploads/objects/sha256" / digest[:2] / (digest + ".source") for digest in digests]
    pins = {}
    for path in paths:
        if path != registration:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"retained synthetic input")
        info = path.lstat()
        pins[str(path)] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size": info.st_size,
                           "mode": stat.S_IMODE(info.st_mode), "uid": info.st_uid, "gid": info.st_gid}
    return {"retained_receipt_sha256": hashlib.sha256(receipt.read_bytes()).hexdigest(), "retained_fixture": pins}


def test_recovery_reads_exact_retained_inputs_without_reseeding(monkeypatch, tmp_path):
    """A valid recovery reads every pinned file and changes no retained bytes."""
    config = retained_case(monkeypatch, tmp_path)
    before = {name: Path(name).read_bytes() for name in config["retained_fixture"]}
    launcher.verify_retained_fixture(config)
    assert {name: Path(name).read_bytes() for name in before} == before
    assert launcher.events == [{"retained_fixture_verified": 8, "seed_reused": True}]


def test_recovery_refuses_changed_key(monkeypatch, tmp_path):
    """A changed acquisition key cannot silently produce a new identity proof."""
    config = retained_case(monkeypatch, tmp_path)
    (launcher.PRIVATE / "fixture-acquisition-key").write_bytes(b"different input")
    with pytest.raises(RuntimeError, match="bytes or ownership changed"):
        launcher.verify_retained_fixture(config)
    assert launcher.events == []


def test_recovery_requires_complete_input_pins(monkeypatch, tmp_path):
    """An omitted original cannot bypass the reviewed retained-input manifest."""
    config = retained_case(monkeypatch, tmp_path)
    config["retained_fixture"].pop(next(name for name in config["retained_fixture"] if name.endswith(".source")))
    with pytest.raises(RuntimeError, match="complete retained fixture pins"):
        launcher.verify_retained_fixture(config)


def test_recovery_refuses_a_previously_dispatched_journey(monkeypatch, tmp_path):
    """The mount-failure recovery cannot replay an API attempt with an unknown outcome."""
    config = retained_case(monkeypatch, tmp_path)
    receipt = tmp_path / "launcher-receipt.json"
    receipt.write_text(json.dumps({"status": "failed", "events": [{"start": "journey"}]}))
    config["retained_receipt_sha256"] = hashlib.sha256(receipt.read_bytes()).hexdigest()
    with pytest.raises(RuntimeError, match="unstarted API journey"):
        launcher.verify_retained_fixture(config)
