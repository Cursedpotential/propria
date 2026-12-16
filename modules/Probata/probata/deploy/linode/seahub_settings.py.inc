# Propria file workspace
ENABLE_WEBDAV_SECRET = True
ENABLE_REPO_SNAPSHOT_LABEL = True
SITE_NAME = "Propria"
SITE_TITLE = "Propria Files"
CSRF_COOKIE_SECURE = True
# Extend the installed Seahub defaults only when loaded from Seahub.
import sys as _sys
_defaults = _sys.modules.get("seahub.settings")
if hasattr(_defaults, "TEXT_PREVIEW_EXT"):
    TEXT_PREVIEW_EXT = ", ".join(dict.fromkeys(
        [ext.strip() for ext in _defaults.TEXT_PREVIEW_EXT.split(",")]
        + ["jsonl", "ndjson", "tsv", "yaml", "srt", "vtt"]
    ))

ENABLE_STORAGE_CLASSES = True
STORAGE_CLASS_MAPPING_POLICY = "USER_SELECT"
