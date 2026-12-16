#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx>=0.27"]
# ///
"""Compatibility entry point for the corresponding Probata script."""
if __package__:
    from ._probata_entry import run_script
else:
    from _probata_entry import run_script

run_script(globals())
