"""Describe packaged skills and source provenance without rewriting originals.

Inputs: approved domain registry and hash-verified source readers. Outputs: compact
discovery metadata and additive JSON catalogs. Effects: local source reads only.
"""
import json
import yaml


def parse_frontmatter(raw):
    """Read safe YAML discovery fields from an original Markdown source.

    Input: source text. Output: a mapping or an empty mapping for absent/invalid
    metadata. Effects: none; no source instructions or YAML objects are executed.
    """
    parts=raw.lstrip('\ufeff').split('---',2)
    if len(parts)!=3 or parts[0].strip():return {}
    try:value=yaml.safe_load(parts[1])
    except yaml.YAMLError:return {}
    return value if isinstance(value,dict) else {}


def entry_metadata(domain,config,base):
    """Return portable namespaced indexing fields for a generated domain skill."""
    return {'propria-id':'propria.skill.'+domain,'propria-domain':domain,
            'mcp-server':domain,'mcp-endpoint':base+config['path'],
            'catalog-uri':'catalog://'+domain,'source-registry':'domain_registry.json',
            'discovery-version':'2',
            'tool-exposure':config.get('tool_exposure','progressive'),
            'priority':config.get('priority','standard'),
            'services':json.dumps(config.get('services',[]),ensure_ascii=False),
            'keywords':json.dumps(config.get('keywords',[]),ensure_ascii=False),
            'managed-applications':json.dumps(config.get('managed_applications',[]),ensure_ascii=False)}


def catalog(domain,config,base,family_manifest,read_family,think):
    """Build an additive source catalog with stable IDs, routing and original hashes.

    Inputs: approved domain configuration, original manifests and verified reader.
    Output: JSON-safe metadata for indexing. Effects: reads original source files;
    no inferred tool bindings, rewritten sources or claims of client acceptance.
    """
    components=[]
    if domain=='court':
        for item in family_manifest['files']:
            path=item['path'];meta={}
            if path.endswith('SKILL.md') or path.startswith(('commands/','agents/')):
                meta=parse_frontmatter(read_family(path).decode('utf-8'))
            components.append({'id':'family-court-toolkit/'+path,'kind':item['kind'],
                'name':meta.get('name',path),'description':meta.get('description',''),
                'resource_uri':'family://'+path,'source':item['source'],
                'sha256':item['sha256'],'metadata':meta.get('metadata',{})})
    elif domain=='think':
        components=[{'id':'think/'+item['id'],'kind':item['kind'],'name':item['title'],
            'description':item['description'],'resource_uri':'think://'+item['path'],
            'source':item['source'],'sha256':item['sha256'],'selectable':item.get('selectable',True)}
            for item in think]
        # Direct commands are lightweight discovery aliases for existing models.
        # They do not duplicate sources or imply a host has installed slash commands.
        components.extend({
            'id':'think/commands/'+item['id'],'kind':'command',
            'name':'/think:'+item['id'],'tool_name':'think--'+item['id'],
            'description':'Manual-only selection of '+item['title']+
                '. Inspect/read the tool_name with depth, scope and output; do not route it automatically.',
            'resource_uri':'think://'+item['path'],'source':item['source'],
            'sha256':item['sha256'],'manual_only':True,
            'host_registered':False,'selectable':False,
        } for item in think if item['kind']=='process' and item.get('selectable',True))
    return {'schema_version':1,'domain':domain,'name':config['name'],
            'mcp_endpoint':base+config['path'],'registered_server_id':config['server_id'],
            'description':config.get('description',config['name']),
            'services':config.get('services',[]),'keywords':config.get('keywords',[]),
            'managed_applications':config.get('managed_applications',[]),
            'entry':entry_metadata(domain,config,base),'components':components,
            'source_scope':'preserved-family-library' if domain=='court' else
                'preserved-think-library' if domain=='think' else 'domain-entry-only',
            'tool_discovery':{'action':'discover','schema_action':'inspect'},
            'client_acceptance':'reported separately from metadata compatibility'}


def frontmatter(domain,config,base):
    """Generate common skill front matter with explicit domain and catalog routing."""
    value={'name':'propria-'+domain,
           'description':config.get('description','Use the Propria '+config['name']+' connection. Discover the relevant native tool, inspect its inputs, and use the selected domain\'s skills and source references.'),
           'metadata':entry_metadata(domain,config,base)}
    return '---\n'+yaml.safe_dump(value,sort_keys=False,allow_unicode=True)+'---\n'
