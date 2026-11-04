# Bundled backend
Run `python scripts/build_desktop_sidecar.py` from the repository root after the
native database validation gate passes. It writes the target-triple-suffixed
binary here. Real binaries are intentionally not included in this source kit.
No fallback to `python` on PATH is provided in the desktop application.
