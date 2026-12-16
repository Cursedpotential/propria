# /// script
# requires-python = ">=3.11"
# dependencies = ["psycopg[binary]"]
# ///
"""Compatibility entry point for the corresponding Probata script."""
if __package__:
    from ._probata_entry import run_script
else:
    from _probata_entry import run_script

run_script(globals())
