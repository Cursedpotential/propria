"""Expose the same configuration functions to root script callers."""
if __package__:
    from ._probata_entry import run_script
else:
    from _probata_entry import run_script

run_script(globals())
