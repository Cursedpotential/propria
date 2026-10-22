"""Read live domain catalogs and preserve a local post-cutover surface receipt.

Inputs are the existing authorized native token and deployed domain definitions.
Outputs contain tool counts, endpoint coverage and resource names only. No case
records, service configuration, credentials or stored content are changed.
"""
import asyncio
import json
import time
from urllib.parse import urlparse
from legacy_cutover import app, domains, cf, digest, httpx, rpc, save, unpack


async def main():
    """Check full human-catalog sources, separate Family Court and discovery surfaces."""
    value={'access_token':cf['CF_MCP_CLIENT_TOKEN'],'expires':time.time()+3600,
           'refresh_lock':asyncio.Lock()}
    catalog=await domains.complete_catalog(value)
    assert all(row['state']=='loaded' for row in catalog['coverage']),catalog['coverage']
    assert len(catalog['tools'])==292
    counts={row['domain']:row['count'] for row in catalog['coverage']}
    assert counts['court']==31 and counts['admin']==43
    async with httpx.AsyncClient(timeout=60) as client:
        public=[]
        for domain in domains.DOMAINS:
            interface=await rpc(client,domain,'tools/list')
            assert len(interface['tools'])==5
            data=await rpc(client,domain,'tools/call',{'name':'discover','arguments':{'limit':1}})
            discovered=await unpack(client,domain,data)
            assert discovered['total']==counts[domain]
            public.append({'domain':domain,'url':domains.BASE+domains.DOMAINS[domain]['path'],
                           'interface_tools':len(interface['tools']),'native_tools_discoverable':discovered['total']})
        resources=await rpc(client,'court','resources/list')
        prompts=await rpc(client,'court','prompts/list')
        assert len(resources['resources'])==243 and len(prompts['prompts'])==2
        mobile=[]
        for url in ['https://family-court.tilapia-skilift.ts.net/api/health',
                    'https://family-court.int.mitechconsult.com/api/health']:
            response=await client.get(url)
            if 'family-court.int.mitechconsult.com' in url and response.status_code==302:
                target=urlparse(response.headers.get('location',''))
                assert target.scheme=='https' and target.hostname=='auth.int.mitechconsult.com'
                mobile.append({'url':url,'http_status':302,'authentication_required':True,
                               'redirect_host':target.hostname,'redirect_path':target.path})
                continue
            response.raise_for_status()
            health=response.json()
            mobile.append({'url':url,'http_status':response.status_code,'response_digest':digest(health)})
    receipt={'verified_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
             'full_human_catalog_unique_tools':len(catalog['tools']),
             'human_catalog_check':'Live native domain catalogs loaded through the same catalog function as the deployed human runner; signed-in browser interaction was not repeated.',
             'domain_coverage':catalog['coverage'],'replacement_endpoints':public,
             'family_court':{'native_tools':counts['court'],'resources':len(resources['resources']),
                             'prompts':len(prompts['prompts']),'existing_mobile_health':mobile},
             'client_manifest_refresh_verified':False,'case_or_workflow_mutations_tested':False}
    save('legacy-cutover-surfaces.json',receipt)
    print(json.dumps(receipt),flush=True)


if __name__=='__main__':
    asyncio.run(main())
