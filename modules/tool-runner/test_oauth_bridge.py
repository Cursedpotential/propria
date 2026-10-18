"""Verify automatic onboarding, persistent encrypted state and resource isolation.

Inputs: synthetic OAuth requests and a mocked upstream identity provider.
Outputs: protocol assertions. Effects: isolated test state only; no live writes.
"""
import base64
import hashlib
import re
import secrets
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import httpx
from cryptography.fernet import Fernet
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from oauth_bridge import GatewayOAuth


class OAuthTests(unittest.IsolatedAsyncioTestCase):
    """Exercise real OAuth handlers while keeping authentication fixtures synthetic."""

    async def asyncSetUp(self):
        self.state = Path(tempfile.gettempdir())/'propria-oauth-tests'/secrets.token_hex(8)
        self.key = Fernet.generate_key().decode()
        self.config = ('https://gateway.example','https://auth.example/application/o/gateway/',
                       'upstream-client','upstream-secret','s'*40,self.key,self.state,
                       {'hub':'/mcp','court':'/court/mcp'})
        self.bridge = GatewayOAuth(*self.config)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(
            app=Starlette(routes=self.bridge.routes)),base_url='https://gateway.example')

    async def asyncTearDown(self):
        await self.client.aclose()

    async def register(self):
        response = await self.client.post('/oauth/court/register',json={
            'client_name':'Synthetic court client','redirect_uris':['http://127.0.0.1:4567/callback'],
            'token_endpoint_auth_method':'none','grant_types':['authorization_code','refresh_token'],
            'response_types':['code']})
        self.assertEqual(response.status_code,201,response.text)
        return response.json()['client_id']

    async def authorize(self, client_id, **changes):
        verifier = 'test-verifier-'+'x'*60
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        params = dict(client_id=client_id,redirect_uri='http://127.0.0.1:4567/callback',
                      response_type='code',scope='openid profile email offline_access',state='original-state',
                      code_challenge=challenge,code_challenge_method='S256',
                      resource='https://gateway.example/court/mcp')
        params.update(changes)
        response = await self.client.get('/oauth/court/authorize',params=params)
        return response, verifier

    async def test_discovery_and_public_registration_survive_recreation(self):
        metadata = (await self.client.get('/.well-known/oauth-authorization-server/oauth/court')).json()
        self.assertTrue(metadata['client_id_metadata_document_supported'])
        self.assertEqual(metadata['registration_endpoint'],'https://gateway.example/oauth/court/register')
        self.assertEqual(metadata['code_challenge_methods_supported'],['S256'])
        client_id = await self.register()
        recreated = GatewayOAuth(*self.config)
        self.assertIsNotNone(await recreated.providers['court'].get_client(client_id))
        self.assertIsNone(await recreated.providers['hub'].get_client(client_id))
        for path in self.state.rglob('*'):
            if path.is_file():
                self.assertNotIn(b'Synthetic court client',path.read_bytes())

    async def test_wrong_resource_and_unregistered_redirect_are_rejected(self):
        client_id = await self.register()
        wrong,_ = await self.authorize(client_id,resource='https://gateway.example/mcp')
        self.assertIn(wrong.status_code,(302,400))
        self.assertNotIn('/consent',wrong.headers.get('location',''))
        redirect,_ = await self.authorize(client_id,redirect_uri='https://attacker.example/callback')
        self.assertIn(redirect.status_code,(302,400))
        self.assertNotIn('attacker.example',redirect.headers.get('location',''))
        if redirect.status_code == 302:
            self.assertIn('error=',redirect.headers.get('location',''))

    async def test_pkce_exchange_upstream_identity_and_replay(self):
        client_id = await self.register()
        response,verifier = await self.authorize(client_id)
        self.assertEqual(response.status_code,302,response.text)
        page = await self.client.get(response.headers['location'])
        fields = {k:re.search('name="'+k+'" value="([^"]+)"',page.text).group(1)
                  for k in ['txn_id','csrf_token']}
        approval = await self.client.post('/oauth/court/consent',data={**fields,'action':'approve'})
        self.assertEqual(approval.status_code,302,approval.text)
        upstream = parse_qs(urlsplit(approval.headers['location']).query)
        self.assertEqual(upstream['redirect_uri'],['https://gateway.example/oauth/court/callback'])
        self.assertIn('code_challenge',upstream)
        provider = self.bridge.providers['court']
        oauth_client = SimpleNamespace(fetch_token=AsyncMock(return_value={
            'access_token':'synthetic-upstream-access','refresh_token':'synthetic-upstream-refresh',
            'expires_in':3600,'scope':'openid profile email offline_access','token_type':'Bearer'}))
        with patch.object(provider,'_create_upstream_oauth_client',return_value=oauth_client):
            callback = await self.client.get('/oauth/court/callback',params={
                'state':upstream['state'][0],'code':'synthetic-upstream-code'})
        self.assertEqual(callback.status_code,302,callback.text)
        query = parse_qs(urlsplit(callback.headers['location']).query)
        self.assertEqual(query['state'],['original-state'])
        exchange = dict(grant_type='authorization_code',client_id=client_id,
                        code=query['code'][0],redirect_uri='http://127.0.0.1:4567/callback',
                        code_verifier=verifier)
        bad = await self.client.post('/oauth/court/token',data={**exchange,'code_verifier':'wrong-'+'z'*60})
        self.assertIn(bad.status_code,(400,401),bad.text)
        self.assertNotIn('access_token',bad.json())
        token = await self.client.post('/oauth/court/token',data=exchange)
        self.assertEqual(token.status_code,200,token.text)
        bearer = token.json()['access_token']
        self.assertNotEqual(bearer,'synthetic-upstream-access')
        verified = SimpleNamespace(token='synthetic-upstream-access',expires_at=int(time.time())+3600)
        with patch.object(provider._token_validator,'verify_token',new=AsyncMock(return_value=verified)):
            self.assertEqual(await self.bridge.upstream_token('court',bearer),'synthetic-upstream-access')
        with self.assertRaises(HTTPException):
            await self.bridge.upstream_token('hub',bearer)
        self.assertIn((await self.client.post('/oauth/court/token',data=exchange)).status_code,(400,401))
        invalid = bearer[:-5]+'xxxxx'
        with self.assertRaises(HTTPException):
            await self.bridge.upstream_token('court',invalid)

    async def test_native_gateway_tokens_are_preserved_for_gateway_validation(self):
        self.assertEqual(await self.bridge.upstream_token('court','native-contextforge-token'),
                         'native-contextforge-token')
        self.assertEqual(await self.bridge.upstream_token('court','x.W10.x'),'x.W10.x')

    async def test_consent_cookies_are_bound_to_selected_resource(self):
        court = self.bridge.providers['court']._cookie_name('MCP_APPROVED_CLIENTS')
        hub = self.bridge.providers['hub']._cookie_name('MCP_APPROVED_CLIENTS')
        self.assertNotEqual(court,hub)
        self.assertTrue(court.startswith('__Host-'))

    async def test_cimd_client_resolves_without_manual_registration(self):
        from fastmcp.server.auth.cimd import CIMDDocument
        url = 'https://client.example/oauth-metadata.json'
        document = CIMDDocument(client_id=url,client_name='Synthetic CIMD client',
                                redirect_uris=['https://client.example/callback'])
        fetcher = self.bridge.providers['court']._cimd_manager._fetcher
        with patch.object(fetcher,'fetch',new=AsyncMock(return_value=document)):
            response,_ = await self.authorize(url,redirect_uri='https://client.example/callback')
        self.assertEqual(response.status_code,302,response.text)
        self.assertIn('/consent',response.headers['location'])


if __name__ == '__main__':
    unittest.main()
