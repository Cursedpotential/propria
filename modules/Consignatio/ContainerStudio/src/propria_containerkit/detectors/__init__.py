"""Built-in providers loaded from independent, validated plugin manifests."""
from ..plugin_sdk import PluginRegistry
_REGISTRY=PluginRegistry()
for _name in ('generic_phone_messages','snapchat','facebook_meta','google_takeout','ai_chat','sms_backup','generic_unknown'):
    _REGISTRY.load_builtin(_name)
DETECTORS=_REGISTRY.providers

def detector_for(provider: str):
    aliases={'generic':'unknown','facebook_meta':'facebook','generic_phone_messages':'phone'}
    key=aliases.get(provider,provider)
    if key not in DETECTORS: raise ValueError('Unknown detector: '+provider)
    return DETECTORS[key]

def register_external_provider(detector,manifest,*,explicit_approval=False):
    _REGISTRY.register(detector,manifest,explicit_approval=explicit_approval)

