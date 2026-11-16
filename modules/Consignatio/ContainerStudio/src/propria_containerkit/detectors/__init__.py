"""Built-in providers loaded from independent, validated plugin manifests.

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; ``docs/OWNER-RULES.md``).
> A detector reads a file, fingerprints it, says what it is and recommends a package, then stops. It never splits
> a file, never extracts members, never stores normalized messages, parsed text or chunks. A package keeps its
> files, folders, ZIPs and folder structure together; one source file or one export is one package.

> _Byline: rule text, Claude Code · Opus 5.5 · 2026-11-16 (task S5)._
"""
from ..plugin_sdk import PluginRegistry
_REGISTRY=PluginRegistry()
for _name in ('generic_phone_messages','snapchat','facebook_meta','google_takeout','ai_chat','sms_backup','generic_unknown'):
    _REGISTRY.load_builtin(_name)
DETECTORS=_REGISTRY.providers

def detector_for(provider: str):
    """Return the registered detector for a provider name or alias; raises ValueError for an unknown one."""
    aliases={'generic':'unknown','facebook_meta':'facebook','generic_phone_messages':'phone'}
    key=aliases.get(provider,provider)
    if key not in DETECTORS: raise ValueError('Unknown detector: '+provider)
    return DETECTORS[key]

def register_external_provider(detector,manifest,*,explicit_approval=False):
    """Register an operator-approved external detector; it must follow the HARD RULE above."""
    _REGISTRY.register(detector,manifest,explicit_approval=explicit_approval)
