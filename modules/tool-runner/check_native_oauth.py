"""Check native OAuth routing during the server image build, without external calls.

Byline: Codex · GPT-6 · 2026-11-05.
Inputs: installed, pinned OAuth library and real ASGI handlers. Outputs: assertions.
Effects: synthetic encrypted registration state in the build's ephemeral /tmp.
No mocked identity provider and no model dependencies; full login is a live check.
"""
import asyncio
import base64
import hashlib
import json
import re
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
from cryptography.fernet import Fernet
from starlette.applications import Starlette

from native_oauth import install_native_oauth
from oauth_bridge import GatewayOAuth


async def check():
    """Exercise discovery, fresh DCR, consent, PKCE and resource/redirect rejection.

    Uses real library handlers in-process on the build server. Does not contact or
    impersonate Authentik; authenticated MCP acceptance requires a later live check.
    """
    origin = 'https://docstore.example'
    bridge = GatewayOAuth('https://auth.example', 'https://idp.example/application/o/gateway/',
                          'build-client', 'build-secret', 's' * 40, Fernet.generate_key().decode(),
                          Path(tempfile.mkdtemp(prefix='native-oauth-')),
                          {'native-docstore': '/mcp', 'old': '/old/mcp'},
                          resource_origins={'native-docstore': origin})
    app = Starlette(routes=bridge.routes)
    install_native_oauth(app, bridge, {'docstore': origin})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url='https://auth.example') as client:
        metadata = (await client.get('/native-oauth/docstore/metadata')).json()
        assert metadata['resource'] == origin + '/mcp'
        assert metadata['authorization_servers'] == [bridge.issuer('native-docstore')]
        discovery = (await client.get('/.well-known/oauth-authorization-server/oauth/native-docstore')).json()
        assert discovery['registration_endpoint'].endswith('/oauth/native-docstore/register')
        assert discovery['client_id_metadata_document_supported'] is True
        assert discovery['code_challenge_methods_supported'] == ['S256']
        headers = {'X-Forwarded-Host': 'docstore.example', 'X-Forwarded-Uri': '/mcp'}
        missing = await client.get('/native-oauth/docstore/check', headers=headers)
        assert missing.status_code == 401
        assert origin + '/.well-known/oauth-protected-resource/mcp' in missing.headers['www-authenticate']
        bad_host = await client.get('/native-oauth/docstore/check', headers={**headers, 'X-Forwarded-Host': 'other.example'})
        assert bad_host.status_code == 403
        native = await client.get('/native-oauth/docstore/check', headers={**headers, 'Authorization': 'Bearer native-token'})
        assert native.status_code == 200 and native.headers['authorization'] == 'Bearer native-token'
        claims = base64.urlsafe_b64encode(json.dumps({'iss': bridge.issuer('old')}).encode()).rstrip(b'=').decode()
        wrong = await client.get('/native-oauth/docstore/check', headers={**headers, 'Authorization': 'Bearer e30.' + claims + '.bad'})
        assert wrong.status_code == 401 and 'authorization' not in wrong.headers
        registration = await client.post(discovery['registration_endpoint'], json={
            'client_name': 'Server build check', 'redirect_uris': ['https://client.example/callback'],
            'grant_types': ['authorization_code', 'refresh_token'], 'response_types': ['code'],
            'token_endpoint_auth_method': 'none'})
        assert registration.status_code == 201, registration.text
        client_id = registration.json()['client_id']
        verifier = 'v' * 64
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        params = dict(client_id=client_id, redirect_uri='https://client.example/callback',
                      response_type='code', scope='openid profile email offline_access', state='build-check',
                      code_challenge=challenge, code_challenge_method='S256', resource=origin + '/mcp')
        wrong_resource = await client.get(discovery['authorization_endpoint'], params={**params, 'resource': 'https://other.example/mcp'})
        assert '/consent' not in wrong_resource.headers.get('location', '')
        wrong_redirect = await client.get(discovery['authorization_endpoint'], params={**params, 'redirect_uri': 'https://other.example/callback'})
        assert 'other.example' not in wrong_redirect.headers.get('location', '')
        authorize = await client.get(discovery['authorization_endpoint'], params=params)
        assert authorize.status_code == 302 and '/consent' in authorize.headers['location']
        consent = await client.get(authorize.headers['location'])
        fields = {key: re.search('name="' + key + '" value="([^"]+)"', consent.text).group(1)
                  for key in ('txn_id', 'csrf_token')}
        bad_csrf = await client.post('/oauth/native-docstore/consent', data={**fields, 'csrf_token': 'wrong', 'action': 'approve'})
        assert bad_csrf.status_code == 400 and 'Invalid or expired consent token' in bad_csrf.text
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url='https://auth.example') as other_browser:
            no_cookie = await other_browser.post('/oauth/native-docstore/consent',
                                                  data={**fields, 'action': 'approve'})
            assert no_cookie.status_code == 403 and 'session mismatch' in no_cookie.text
        approval = await client.post('/oauth/native-docstore/consent', data={**fields, 'action': 'approve'})
        assert approval.status_code == 302, approval.text
        upstream = parse_qs(urlsplit(approval.headers['location']).query)
        assert upstream['redirect_uri'] == ['https://auth.example/oauth/native-docstore/callback']
        assert upstream['code_challenge_method'] == ['S256']
        assert upstream['client_id'] == ['build-client']
    print('PASS: native resource discovery, DCR, PKCE, consent, CSRF, redirect and resource isolation')


if __name__ == '__main__':
    asyncio.run(check())
