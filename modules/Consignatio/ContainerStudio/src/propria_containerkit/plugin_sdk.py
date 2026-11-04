"""Versioned provider SDK and manually enabled, allowlisted extension registration."""
from __future__ import annotations
from dataclasses import dataclass
from importlib import import_module,metadata,resources
import json
import re
from typing import Protocol
from .models import Container,Package
from .reader import SourceReader

API_VERSION='1.0'

class ProviderPlugin(Protocol):
    name: str
    version: str
    capabilities: dict
    def detect(self,container:Container,reader:SourceReader)->tuple[list[Package],list[dict]]:...

@dataclass(frozen=True)
class PluginManifest:
    api_version: str
    name: str
    version: str
    module: str
    class_name: str
    package_kinds: tuple[str,...]
    source_indexes: tuple[str,...]
    record_strategy: str
    rules_global_by_default: bool=False

    @classmethod
    def from_dict(cls,d:dict)->'PluginManifest':
        required={'api_version','name','version','module','class_name','package_kinds','source_indexes','record_strategy'}
        if not required<=d.keys():raise ValueError('Missing plugin manifest fields: '+repr(required-d.keys()))
        if d['api_version']!=API_VERSION:raise ValueError('Incompatible plugin API')
        if not re.fullmatch('[a-z][a-z0-9_]+',d['name']):raise ValueError('Invalid plugin name')
        if d.get('rules_global_by_default'):raise ValueError('Unapproved global rules forbidden')
        return cls(api_version=d['api_version'],name=d['name'],version=d['version'],
            module=d['module'],class_name=d['class_name'],package_kinds=tuple(d['package_kinds']),
            source_indexes=tuple(d['source_indexes']),record_strategy=d['record_strategy'],
            rules_global_by_default=False)


def builtin_manifest(name:str)->PluginManifest:
    name={'phone':'generic_phone_messages','facebook':'facebook_meta','google_takeout':'google_takeout',
          'snapchat':'snapchat','unknown':'generic_unknown'}.get(name,name)
    data=resources.files('propria_containerkit.providers').joinpath(name,'plugin.json').read_text(encoding='utf-8')
    return PluginManifest.from_dict(json.loads(data))


class PluginRegistry:
    """Builtins are approved by source-controlled manifests; outsiders require opt-in."""
    def __init__(self):self.providers={};self.manifests={}

    def register(self,detector:ProviderPlugin,manifest:PluginManifest,*,explicit_approval:bool=False):
        if not explicit_approval:raise PermissionError('Plugin registration needs explicit approval')
        if detector.name not in (manifest.name,{'generic_phone_messages':'phone','facebook_meta':'facebook','generic_unknown':'unknown'}.get(manifest.name,'')):
            raise ValueError('Detector does not match manifest')
        if detector.version!=manifest.version:raise ValueError('Detector version mismatch')
        if detector.name in self.providers:raise ValueError('Plugin name is already registered')
        self.providers[detector.name]=detector
        self.manifests[detector.name]=manifest

    def load_builtin(self,name:str):
        spec=builtin_manifest(name)
        cls=getattr(import_module(spec.module),spec.class_name)
        self.register(cls(),spec,explicit_approval=True)
        return self.providers[cls.name]

    def load_external(self,allowed_entrypoints:list[str]):
        """Only names supplied by the operator can load third-party Python code."""
        eps=metadata.entry_points(group='container_studio.providers')
        for ep in eps:
            if ep.name not in allowed_entrypoints:continue
            factory=ep.load()
            plugin=factory() if isinstance(factory,type) else factory
            spec=getattr(plugin,'manifest',None)
            if not isinstance(spec,PluginManifest):raise ValueError('External plugin needs validated manifest')
            self.register(plugin,spec,explicit_approval=True)

    def get(self,name:str)->ProviderPlugin:
        return self.providers[name]
