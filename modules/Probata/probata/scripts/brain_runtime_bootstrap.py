"""Provision Brain namespace identities on the existing hosted SurrealDB.

Run on ovh-files as its authorized operator. Reads the existing container's root
credential in memory, creates only Brain identities, and saves new credentials in
a protected host file. Never prints credentials or changes existing identities.
"""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import subprocess
import urllib.request


def provision():
    """Create/reuse the exact Brain credential bundle and verify namespace login."""
    directory = Path('/data/probata/secrets/brain-runtime')
    target = directory / 'credentials.json'
    names = subprocess.check_output(['docker', 'ps', '--format', '{{.Names}}'], text=True).splitlines()
    candidates = [n for n in names if n.startswith('surreal-case-qkcbapa8ozh4ynda2u69055z-')]
    if len(candidates) != 1:
        raise RuntimeError('Expected exactly one existing Surreal service')
    container = json.loads(subprocess.check_output(['docker', 'inspect', candidates[0]], text=True))[0]
    env = dict(v.split('=', 1) for v in container['Config']['Env'] if '=' in v)
    root = base64.b64encode((env['SURREAL_USER'] + ':' + env['SURREAL_PASS']).encode()).decode()

    def query(sql, authorization=root, namespace=None):
        headers = {'Authorization': 'Basic ' + authorization, 'Accept': 'application/json'}
        if namespace:
            headers['Surreal-NS'] = namespace
            headers['Surreal-Auth-NS'] = namespace
        request = urllib.request.Request('http://100.91.190.107:8473/sql', data=sql.encode(), headers=headers)
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
        if not isinstance(result, list) or any(row.get('status') != 'OK' for row in result):
            raise RuntimeError('Surreal operation rejected; credentials and query withheld')
        return result

    if target.exists():
        bundle = json.loads(target.read_text())
    else:
        root_info = query('INFO FOR ROOT;')[-1]['result']
        if 'analysis' in root_info.get('namespaces', {}):
            users = query('USE NS analysis; INFO FOR NS;')[-1]['result'].get('users', {})
            if any(name in users for name in ('brain_deployer', 'brain_caller')):
                raise RuntimeError('Existing Brain namespace identity has no matching credential bundle')
        bundle = {key: secrets.token_urlsafe(48) for key in ('deployer_password', 'caller_password', 'admin_key', 'agent_key', 'forget_hmac')}
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(directory, 0o700)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(bundle, stream)
            stream.flush()
            os.fsync(stream.fileno())
    # IF NOT EXISTS prevents a rerun from rotating another running consumer.
    query("DEFINE NAMESPACE IF NOT EXISTS analysis; USE NS analysis; "
          f"DEFINE USER IF NOT EXISTS brain_deployer ON NAMESPACE PASSWORD '{bundle['deployer_password']}' ROLES OWNER; "
          f"DEFINE USER IF NOT EXISTS brain_caller ON NAMESPACE PASSWORD '{bundle['caller_password']}' ROLES EDITOR;")
    auth = base64.b64encode(('brain_deployer:' + bundle['deployer_password']).encode()).decode()
    query('RETURN 1;', auth, 'analysis')
    token = Path('/data/probata/secrets/workspace/service-token').read_text().strip()
    bundle['dav_password'] = hmac.new(token.encode(), b'propria-surrealfs-openlist-read-v1', hashlib.sha256).hexdigest()
    with target.open('w') as stream:
        json.dump(bundle, stream)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({'namespace': 'analysis', 'identity': 'brain_deployer', 'login_verified': True,
                      'credential_path': str(target), 'root_credentials_persisted': False}))


if __name__ == '__main__':
    provision()
