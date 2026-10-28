"""Check fixture cleanup ownership without launching Docker, workers or listeners."""

import importlib.util
import json
import signal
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
