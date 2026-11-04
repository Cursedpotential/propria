"""PyInstaller entrypoint. Retain stdio; Tauri owns and supervises this process."""
import multiprocessing
from propria_containerkit.desktop_sidecar import main

if __name__ == '__main__':
    multiprocessing.freeze_support()
    raise SystemExit(main())
