#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx>=0.27"]
# ///

# DEPRECATED — OpenList storage registration pivoted to the Filestash native gateway (2026-12-14, TASK-346 P3).
# See docs/DEAD-PIVOTED.md and docs/CONNECTIONS.md (storage-read / storage-write = native Filestash).
# Preserved per Rule 8 — do not delete; no new traffic should be routed here until owner cutover approval.
"""Compatibility entry point for the corresponding Probata script."""
if __package__:
    from ._probata_entry import run_script
else:
    from _probata_entry import run_script

run_script(globals())
