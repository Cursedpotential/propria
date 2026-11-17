"""Built-in providers loaded from independent, validated plugin manifests.

> **HARD RULES (Matt, 2026-11-16 02:05; ``docs/OWNER-RULES.md``).**
> 1. **Never split a file.** "Don't split a ... file. ... Don't take one file and turn into a bunch of ... files.
>    Don't rip apart." One file is never cut into several packages.
> 2. **Dependent files stay with their file.** "Dependent ... file structure." A package is a file plus the files
>    and folders that depend on it: an SMS XML with its ``attachments/`` folder (no ``.derived/``, Matt 2026-11-17); an HTML export with its
>    attachments folder; message JSON with its media; a Facebook thread folder with its media.
>
> **What a detector recommends (Matt, 2026-11-16 02:06):** "one conversation thread or one directory or one zip.
> Ultimately, one set of interconnected dependent files of a singular ... topic or discussion or person. Which may
> or may not be part of a larger set." That set is the candidate package; the larger set (one export, or a
> collection) is the candidate container.
>
> A detector reads names and a bounded header, fingerprints, says what it is, recommends CANDIDATES and stops: no
> record parse, no extraction, no normalized messages, parsed text or chunks. Matt reshapes candidates at approval
> (takes files out, splits, merges, packages at a higher folder level).

> _Byline: rule text, Claude Code · Opus 5.5 · 2026-11-16 (S5; corrected to the two hard rules in S5b)._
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
    """Register an operator-approved external detector; it must follow the HARD RULES above."""
    _REGISTRY.register(detector,manifest,explicit_approval=explicit_approval)
