"""Shared settings and process helpers for the converter tools. Underscore-prefixed: not a tool.

Byline: Claude Code · Fable 5.2 · 2026-11-10

Owner, 2026-11-10 15:08: "make sure it's easily configurable… not super difficult to modify." Every default lives in
``defaults.json`` beside this file (or the JSON file named by ``PROPRIA_CONVERTERS_CONFIG``); a call overrides any of
them through ``payload['options']``. Nothing else in the converters hard-codes a choice.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

_DEFAULTS = Path(__file__).with_name("defaults.json")


def settings(section: str, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return one section of the converter settings with the caller's overrides laid on top.

    Inputs: the section name (``pandoc``, ``typst`` or ``pdf``) and the call's ``options``. Output: a new dict; a
    dict-valued option (such as ``variables``) is merged key by key, anything else replaces the default.
    """
    path = Path(os.environ.get("PROPRIA_CONVERTERS_CONFIG") or _DEFAULTS)
    merged: dict[str, Any] = dict(json.loads(path.read_text(encoding="utf-8")).get(section, {}))
    for key, value in (overrides or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = {**merged[key], **value}
        else:
            merged[key] = value
    return merged


def find_binary(name: str) -> str:
    """Return the full path of a program on PATH, or raise a clear error naming what to install."""
    found = shutil.which(name)
    if not found:
        raise FileNotFoundError(
            f"the program {name!r} is not installed in this image; it is declared in the Platform API Dockerfile "
            "(pandoc and typst), so rebuild the image or set the tool's 'binary' option to its full path"
        )
    return found


def run_program(args: list[str], timeout_s: int) -> subprocess.CompletedProcess[str]:
    """Run one program without a shell and raise with its own error text when it fails."""
    done = subprocess.run(args, capture_output=True, text=True, timeout=timeout_s, check=False)  # noqa: S603
    if done.returncode != 0:
        raise RuntimeError(f"{Path(args[0]).name} failed ({done.returncode}): {done.stderr.strip()[:2000]}")
    return done


def output_path(payload: dict[str, Any], source: Path, suffix: str) -> Path:
    """The file a tool writes: ``payload['out_path']`` when given, else the source path with a new suffix."""
    out = Path(str(payload["out_path"])) if payload.get("out_path") else source.with_suffix(suffix)
    out.parent.mkdir(parents=True, exist_ok=True)
    return out
