#!/usr/bin/env python3
"""Launch an installed coding client through the existing LiteLLM gateway.

Inputs: client name (or claude-litellm/opencode-litellm/codex-litellm symlink),
remaining native CLI arguments, LITELLM_BASE_URL and the owner's existing gateway key.
Output and exit status belong to the selected CLI. No credential file is created;
only the child environment receives credentials. Native sign-ins remain intact.
"""
import json
import os
from pathlib import Path
import shutil
import sys


def main():
    """Resolve the opt-in client and replace this process with its native CLI."""
    name = Path(sys.argv[0]).name.removesuffix('-litellm')
    args = sys.argv[1:]
    if name not in ('claude', 'opencode', 'codex'):
        if not args or args[0] not in ('claude', 'opencode', 'codex'):
            raise SystemExit('Usage: litellm-client.py claude|opencode|codex [native arguments]')
        name, args = args[0], args[1:]
    root = Path.home()
    base_url = (os.environ.get('LITELLM_BASE_URL') or (root / '.config/propria/litellm-url').read_text()).strip().rstrip('/')
    if not base_url:
        raise SystemExit('LITELLM_BASE_URL is not set')
    key_path = root / '.codex/litellm-gateway.key'
    if not key_path.is_file():
        raise SystemExit('Missing existing gateway credential: ~/.codex/litellm-gateway.key')
    key = key_path.read_text().strip()
    if not key:
        raise SystemExit('The existing LiteLLM gateway credential is empty')
    env = os.environ.copy()
    env.pop('LITELLM_MASTER_KEY', None)
    env['LITELLM_API_KEY'] = key
    model = env.get('PROPRIA_MODEL', 'nvidia/nemotron-3.5-lightning:free')
    executable = shutil.which(name)
    if name == 'claude':
        env.pop('ANTHROPIC_API_KEY', None)
        env.update(ANTHROPIC_BASE_URL=base_url.removesuffix('/v1'), ANTHROPIC_AUTH_TOKEN=key,
                   ANTHROPIC_MODEL=model, ANTHROPIC_DEFAULT_OPUS_MODEL=model,
                   ANTHROPIC_DEFAULT_SONNET_MODEL=model, ANTHROPIC_DEFAULT_HAIKU_MODEL=model)
    elif name == 'opencode':
        if args[:1] == ['models']:
            # Enumerate managed models without booting unrelated desktop plugins.
            env.setdefault('XDG_CONFIG_HOME', str(root / '.config/propria'))
            env.setdefault('OPENCODE_DISABLE_MODELS_FETCH', '1')
        executable = executable or str(root / '.local/share/opencode-worker/program/node_modules/.bin/opencode')
        config = json.loads((root / '.config/propria/opencode-litellm.json').read_text())
        config['model'] = 'propria_litellm/' + model
        config['provider']['propria_litellm']['options']['baseURL'] = base_url
        # OpenCode merges this opt-in layer with existing user/project settings.
        existing = json.loads(env.get('OPENCODE_CONFIG_CONTENT', '{}'))
        providers = {**existing.get('provider', {}), **config['provider']}
        env['OPENCODE_CONFIG_CONTENT'] = json.dumps({**existing, **config, 'provider': providers})
    else:
        has_model = any(arg in ('-m', '--model') or arg.startswith('--model=') for arg in args)
        endpoint = 'model_providers.propria_litellm.base_url=' + json.dumps(base_url, ensure_ascii=False)
        args = ['--profile', 'litellm', '-c', endpoint, *([] if has_model else ['--model', model]), *args]
    if not executable or not Path(executable).is_file():
        raise SystemExit('Installed client executable not found: ' + name)
    os.execvpe(executable, [executable, *args], env)


if __name__ == '__main__':
    main()
