"""Install opt-in CLI profiles on the existing VPS devbox.

Inputs: adjacent launcher source, installed coding clients, LITELLM_BASE_URL and existing gateway key.
Outputs: three named launchers, OpenCode catalog and Codex profile/catalog.
Add LiteLLM to devbox OpenCode alongside its independent providers.
Use after copying these two source files into the existing devbox, never locally.
"""
import copy, json, os, pathlib, pwd, shutil, subprocess, sys, urllib.request
if sys.platform != 'linux':
    raise SystemExit('Run only inside the existing VPS devbox')
base_url = os.environ.get('LITELLM_BASE_URL', '').strip().rstrip('/')
if not base_url:
    raise SystemExit('LITELLM_BASE_URL is not set')
root=pathlib.Path('/home/kasm-user')
owner=pwd.getpwnam('kasm-user')
key=(root/'.codex/litellm-gateway.key').read_text().strip()
req=urllib.request.Request(f'{base_url}/models',headers={'Authorization':'Bearer '+key})
with urllib.request.urlopen(req,timeout=30) as response: catalog=json.load(response)
models={x['id']:{'name':x['id']} for x in catalog['data'] if x.get('mode') == 'chat' and '/' in x['id'] and not x['id'].startswith('reasoning/')}
if 'nvidia/nemotron-3.5-lightning:free' not in models:
    raise SystemExit('Free default missing from the chat catalog')
def write(path,text,mode=0o600):
    """Save one managed setting and preserve its previous contents when changed."""
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() and path.read_text()!=text:
        backup=path.with_name(path.name+'.before-20261114-01a1d85b')
        if not backup.exists(): shutil.copy2(path,backup)
    path.write_text(text)
    os.chmod(path,mode);os.chown(path,owner.pw_uid,owner.pw_gid)
    os.chown(path.parent,owner.pw_uid,owner.pw_gid)
write(root/'.config/propria/litellm-url',base_url+'\n')
launcher=root/'.local/libexec/propria-litellm-client.py'
write(launcher,pathlib.Path(__file__).with_name('litellm-client.py').read_text(),0o700)
for client in ('claude','opencode','codex'):
    entry=root/'.local/bin'/f'{client}-litellm'
    entry.parent.mkdir(parents=True,exist_ok=True)
    if entry.is_symlink():
        if entry.resolve()!=launcher: raise RuntimeError('Existing launcher conflicts: '+str(entry))
    elif entry.exists(): raise RuntimeError('Existing launcher conflicts: '+str(entry))
    else: entry.symlink_to(launcher)
    os.lchown(entry,owner.pw_uid,owner.pw_gid)
config={'provider':{'propria_litellm':{'npm':'@ai-sdk/openai-compatible','name':'Propria LiteLLM','options':{'baseURL':base_url,'apiKey':'{env:LITELLM_API_KEY}'},'models':models}}}
write(root/'.config/propria/opencode-litellm.json',json.dumps(config,indent=2)+'\n')
native=root/'.config/opencode/opencode.json'
if native.is_file():
    settings=json.loads(native.read_text())
    gateway=copy.deepcopy(config['provider']['propria_litellm'])
    gateway['options']['apiKey']='{file:~/.codex/litellm-gateway.key}'
    settings.setdefault('provider',{})['propria_litellm']=gateway
    write(native,json.dumps(settings,indent=2,ensure_ascii=False)+'\n')
bundled=json.loads(subprocess.check_output(['codex','debug','models','--bundled']))['models'][0]
kept=['shell_type','visibility','supported_in_api','truncation_policy','base_instructions']
catalog_models=[]
for i,model in enumerate(models):
    item={k:copy.deepcopy(bundled[k]) for k in kept}
    item.update(slug=model,display_name=model+' (LiteLLM)',description='Propria gateway route',priority=i,
                default_reasoning_level=None,supported_reasoning_levels=[],context_window=32768,
                input_modalities=['text'],support_verbosity=False,supports_search_tool=False,
                supports_image_detail_original=False,experimental_supported_tools=[],
                use_responses_lite=False,additional_speed_tiers=[],service_tiers=[])
    catalog_models.append(item)
write(root/'.codex/litellm-models.json',json.dumps({'models':catalog_models},indent=2)+'\n')
profile=f'''model = "nvidia/nemotron-3.5-lightning:free"
model_provider = "propria_litellm"
model_catalog_json = "/home/kasm-user/.codex/litellm-models.json"

[model_providers.propria_litellm]
name = "Propria LiteLLM"
base_url = {json.dumps(base_url, ensure_ascii=False)}
wire_api = "responses"
requires_openai_auth = false
supports_websockets = false
'''
write(root/'.codex/litellm.config.toml',profile)
print(json.dumps({'installed':['claude-litellm','opencode-litellm','codex-litellm'],'opencode_models':len(models),'existing_credentials_reused':True}))
