"""Use the current provider probes from Probata."""
if __package__:
    from ._probata_entry import run_script
else:
    from _probata_entry import run_script

run_script(globals())
