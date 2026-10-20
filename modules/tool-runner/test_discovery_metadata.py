"""Verify additive discovery metadata is searchable and preserves source bytes.

Inputs: packaged approved source assets and simulated authorized gateway. Outputs:
metadata, schema and hash assertions. Effects: no external calls or source writes.
"""
import hashlib
import io
import json
import unittest
import zipfile
from unittest.mock import AsyncMock,patch
import httpx
import app,domains
from discovery_metadata import parse_frontmatter


class DiscoveryTests(unittest.IsolatedAsyncioTestCase):
    """Exercise discovery through public handlers without invoking any native tool."""

    async def test_skill_and_plugin_metadata_route_to_exact_domain(self):
        for domain in domains.DOMAINS:
            data=parse_frontmatter(domains.skill(domain))
            self.assertEqual(data['metadata']['propria-domain'],domain)
            self.assertEqual(data['metadata']['mcp-endpoint'],domains.BASE+domains.DOMAINS[domain]['path'])
            self.assertEqual(data['metadata']['catalog-uri'],'catalog://'+domain)
            self.assertTrue(all(isinstance(value,str) for value in data['metadata'].values()))
            self.assertEqual(json.loads(data['metadata']['services']),domains.DOMAINS[domain].get('services',[]))
        with zipfile.ZipFile(io.BytesIO(domains.package_bytes(list(domains.DOMAINS)))) as bundle:
            for domain in domains.DOMAINS:
                path='propria/skills/propria-'+domain+'/SKILL.md'
                parsed=parse_frontmatter(bundle.read(path).decode())
                self.assertEqual(parsed['name'],path.split('/')[-2])
        with zipfile.ZipFile(io.BytesIO(domains.package_bytes(['court']))) as bundle:
            plugin=json.loads(bundle.read('propria/plugin.json'))
            pointer=plugin['extensions']['com.mitechconsult.propria']['discoveryCatalogs']['court']
            self.assertEqual(pointer,'./discovery/court.json')
            catalog=json.loads(bundle.read('propria/discovery/court.json'))
            self.assertEqual(len(catalog['components']),230)
            for source in domains.FAMILY_MANIFEST['files']:
                self.assertEqual(hashlib.sha256(bundle.read('propria/'+source['path'])).hexdigest(),source['sha256'])

    async def test_skill_search_returns_bounded_metadata_and_source_locator(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app.app),base_url=domains.BASE) as client:
            with patch.object(app,'mcp',new=AsyncMock(return_value={})):
                response=await client.post('/court/mcp',headers={'Authorization':'Bearer synthetic'},json={
                    'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'discover',
                    'arguments':{'kind':'skills','query':'hearing','limit':2}}})
            self.assertEqual(response.status_code,200,response.text)
            data=response.json()['result']['structuredContent']
            self.assertGreaterEqual(data['total'],2)
            self.assertEqual(len(data['items']),2)
            for item in data['items']:
                self.assertTrue(item['description'])
                self.assertTrue(item['resource_uri'].startswith('family://skills/'))
                self.assertEqual(len(item['sha256']),64)

    async def test_catalog_resource_is_scoped_and_uses_json_type(self):
        with patch.object(app,'mcp',new=AsyncMock(return_value={})):
            result=await domains.read_domain_resource({'access_token':'synthetic'},'court',{'uri':'catalog://court'})
            self.assertEqual(result['contents'][0]['mimeType'],'application/json')
            with self.assertRaises(app.HTTPException):
                await domains.read_domain_resource({'access_token':'synthetic'},'court',{'uri':'catalog://admin'})


if __name__=='__main__':unittest.main()
